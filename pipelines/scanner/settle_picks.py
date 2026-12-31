"""
SALMO / HandicapLab — Multi-Source Zero-Cost Auto-Settlement & Zero-Quota Pinnacle CLV Engine.

3-Tier Score Resolver (zero API-Football dependency):
- Tier 1 (Primary): The Odds API `GET /v4/sports/{sport_key}/scores/?daysFrom=3`
  - Grouped by `league_code` (at most 1 request per active league, 2 credits/call, 425/500 = 85% hard ceiling).
  - Strictly settles `completed === true` fixtures with normalized team-name matching.
- Tier 2 (Fallback): Supabase `archive.matches_canonical` / Football-Data.co.uk (0 API cost).
  - Handles matches older than 3 days or missed by Tier 1 via canonical IDs, aliases, and fuzzy normalization.
- Tier 3 (Final Fallback): OddsPapi `GET /v4/scores?fixtureId=...` (1 unit/call, <= 212/250 = 85% hard ceiling, >= 1.1s sleep).
  - Invoked ONLY when Tier 1 & Tier 2 miss AND an OddsPapi fixture ID is present AND quota permits.

Zero-Quota CLV:
- Fetches Pinnacle closing odds via OddsPapi `GET /v4/historical-odds` (0 quota cost, >= 5.2s sleep).
- Uses archived Pinnacle closes for The Odds API fixtures; leaves CLV null when no unique close is available.
- Clean Zero-Pending Exit: 0 overdue PENDING picks => exit 0 with ZERO external API calls.
- Immutability: Updates ONLY settlement columns once from PENDING -> settled, honoring DB trigger.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import json
from math import isfinite
from pathlib import Path
import sys
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


from pipelines.archive.transform.team_matcher import TeamMatcher, normalize_team_name
from pipelines.scanner.league_registry import LEAGUES, SETTLEMENT_LEAGUES
from pipelines.scanner.pricing import SIDES, devig_market, pnl, status
from pipelines.scanner.providers import (
    OddsPapiQuotaStop,
    TheOddsApiQuotaStop,
    configure,
    connect,
    odds_key,
    odds_papi_quota_alert,
    quota_available,
    request,
    resolve_quota_policy,
    the_odds_api_key,
)
from pipelines.scanner.run_7day_scan import MARKET_ID_LOOKUP, timestamp
from pipelines.scanner.admin_alert import alert_on_failure, record_run
from pipelines.scanner.telegram_notify import notify_settlement

# Canonical The Odds API sport_key map covering active 10 leagues PLUS retired leagues (B1/SP1/F1)
# so any remaining historical PENDING picks from retired leagues still settle cleanly via Tier 1.
LEAGUE_SPORT_KEYS: Dict[str, str] = {
    code: lg.sport_key
    for code, lg in SETTLEMENT_LEAGUES.items()
    if lg.sport_key and lg.toa_sport_key_verified
}

TIER1_MAX_AGE_SECONDS = 3.5 * 86400  # The Odds API daysFrom=3 window (+12h clock buffer)
TIER1_KICKOFF_TOLERANCE_SECONDS = 4 * 3600
TIER3_SLEEP_SECONDS = 1.15
CLV_SLEEP_SECONDS = 5.25

ScoreResult = Tuple[str, Optional[int], Optional[int]]  # ("FT", hg, ag) or ("VOID", None, None)


def _parse_non_negative_int(value: Any) -> Optional[int]:
    """Strictly parse a non-negative integer goal count (rejects bools, floats, None, negatives)."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, str):
        s = value.strip()
        if s.isdigit():
            return int(s)
    return None


def _single_team_matches(
    candidate: str,
    target: str,
    league_code: str,
    matcher: Optional[TeamMatcher] = None,
) -> bool:
    """Compare team names by exact equality, normalization or explicit aliases."""
    cand_raw = (candidate or "").strip()
    targ_raw = (target or "").strip()
    if not cand_raw or not targ_raw:
        return False

    if cand_raw.casefold() == targ_raw.casefold():
        return True

    norm_cand = normalize_team_name(cand_raw)
    norm_targ = normalize_team_name(targ_raw)
    if norm_cand and norm_targ and norm_cand == norm_targ:
        return True

    if matcher is not None:
        r_cand = matcher.resolve("the_odds_api", cand_raw, league_code)
        r_targ = matcher.resolve("oddspapi", targ_raw, league_code)
        if (
            r_cand.match_method != "unresolved_fallback"
            and r_targ.match_method != "unresolved_fallback"
            and r_cand.canonical_team_id == r_targ.canonical_team_id
        ):
            return True

    return False


def teams_match(
    candidate_home: str,
    candidate_away: str,
    target_home: str,
    target_away: str,
    league_code: str,
    matcher: Optional[TeamMatcher] = None,
) -> bool:
    return _single_team_matches(candidate_home, target_home, league_code, matcher) and _single_team_matches(
        candidate_away, target_away, league_code, matcher
    )


def parse_the_odds_api_score(
    records: Sequence[dict],
    league_code: str,
    kickoff: datetime,
    home: str,
    away: str,
    matcher: Optional[TeamMatcher] = None,
) -> Optional[ScoreResult]:
    """
    Tier 1 parser: Extract completed FT goals from The Odds API `/v4/sports/{sport_key}/scores/?daysFrom=3`.
    Strictly ignores fixtures where `completed` is not True or score entries are incomplete/ambiguous.
    """
    matches: List[Tuple[int, int]] = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        if rec.get("completed") is not True:
            continue

        commence_raw = rec.get("commence_time")
        if not isinstance(commence_raw, str):
            continue
        try:
            ko = timestamp(commence_raw)
        except (ValueError, TypeError):
            continue
        if abs((ko - kickoff).total_seconds()) > TIER1_KICKOFF_TOLERANCE_SECONDS:
            continue

        rec_home = str(rec.get("home_team") or "").strip()
        rec_away = str(rec.get("away_team") or "").strip()
        if not teams_match(rec_home, rec_away, home, away, league_code, matcher):
            continue

        raw_scores = rec.get("scores")
        if not isinstance(raw_scores, list) or len(raw_scores) < 2:
            continue

        hg: Optional[int] = None
        ag: Optional[int] = None
        # Pass 1: exact case-insensitive team name match against home_team / away_team
        unmatched_entries: List[Tuple[str, int]] = []
        for entry in raw_scores:
            if not isinstance(entry, dict):
                continue
            entry_name = str(entry.get("name") or "").strip()
            score_val = _parse_non_negative_int(entry.get("score"))
            if score_val is None or not entry_name:
                continue
            if entry_name.casefold() == rec_home.casefold() and hg is None:
                hg = score_val
            elif entry_name.casefold() == rec_away.casefold() and ag is None:
                ag = score_val
            else:
                unmatched_entries.append((entry_name, score_val))

        # Pass 2: normalized/alias match for any remaining entries
        for entry_name, score_val in unmatched_entries:
            if hg is None and _single_team_matches(entry_name, rec_home, league_code, matcher):
                hg = score_val
            elif ag is None and _single_team_matches(entry_name, rec_away, league_code, matcher):
                ag = score_val

        if hg is not None and ag is not None:
            matches.append((hg, ag))

    if len(matches) != 1:
        return None
    return ("FT", matches[0][0], matches[0][1])


def archive_result(
    conn,
    code: str,
    kickoff: datetime,
    home: str,
    away: str,
    matcher: Optional[TeamMatcher] = None,
) -> Optional[ScoreResult]:
    """
    Tier 2 fallback (0 API cost): Resolve FT score from `archive.matches_canonical`
    by league, date window (+/- 1 day), canonical/alias match, and normalized fuzzy fallback.
    """
    rows = conn.execute(
        """
        SELECT home_goals, away_goals
        FROM archive.matches_canonical m
        WHERE m.league_code = %s
          AND m.match_date BETWEEN (%s::date - 1) AND (%s::date + 1)
          AND (m.kickoff_utc IS NULL OR m.kickoff_utc BETWEEN %s - interval '4 hours' AND %s + interval '4 hours')
          AND m.home_goals IS NOT NULL
          AND m.away_goals IS NOT NULL
          AND (
            lower(m.home_team_name) = lower(%s)
            OR EXISTS (
              SELECT 1 FROM archive.team_aliases a
              WHERE a.league_code = m.league_code AND a.canonical_team_id = m.home_team_id
                AND lower(a.source_team_name) = lower(%s)
            )
          )
          AND (
            lower(m.away_team_name) = lower(%s)
            OR EXISTS (
              SELECT 1 FROM archive.team_aliases a
              WHERE a.league_code = m.league_code AND a.canonical_team_id = m.away_team_id
                AND lower(a.source_team_name) = lower(%s)
            )
          )
        """,
        (code, kickoff, kickoff, kickoff, kickoff, home, home, away, away),
    ).fetchall()
    if len(rows) == 1:
        hg = _parse_non_negative_int(rows[0][0])
        ag = _parse_non_negative_int(rows[0][1])
        if hg is not None and ag is not None:
            return ("FT", hg, ag)
    if len(rows) > 1:
        return None

    # Secondary normalized/fuzzy scan over the narrow +/- 1 day league window
    window_rows = conn.execute(
        """
        SELECT home_team_name, away_team_name, home_goals, away_goals
        FROM archive.matches_canonical m
        WHERE m.league_code = %s
          AND m.match_date BETWEEN (%s::date - 1) AND (%s::date + 1)
          AND (m.kickoff_utc IS NULL OR m.kickoff_utc BETWEEN %s - interval '4 hours' AND %s + interval '4 hours')
          AND m.home_goals IS NOT NULL
          AND m.away_goals IS NOT NULL
        """,
        (code, kickoff, kickoff, kickoff, kickoff),
    ).fetchall()
    matched: List[Tuple[int, int]] = []
    for h_name, a_name, h_g, a_g in window_rows:
        if teams_match(str(h_name or ""), str(a_name or ""), home, away, code, matcher):
            hg = _parse_non_negative_int(h_g)
            ag = _parse_non_negative_int(a_g)
            if hg is not None and ag is not None:
                matched.append((hg, ag))
    if len(matched) == 1:
        return ("FT", matched[0][0], matched[0][1])
    return None


def archive_closing_ml_prob(conn, code, kickoff, home, away, selection, matcher):
    """Resolve a foreign provider fixture to an unambiguous archived Pinnacle close."""
    rows = conn.execute(
        """SELECT home_team_name, away_team_name, pin_close_h, pin_close_d, pin_close_a
           FROM archive.matches_canonical
           WHERE league_code = %s AND match_date BETWEEN (%s::date - 1) AND (%s::date + 1)
             AND (kickoff_utc IS NULL OR kickoff_utc BETWEEN %s - interval '4 hours' AND %s + interval '4 hours')""",
        (code, kickoff, kickoff, kickoff, kickoff),
    ).fetchall()
    matches = [prices for h, a, *prices in rows if teams_match(h, a, home, away, code, matcher)]
    if len(matches) != 1 or any(p is None or not isfinite(p) or p <= 1 for p in matches[0]):
        return None
    try:
        return devig_market("ML", [float(p) for p in matches[0]])[SIDES["ML"].index(selection)]
    except ValueError:
        return None


def parse_oddspapi_score(
    payload: Any,
    fixture_id: Optional[str] = None,
    kickoff: Optional[datetime] = None,
) -> Optional[ScoreResult]:
    """
    Tier 3 parser: Extract completed 90-minute FT score from OddsPapi `GET /v4/scores?fixtureId=...`.
    Supports all verified OddsPapi v4 response shapes:
      1. Official `/v4/scores`: `{"fixtureId": ..., "scores": {"0": {"participant1Score": ..., "participant2Score": ..., "updatedAt": ...}, "1": ..., "2": ...}}`
      2. Period-named `/v4/scores`: `{"fixtureId": ..., "statusId": 2, "scores": {"periods": {"fulltime": {"home": ..., "away": ...}}}}`
      3. Direct / nested `score.fulltime` or `homeScore`/`awayScore` with `statusId in (2, 100)` or `status == "FT"`.
    """
    record: Optional[dict] = None
    if isinstance(payload, list):
        if fixture_id:
            for item in payload:
                if isinstance(item, dict) and str(item.get("fixtureId") or item.get("id") or "") == str(fixture_id):
                    record = item
                    break
        if record is None and len(payload) == 1 and isinstance(payload[0], dict):
            record = payload[0]
    elif isinstance(payload, dict):
        if isinstance(payload.get("data"), (dict, list)):
            return parse_oddspapi_score(payload["data"], fixture_id=fixture_id, kickoff=kickoff)
        if isinstance(payload.get("fixtures"), list):
            return parse_oddspapi_score(payload["fixtures"], fixture_id=fixture_id, kickoff=kickoff)
        record = payload

    if not isinstance(record, dict):
        return None

    status_raw = str(
        record.get("status")
        or record.get("statusName")
        or record.get("matchStatus")
        or ""
    ).strip().upper()
    status_id = record.get("statusId")
    completed_flag = record.get("completed")

    if status_raw in ("CANC", "CANCELLED", "CANCELED") or status_id in (3, 4):
        return ("VOID", None, None)

    has_explicit_status = bool(status_raw) or status_id is not None or completed_flag is not None
    is_finished = (
        completed_flag is True
        or status_id in (2, 100)
        or status_raw in ("FT", "FINISHED", "ENDED", "COMPLETE", "COMPLETED", "AET", "PEN", "FINAL")
    )
    if has_explicit_status and not is_finished:
        return None

    pair_keys = (
        ("home", "away"),
        ("participant1Score", "participant2Score"),
        ("homeScore", "awayScore"),
        ("home_score", "away_score"),
        ("homeGoals", "awayGoals"),
        ("participant1", "participant2"),
        ("score1", "score2"),
    )

    def _extract_pair(container: Any) -> Optional[Tuple[int, int]]:
        if not isinstance(container, dict):
            return None
        for hk, ak in pair_keys:
            if hk in container and ak in container:
                hg = _parse_non_negative_int(container.get(hk))
                ag = _parse_non_negative_int(container.get(ak))
                if hg is not None and ag is not None:
                    return (hg, ag)
        return None

    scores_obj = record.get("scores")
    if isinstance(scores_obj, dict):
        # Shape 2: `scores.periods.fulltime` (90-minute regulation score)
        periods = scores_obj.get("periods")
        if isinstance(periods, dict):
            ft_pair = _extract_pair(periods.get("fulltime") or periods.get("fullTime") or periods.get("ft"))
            if ft_pair is not None:
                return ("FT", ft_pair[0], ft_pair[1])

        # Shape 1: Official OddsPapi v4 numeric period keys ("0"=FT/total, "1"=1H, "2"=2H)
        if isinstance(scores_obj.get("0"), dict):
            p0 = scores_obj["0"]
            pair0 = _extract_pair(p0)
            if pair0 is not None:
                # Guard against settling an unfinished 1st-half/halftime score when status is omitted
                has_second_half = isinstance(scores_obj.get("2"), dict)
                updated_after_ft = False
                if kickoff is not None and isinstance(p0.get("updatedAt"), str):
                    try:
                        ko_utc = kickoff.replace(tzinfo=timezone.utc) if kickoff.tzinfo is None else kickoff.astimezone(timezone.utc)
                        updated_after_ft = timestamp(p0["updatedAt"]) >= ko_utc + timedelta(minutes=105)
                    except (ValueError, TypeError):
                        updated_after_ft = False
                if is_finished or has_second_half or updated_after_ft:
                    return ("FT", pair0[0], pair0[1])

    if not is_finished:
        return None

    # Shape 3: Generic completed score containers / top-level fields
    score_containers: List[Any] = []
    for key in ("score", "scores", "result"):
        block = record.get(key)
        if isinstance(block, dict):
            for sub in ("fulltime", "fullTime", "ft", "regularTime", "total"):
                if isinstance(block.get(sub), dict):
                    score_containers.append(block[sub])
            score_containers.append(block)
    score_containers.append(record)

    for container in score_containers:
        pair = _extract_pair(container)
        if pair is not None:
            return ("FT", pair[0], pair[1])
    return None


def extract_closing_sharp_prob(
    hist_payload: dict,
    market: str,
    line: Optional[float],
    selection: str,
    kickoff: datetime,
    sharp_book: str = "pinnacle",
) -> Optional[float]:
    """Extract last active pre-kickoff Pinnacle closing odds and compute de-vigged closing probability."""
    if market == "AH" and line is not None:
        base_line = round(-float(line) if selection == "AWAY" else float(line), 2)
    elif line is not None:
        base_line = round(float(line), 2)
    else:
        base_line = None

    mid = MARKET_ID_LOOKUP.get((market, base_line))
    if mid is None:
        return None

    bms = hist_payload.get("bookmakers") or hist_payload.get("bookmakerOdds") or {}
    bm_board = bms.get(sharp_book) or bms.get("pinnacle") or bms.get("pinnacle+30")
    if not isinstance(bm_board, dict):
        return None

    m_data = (bm_board.get("markets") or {}).get(str(mid))
    if not isinstance(m_data, dict):
        return None

    sides = SIDES[market]
    closing_prices = []
    for idx in range(len(sides)):
        oid = str(mid + idx)
        ticks = (m_data.get("outcomes") or {}).get(oid, {}).get("players", {}).get("0")
        if not isinstance(ticks, list):
            return None
        best_tick: Optional[Tuple[datetime, float]] = None
        for tk in ticks:
            if not isinstance(tk, dict) or tk.get("active") is not True:
                continue
            try:
                ts = timestamp(tk["createdAt"])
                pr = float(tk["price"])
            except (KeyError, ValueError, TypeError):
                continue
            if ts < kickoff and pr > 1.0:
                if best_tick is None or ts > best_tick[0]:
                    best_tick = (ts, pr)
        if best_tick is None:
            return None
        closing_prices.append(best_tick[1])

    try:
        fair_probs = devig_market(market, closing_prices)
    except ValueError:
        return None
    side_idx = sides.index(selection)
    return float(fair_probs[side_idx])


def _ensure_oddspapi_account_snapshot(
    conn,
    run,
    op_key: str,
    req_fn: Callable,
    state: Dict[str, Any],
) -> bool:
    """
    Lazily fetch unmetered OddsPapi `/account` (0 quota) before any Tier 3 `/scores` call.
    Returns True if quota snapshot succeeded and reported usage is below settlement cap (default 212/250 = 85%), else False.
    """
    if state.get("checked"):
        return bool(state.get("allowed"))
    state["checked"] = True
    state["allowed"] = False

    policy = resolve_quota_policy()
    settlement_cap = policy.oddspapi_settlement_cap
    budget_limit = policy.oddspapi_budget

    # Pre-check local monthly api_quota_ledger before making even an unmetered /account call
    with conn.transaction():
        monthly_used = conn.execute(
            """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
               WHERE provider = 'oddspapi'
                 AND month_key = date_trunc('month', clock_timestamp() AT TIME ZONE 'UTC')::date"""
        ).fetchone()[0]
    if int(monthly_used) >= settlement_cap:
        odds_papi_quota_alert(int(monthly_used), budget_limit)
        return False
    try:
        data, ledger_id = req_fn(conn, "oddspapi", "/account", run, 12, {}, op_key)
    except RuntimeError:
        return False

    current = data.get("current_subscription_id") if isinstance(data, dict) else None
    subs = [
        s
        for s in (data.get("subscriptions") or [])
        if isinstance(s, dict) and s.get("is_active") and (not current or s.get("subscription_id") == current)
    ]
    if len(subs) != 1:
        return False
    used = subs[0].get("request_count")
    limit = subs[0].get("request_limit")
    if type(used) is not int or type(limit) is not int or used < 0 or limit <= 0:
        return False

    with conn.transaction():
        conn.execute(
            "UPDATE public.api_quota_ledger SET reported_count=%s, reported_limit=%s WHERE id=%s",
            (used, limit, ledger_id),
        )

    effective_limit = budget_limit if policy.dynamic_env_active else limit
    odds_papi_quota_alert(max(used, int(monthly_used)), effective_limit)
    state["allowed"] = quota_available(
        used, 0, 0, 0, int(monthly_used), effective_limit, settlement_cap, 1, is_settlement=True
    )
    return bool(state["allowed"])


def settle_pending_picks(
    conn,
    *,
    dry_run: bool = False,
    archive_only: bool = False,
    skip_clv: bool = False,
    odds_api_key: Optional[str] = None,
    oddspapi_key: Optional[str] = None,
    req_fn: Callable = request,
    sleep_fn: Callable[[float], None] = time.sleep,
    now_utc: Optional[datetime] = None,
    matcher: Optional[TeamMatcher] = None,
    settled_ids: Optional[list] = None,
) -> Dict[str, int]:
    """
    Settle ACTIVE and SHADOW rows alike. best_odds is the immutable net price;
    bookmaker offers and reference stakes do not change flat-unit settlement.
    Zero overdue PENDING picks -> returns immediately with ZERO external API calls.
    """
    run = uuid4()
    stats: Dict[str, int] = defaultdict(int)
    now = now_utc or datetime.now(timezone.utc)

    with conn.transaction():
        rows = conn.execute(
            """
            SELECT pick_id, provider_fixture_id, league_code, kickoff_utc, home_team, away_team,
                   market, line, selection, best_odds, split_part(fixture_key, ':', 1)
            FROM public.salmo_picks_ledger
            WHERE settlement_status = 'PENDING'
              AND kickoff_utc < LEAST(%s::timestamptz, statement_timestamp()) - INTERVAL '130 minutes'
            ORDER BY kickoff_utc, pick_id
            """,
            (now,),
        ).fetchall()

    stats["eligible"] = len(rows)
    if not rows:
        # Clean zero-pending fast exit: zero external API calls
        return dict(stats)

    if matcher is None:
        try:
            with conn.transaction():
                matcher = TeamMatcher.from_database(conn)
        except Exception:
            matcher = TeamMatcher()

    allow_tier1 = bool(odds_api_key) and not archive_only and not dry_run
    allow_tier3 = bool(oddspapi_key) and not archive_only and not dry_run

    # Group eligible recent leagues for Tier 1, including private shadow rows.
    tier1_cache: Dict[str, Optional[List[dict]]] = {}
    if allow_tier1:
        recent_leagues: List[str] = []
        for row in rows:
            code = row[2]
            ko = row[3]
            if code not in LEAGUE_SPORT_KEYS:
                continue
            ko_utc = ko.replace(tzinfo=timezone.utc) if ko.tzinfo is None else ko.astimezone(timezone.utc)
            if (now - ko_utc).total_seconds() <= TIER1_MAX_AGE_SECONDS and code not in recent_leagues:
                recent_leagues.append(code)

        for code in recent_leagues:
            sport_key = LEAGUE_SPORT_KEYS[code]
            try:
                data, _ = req_fn(
                    conn,
                    "the_odds_api",
                    f"/sports/{sport_key}/scores/",
                    run,
                    len(LEAGUE_SPORT_KEYS),
                    {"daysFrom": 3},
                    odds_api_key,
                )
                tier1_cache[code] = data if isinstance(data, list) else []
                stats["tier1_api_calls"] += 1
            except TheOddsApiQuotaStop:
                tier1_cache[code] = None
                stats["tier1_skipped_quota"] += 1
                break
            except RuntimeError:
                tier1_cache[code] = None
                stats["tier1_errors"] += 1

    tier3_cache: Dict[str, Optional[ScoreResult]] = {}
    tier3_snapshot_state: Dict[str, Any] = {}
    hist_cache: Dict[str, Optional[dict]] = {}

    for pid, provider_fid, code, ko, h, a, market, line, side, sealed_net_odds, data_provider in rows:
        oddspapi_fid = provider_fid if data_provider == "oddspapi" else None
        if code not in SETTLEMENT_LEAGUES:
            stats["unmapped"] += 1
            continue

        ko_utc = ko.replace(tzinfo=timezone.utc) if ko.tzinfo is None else ko.astimezone(timezone.utc)
        res: Optional[ScoreResult] = None
        source_tier: Optional[str] = None

        # Tier 1: The Odds API `/v4/sports/{sport_key}/scores/?daysFrom=3`
        if tier1_cache.get(code):
            res = parse_the_odds_api_score(tier1_cache[code] or [], code, ko_utc, h, a, matcher=matcher)
            if res is not None:
                source_tier = "tier1"

        # Tier 2: Supabase `archive.matches_canonical` (0 API cost)
        if res is None:
            with conn.transaction():
                res = archive_result(conn, code, ko_utc, h, a, matcher=matcher)
            if res is not None:
                source_tier = "tier2"

        # Tier 3: Final Fallback — OddsPapi `GET /v4/scores?fixtureId=...` (85% hard cap, >= 1.1s sleep)
        if res is None and allow_tier3 and oddspapi_fid:
            if provider_fid not in tier3_cache:
                if _ensure_oddspapi_account_snapshot(conn, run, oddspapi_key, req_fn, tier3_snapshot_state):
                    tier3_cap = 30 if resolve_quota_policy().oddspapi_budget >= 10000 else 12
                    try:
                        score_data, _ = req_fn(
                            conn,
                            "oddspapi",
                            "/scores",
                            run,
                            tier3_cap,
                            {"fixtureId": provider_fid},
                            oddspapi_key,
                        )
                        tier3_cache[provider_fid] = parse_oddspapi_score(
                            score_data, fixture_id=provider_fid, kickoff=ko_utc
                        )
                        stats["tier3_api_calls"] += 1
                    except OddsPapiQuotaStop:
                        tier3_snapshot_state["allowed"] = False
                        tier3_cache[provider_fid] = None
                        stats["tier3_skipped_quota"] += 1
                    except RuntimeError:
                        tier3_cache[provider_fid] = None
                        stats["tier3_errors"] += 1
                    sleep_fn(TIER3_SLEEP_SECONDS)
                else:
                    tier3_cache[provider_fid] = None
                    stats["tier3_skipped_quota"] += 1
            res = tier3_cache.get(provider_fid)
            if res is not None:
                source_tier = "tier3"

        if res is None:
            stats["unresolved"] += 1
            continue

        if source_tier:
            stats[f"{source_tier}_resolved"] += 1

        outcome, hg, ag = res
        line_f = float(line) if line is not None else None
        settled = "VOID" if outcome == "VOID" else status(hg, ag, market, line_f, side)

        # Zero-quota Pinnacle closing CLV lookup via GET /v4/historical-odds (>= 5.2s sleep)
        closing_prob = None
        clv_pct = None
        if settled != "VOID" and not skip_clv and not dry_run and data_provider == "the_odds_api" and market == "ML":
            with conn.transaction():
                closing_prob = archive_closing_ml_prob(conn, code, ko_utc, h, a, side, matcher)
        if settled != "VOID" and not skip_clv and oddspapi_key and not dry_run and oddspapi_fid:
            if provider_fid not in hist_cache:
                try:
                    hist_data, _ = req_fn(
                        conn,
                        "oddspapi",
                        "/historical-odds",
                        run,
                        200,
                        {"fixtureId": provider_fid, "bookmakers": "pinnacle"},
                        oddspapi_key,
                    )
                    hist_cache[provider_fid] = hist_data
                    stats["clv_fetches"] += 1
                except RuntimeError:
                    hist_cache[provider_fid] = None
                sleep_fn(CLV_SLEEP_SECONDS)

            if hist_cache.get(provider_fid):
                closing_prob = extract_closing_sharp_prob(
                    hist_cache[provider_fid], market, line_f, side, ko_utc
                )
        if closing_prob is not None:
            clv_pct = round((closing_prob * float(sealed_net_odds) - 1.0) * 100.0, 4)

        if dry_run:
            stats["would_settle"] += 1
            continue

        with conn.transaction():
            updated = conn.execute(
                """
                UPDATE public.salmo_picks_ledger
                SET settlement_status = %s,
                    final_home_goals = %s,
                    final_away_goals = %s,
                    pnl_units = %s,
                    closing_sharp_prob = %s,
                    clv_pct = %s,
                    settled_at = clock_timestamp()
                WHERE pick_id = %s AND settlement_status = 'PENDING'
                """,
                (settled, hg, ag, pnl(settled, sealed_net_odds), closing_prob, clv_pct, pid),
            ).rowcount
            stats["settled"] += updated
            if updated and settled_ids is not None:
                settled_ids.append(pid)

    return dict(stats)


@alert_on_failure("settlement")
def main() -> int:
    parser = argparse.ArgumentParser(
        description="SALMO Multi-Source Zero-Cost Auto-Settlement & Zero-Quota Pinnacle CLV Engine"
    )
    parser.add_argument("--dry-run", action="store_true", help="Evaluate without writing settlements or paid API calls")
    parser.add_argument("--archive-only", action="store_true", help="Use Tier 2 archive.matches_canonical only")
    parser.add_argument("--skip-clv", action="store_true", help="Skip both historical-odds and archived closing CLV")
    args = parser.parse_args()

    configure()
    odds_api = None if args.archive_only else the_odds_api_key()
    try:
        op_key = odds_key()
    except RuntimeError:
        op_key = None

    with connect() as conn:
        settled_ids = []
        result = settle_pending_picks(
            conn,
            dry_run=args.dry_run,
            archive_only=args.archive_only,
            skip_clv=args.skip_clv,
            odds_api_key=odds_api,
            oddspapi_key=op_key,
            settled_ids=settled_ids,
        )
        if not args.dry_run:
            with conn.transaction():
                record_run(conn, "settlement", result.get("settled", 0))
            conn.commit()
            notify_settlement(conn, settled_ids)

    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
