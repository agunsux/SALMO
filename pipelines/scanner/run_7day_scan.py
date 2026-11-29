"""
SALMO / HandicapLab — Quota-Guarded 7-Day Live Prematch +EV Scanner.

Uses OddsPapi v4 `/v4/odds-by-tournaments` with exact 2 batches of 5 tournamentIds
across 6 bookmakers (1 Sharp Anchor + 5 Non-Clone Soft Books) = 12 billable calls TOTAL.
Supports ML, Quarter-Line AH, ALL Asian Goal Lines (0.75..4.25), and Shadow BTTS,
with strict FeedOutlierGuard (EV <= +15%), odds band [1.50, 4.50], dynamic best-line
selection per (fixture, market), and cryptographic SHA-256 pre-kickoff sealing.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from math import isfinite
from pathlib import Path
from statistics import median
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4
from zoneinfo import ZoneInfo

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from rapidfuzz import fuzz

from pipelines.archive.config import DEFAULT_CACHE_DIR, LEAGUE_REGISTRY, REPO_ROOT
from pipelines.quant.features import classify_regime
from pipelines.quant.score_matrix import dixon_coles_matrix
from pipelines.scanner.league_registry import LEAGUES, POPULAR, build_league_batches as build_batches
from pipelines.scanner.pricing import (
    SIDES,
    anchor,
    devig_market,
    distribution,
    exact_ev,
    power,
    score_matrix_from_sharp_odds,
)
from pipelines.scanner.probe_oddspapi import SOFT_ROSTER_FALLBACKS, SOFT_ROSTER_PRIMARY, probe
from pipelines.scanner.providers import configure, connect, odds_key, request
from pipelines.scanner.seal import insert_pick

SHARP_SLUGS: Dict[str, str] = {
    "pinnacle": "pinnacle",
    "pinnacle+30": "pinnacle",
    "singbet": "singbet",
    "sbobet": "sbobet",
    "betfair-ex": "betfair_exchange",
}
SOFT_SLUGS: Tuple[str, ...] = (*SOFT_ROSTER_PRIMARY, *SOFT_ROSTER_FALLBACKS)

# Verified directly against data/research/oddspapi_cache/oddspapi_markets_dictionary.json (sportId=10, fulltime)
MARKETS: Dict[int, Tuple[str, Optional[float]]] = {
    101: ("ML", None),
    104: ("BTTS", None),
    **{k: ("OU", 0.5 + i) for i, k in enumerate((106, 108, 1010, 1012, 1014))},
    **{
        10160 + 2 * i: ("OU", line)
        for i, line in enumerate((0.75, 1.0, 1.25, 1.75, 2.0, 2.25, 2.75, 3.0, 3.25, 3.75, 4.0, 4.25))
    },
    **{1024 + 2 * i: ("AH", -6.0 + i / 4.0) for i in range(38)},
    **{10100 + 2 * i: ("AH", 3.5 + i / 4.0) for i in range(11)},
}

# Reverse lookup for settlement CLV resolution: (market, home_or_total_line) -> marketId
MARKET_ID_LOOKUP: Dict[Tuple[str, Optional[float]], int] = {
    (mkt, None if line is None else round(float(line), 2)): mid for mid, (mkt, line) in MARKETS.items()
}


def timestamp(value: str) -> datetime:
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("Missing timestamp offset")
    return d


def parse_boards(item: dict, now: datetime, kickoff: datetime):
    """
    Parse active, non-suspended bookmaker markets from an OddsPapi v4 fixture payload.
    Built-in stale-odds filter: rejects bookmakerIsActive!=True, suspended!=False,
    marketActive!=True, active!=True, post-kickoff timestamps, or quotes older than 14 days.
    """
    max_age = now - timedelta(days=14)
    max_future_skew = now + timedelta(minutes=5)
    for book, board in (item.get("bookmakerOdds") or {}).items():
        if not isinstance(board, dict):
            continue
        if board.get("bookmakerIsActive") is not True or board.get("suspended") is not False:
            continue
        for raw_id, raw in (board.get("markets") or {}).items():
            if not isinstance(raw, dict) or not raw_id.isdigit():
                continue
            mid = int(raw_id)
            if mid not in MARKETS or raw.get("marketActive") is not True:
                continue
            market, line = MARKETS[mid]
            prices: List[float] = []
            for i in range(len(SIDES[market])):
                p = (raw.get("outcomes") or {}).get(str(mid + i), {}).get("players", {}).get("0", {})
                if not isinstance(p, dict):
                    break
                try:
                    raw_ts = p.get("bookmakerChangedAt") or p.get("changedAt")
                    ts = timestamp(raw_ts)
                    price = float(p["price"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    break
                if not (
                    p.get("active") is True
                    and isfinite(price)
                    and price > 1.0
                    and max_age <= ts < kickoff
                    and ts <= max_future_skew
                ):
                    break
                prices.append(price)
            if len(prices) == len(SIDES[market]):
                yield (market, line), book, prices


def read_policy() -> Tuple[Dict[Tuple[str, str], dict], Dict[str, float]]:
    source = (REPO_ROOT / "src/lib/archive/edgePolicyConfig.ts").read_text(encoding="utf-8")
    decode = json.JSONDecoder().raw_decode
    pockets = decode(source.split("LEAGUE_MARKET_EDGE_POLICIES: LeagueMarketEdgePolicy[] =", 1)[1].lstrip())[0]
    weights = decode(source.split("HYBRID_BLEND_WEIGHTS: Record<string, number> =", 1)[1].lstrip())[0]
    return {(p["leagueCode"], p["market"]): p for p in pockets}, weights


def _norm_team(name: str) -> str:
    return "".join(c for c in name.casefold() if c.isalnum())


def _resolve_team_id(name: str, aliases: Dict[str, set]) -> Optional[str]:
    key = _norm_team(name)
    if key in aliases and len(aliases[key]) == 1:
        return next(iter(aliases[key]))
    # Fuzzy match within same league via rapidfuzz token_sort_ratio >= 85
    best_score = 0.0
    best_id: Optional[str] = None
    lower = name.casefold().strip()
    for alias_key, ids in aliases.items():
        if len(ids) != 1:
            continue
        score = fuzz.token_sort_ratio(lower, alias_key)
        if score > best_score:
            best_score = score
            best_id = next(iter(ids))
    return best_id if best_score >= 85.0 else None


def _calendar_regime_fallback(kickoff: datetime) -> str:
    if kickoff.month in (7, 8, 9):
        return "EARLY_SEASON"
    if kickoff.month in (4, 5, 6):
        return "LATE_SEASON"
    return "MID_SEASON"


def archive_anchor(history, team_aliases, code: str, kickoff: datetime, teams: Tuple[str, str], asof: datetime):
    """
    Strictly point-in-time Elo + Dixon-Coles score matrix and season matchday regime
    from `archive.matches_canonical` (match_date < min(asof, kickoff)).
    """
    cutoff = min(asof.date(), kickoff.date())
    rows = [r[:-1] for r in history if r[-1] < cutoff]
    if len(rows) < 60:
        return None, _calendar_regime_fallback(kickoff)

    aliases: Dict[str, set] = defaultdict(set)
    for h_id, a_id, _, __, hn, an, ___ in rows:
        aliases[_norm_team(hn)].add(h_id)
        aliases[_norm_team(an)].add(a_id)
    for alias_name, team_id in team_aliases:
        aliases[_norm_team(alias_name)].add(team_id)

    season_start = kickoff.year - (kickoff.month < 7)
    season = f"{season_start % 100:02d}{(season_start + 1) % 100:02d}"
    games = Counter(t for x, y, _, __, ___, ____, s in rows if s == season for t in (x, y))
    league_median_md = int(median(games.values())) + 1 if games else None
    fallback_regime = classify_regime(league_median_md, code) if league_median_md else _calendar_regime_fallback(kickoff)

    h = _resolve_team_id(teams[0], aliases)
    a = _resolve_team_id(teams[1], aliases)
    if not h or not a or h == a:
        return None, fallback_regime

    min_played = min(games[h], games[a])
    regime = classify_regime(min_played + 1, code) if min_played > 0 else fallback_regime

    elo: Dict[str, float] = defaultdict(lambda: 1500.0)
    for x, y, hg, ag, *_ in rows:
        expect = 1.0 / (1.0 + 10.0 ** ((elo[y] - elo[x] - 65.0) / 400.0))
        change = 20.0 * ((1.0 if hg > ag else 0.5 if hg == ag else 0.0) - expect)
        elo[x] += change
        elo[y] -= change

    recent = rows[-400:]
    mu = sum(r[2] + r[3] for r in recent) / len(recent)
    share = min(0.75, max(0.25, 1.0 / (1.0 + 10.0 ** ((elo[a] - elo[h] - 65.0) / 700.0))))
    return dixon_coles_matrix(mu * share, mu * (1.0 - share)), regime


def _sharp_grid_fallback(boards: dict) -> Optional[Any]:
    """Derive zero-leakage prematch Dixon-Coles matrix from the fixture's own sharp ML + OU 2.5 odds."""
    ml_probs = None
    ou25_over = None
    ml_books = boards.get(("ML", None), {})
    for s in ("pinnacle", "pinnacle+30", "singbet", "sbobet"):
        if s in ml_books:
            try:
                ml_probs = devig_market("ML", ml_books[s])
                break
            except ValueError:
                pass
    ou_books = boards.get(("OU", 2.5), {})
    for s in ("pinnacle", "pinnacle+30", "singbet", "sbobet"):
        if s in ou_books:
            try:
                ou25_over = power(ou_books[s])[0]
                break
            except ValueError:
                pass
    if ml_probs is None and ou25_over is None:
        return None
    return score_matrix_from_sharp_odds(ml_probs=ml_probs, ou25_over_prob=ou25_over)


def correlated_side_group(market: str, selection: str) -> str:
    """
    Partition markets into orthogonal bankroll risk buckets per fixture:
    - Same-team match result & Asian Handicap share exposure (`SIDE_HOME` / `SIDE_AWAY`)
      so a fixture never seals both e.g. ML HOME and AH HOME +0.5 simultaneously.
    - `SIDE_DRAW`, `TOTAL` (Asian O/U), and `BTTS` remain orthogonal groups.
    """
    m = market.upper()
    s = selection.upper()
    if m in ("ML", "AH"):
        return f"SIDE_{s}"
    if m == "OU":
        return "TOTAL"
    if m == "BTTS":
        return "BTTS"
    return f"{m}_{s}"


def prices_for_fixture(boards, grid, code: str, regime: str, pockets, weights, metrics: Counter):
    """
    Evaluate ALL available markets (ML, AH quarter/half/integer, Asian Totals 0.75..4.25, BTTS)
    against Sharp Anchor (Pinnacle primary, Singbet/SBOBET fallback) or >=4-book consensus,
    selecting at most one highest-+EV pick per (fixture, market) and per (fixture, correlated_side_group).
    """
    effective_grid = grid if grid is not None else _sharp_grid_fallback(boards)
    is_popular = LEAGUES[code].group == POPULAR
    hc_floor = 3.5 if is_popular else 3.0
    std_floor = 2.0 if is_popular else 2.5

    best_by_market: Dict[str, dict] = {}
    tier_priority = {"HIGH_CONFIDENCE": 2, "STANDARD_VALUE": 1, "SHADOW": 0}
    for (market, line), books in boards.items():
        candidates = [b for b in SOFT_SLUGS if b in books]
        if not candidates:
            continue

        # Priority 1: Direct Sharp Book (pinnacle / pinnacle+30 -> singbet -> sbobet)
        sharp = next((b for b in ("pinnacle", "pinnacle+30", "singbet", "sbobet") if b in books), None)
        if not sharp and len(candidates) < 4:
            continue

        policy_market = "OU25" if market == "OU" else market

        for i, side in enumerate(SIDES[market]):
            signed = -line if (market == "AH" and side == "AWAY") else line
            needs_grid = (market == "AH") or (market == "OU" and line is not None and abs((line % 1.0) - 0.5) > 1e-6)
            dist = distribution(effective_grid, market, signed, side) if effective_grid is not None else None
            if dist is None and needs_grid:
                metrics["split_boards_without_grid"] += 1
                continue

            risk = 1.0 - dist["PUSH"] - 0.5 * (dist["HALF_WIN"] + dist["HALF_LOSS"]) if dist else 1.0
            model_prob = (dist["WIN"] + 0.5 * dist["HALF_WIN"]) / risk if (dist and risk > 1e-9) else None

            for book in candidates:
                odds = books[book][i]
                if not (1.50 <= odds <= 4.50):
                    continue

                if sharp:
                    try:
                        fair = devig_market(market, books[sharp])[i]
                    except ValueError:
                        continue
                    sharp_source = SHARP_SLUGS[sharp]
                    strategy_tag = "M4_TOPDOWN_SHARP"
                else:
                    # Leave-one-out >=4-book de-vigged consensus blended with calibrated archive anchor
                    pool_books = [b for b in candidates if b != book]
                    if len(pool_books) < 3:
                        continue
                    try:
                        pool = [devig_market(market, books[b]) for b in pool_books]
                    except ValueError:
                        continue
                    m = [median(p[j] for p in pool) for j in range(len(SIDES[market]))]
                    tot_m = sum(m)
                    m = [v / tot_m for v in m]
                    w = weights.get(f"tier{LEAGUE_REGISTRY[code].tier}_{policy_market}_{regime}", 0.0)
                    if model_prob is not None and 0.0 < model_prob < 1.0 and w > 0.0:
                        if market == "ML" and effective_grid is not None:
                            blend = [
                                v ** (1.0 - w) * max(1e-6, distribution(effective_grid, "ML", None, s)["WIN"]) ** w
                                for v, s in zip(m, SIDES["ML"])
                            ]
                            fair = blend[i] / sum(blend)
                        else:
                            p_b = (m[i] ** (1.0 - w)) * (model_prob ** w)
                            q_b = ((1.0 - m[i]) ** (1.0 - w)) * ((1.0 - model_prob) ** w)
                            fair = p_b / (p_b + q_b)
                    else:
                        fair = m[i]
                    sharp_source = "sharp_consensus_devig"
                    strategy_tag = "M3_HYBRID_ASIAN" if (market in ("AH", "OU")) else "M4_TOPDOWN_CONSENSUS"

                if not (0.01 < fair < 0.99):
                    continue

                try:
                    ev = 100.0 * (exact_ev(anchor(dist, fair), odds) if dist is not None else (fair * odds - 1.0))
                except ValueError:
                    continue

                # Hard FeedOutlierGuard: reject stale/broken feeds > +15.0% EV
                if ev > 15.0:
                    metrics["outlier_rejections"] += 1
                    continue

                # Fixed OU 2.5 requires stricter EV >= +4.0% (bypassed in favor of Asian Goal Lines)
                if market == "OU" and line is not None and abs(line - 2.5) < 1e-6 and ev < 4.0:
                    metrics["ou25_strict_filtered"] += 1
                    continue

                if ev < std_floor:
                    continue

                # Tier classification respecting hard invariants & DB CHECK constraints
                if market == "BTTS":
                    # BTTS strictly RESEARCH_ONLY / SHADOW
                    if ev < 3.0:
                        continue
                    tier = "SHADOW"
                    is_published = False
                elif sharp is not None and regime != "LATE_SEASON":
                    if ev >= hc_floor:
                        tier = "HIGH_CONFIDENCE"
                        is_published = True
                    else:
                        tier = "STANDARD_VALUE"
                        is_published = True
                else:
                    tier = "SHADOW"
                    is_published = False

                metrics[f"candidates_{tier}"] += 1
                row = dict(
                    market=market,
                    line=signed,
                    side=side,
                    odds=round(odds, 6),
                    book=book,
                    ev=round(ev, 6),
                    prob=round(fair, 10),
                    model=round(model_prob, 10) if model_prob is not None else None,
                    tier=tier,
                    published=is_published,
                    sharp=sharp_source,
                    strategy=strategy_tag,
                )

                # Dynamic Line Selector: 1 optimal line per (fixture, market_family)
                prev = best_by_market.get(market)
                if prev is None or (tier_priority[row["tier"]], row["ev"]) > (
                    tier_priority[prev["tier"]],
                    prev["ev"],
                ):
                    best_by_market[market] = row

    # Correlated Side Bankroll Guardrail: keep only single highest-(tier, EV) pick per
    # (fixture_key, correlated_side_group), preventing simultaneous 2-Unit exposure on
    # correlated ML HOME + AH HOME (or ML AWAY + AH AWAY) while keeping orthogonal OU/BTTS.
    best_by_group: Dict[str, dict] = {}
    ranked_candidates = sorted(
        best_by_market.values(),
        key=lambda r: (tier_priority[r["tier"]], r["ev"]),
        reverse=True,
    )
    for row in ranked_candidates:
        grp = correlated_side_group(row["market"], row["side"])
        if grp in best_by_group:
            metrics["correlated_side_pruned"] += 1
            continue
        best_by_group[grp] = row

    return list(best_by_group.values())


def evaluate(
    conn,
    boards: List[Any],
    leagues: List[str],
    start: datetime,
    end: datetime,
    publish: bool,
    store_shadow: bool = False,
) -> dict:
    now = datetime.now(timezone.utc)
    desks = {LEAGUES[c].tournament: c for c in leagues}
    fixtures: Dict[str, Tuple[tuple, dict]] = {}
    book_counts: Dict[str, set] = defaultdict(set)
    counts: Counter = Counter()
    pockets, weights = read_policy()

    for page in boards:
        if not isinstance(page, list):
            raise RuntimeError("Unexpected OddsPapi batch schema (expected list of fixtures)")
        for item in page:
            if not isinstance(item, dict):
                continue
            code = desks.get(item.get("tournamentId"))
            if not code:
                continue
            try:
                kickoff = timestamp(item["startTime"])
            except (KeyError, ValueError, TypeError):
                continue
            if not (max(now + timedelta(minutes=15), start) <= kickoff < end):
                continue
            if item.get("sportId") != 10 or item.get("statusId") != 0 or item.get("trueStartTime"):
                continue
            fid = str(item["fixtureId"])
            sig = (code, kickoff, str(item["participant1Name"]), str(item["participant2Name"]))
            fixture_sig, quotes = fixtures.setdefault(fid, (sig, defaultdict(dict)))
            if fixture_sig != sig:
                raise RuntimeError(f"Conflicting provider fixture identity for {fid}")
            for key, book, prices in parse_boards(item, now, kickoff):
                quotes[key][book] = prices
                book_counts[book].add(fid)

    histories = defaultdict(list)
    aliases = defaultdict(list)
    for code, *r in conn.execute(
        """
        SELECT league_code, home_team_id, away_team_id, home_goals, away_goals,
               home_team_name, away_team_name, season_code, match_date
        FROM archive.matches_canonical
        WHERE league_code = ANY(%s) AND match_date < %s
        ORDER BY match_date, kickoff_utc, home_team_id, away_team_id
        """,
        (leagues, now.date()),
    ):
        histories[code].append(r)

    for code, name, team in conn.execute(
        "SELECT league_code, source_team_name, canonical_team_id FROM archive.team_aliases WHERE league_code = ANY(%s)",
        (leagues,),
    ):
        aliases[code].append((name, team))

    # Preload already-sealed correlated side groups from public.salmo_picks_ledger so repeat
    # 7-day scans cannot stack correlated 1U exposure across ML and AH on the same fixture.
    sealed_groups_by_fixture: Dict[str, set[str]] = defaultdict(set)
    if fixtures:
        fkeys = [f"oddspapi:{fid}" for fid in fixtures.keys()]
        for fkey, ex_mkt, ex_sel in conn.execute(
            """
            SELECT fixture_key, market, selection
            FROM public.salmo_picks_ledger
            WHERE fixture_key = ANY(%s)
            """,
            (fkeys,),
        ):
            sealed_groups_by_fixture[str(fkey)].add(correlated_side_group(str(ex_mkt), str(ex_sel)))

    inserted: List[dict] = []
    preview_picks: List[dict] = []
    league_counts: Counter = Counter()

    for fid, ((code, kickoff, home, away), quotes) in sorted(fixtures.items(), key=lambda kv: kv[1][0][1]):
        league_counts[code] += 1
        if not quotes:
            continue
        fkey = "oddspapi:" + fid
        grid, regime = archive_anchor(histories[code], aliases[code], code, kickoff, (home, away), now)
        for row in prices_for_fixture(quotes, grid, code, regime, pockets, weights, counts):
            side_grp = correlated_side_group(row["market"], row["side"])
            if side_grp in sealed_groups_by_fixture[fkey]:
                counts["correlated_side_db_skipped"] += 1
                continue
            counts["selected_" + row["tier"]] += 1
            lg = LEAGUES[code]
            enriched = {
                **row,
                "fixture_key": fkey,
                "provider_id": fid,
                "result_id": None,
                "league_code": code,
                "league_name": lg.name,
                "group": lg.group,
                "home": home,
                "away": away,
                "kickoff": kickoff,
                "regime": regime,
            }
            preview_picks.append(
                {
                    "league_code": code,
                    "home_team": home,
                    "away_team": away,
                    "kickoff_utc": kickoff.isoformat(),
                    "market": row["market"],
                    "line": row["line"],
                    "selection": row["side"],
                    "tier": row["tier"],
                    "best_bookmaker": row["book"],
                    "best_odds": row["odds"],
                    "sharp_source": row["sharp"],
                    "sharp_fair_odds": round(1.0 / row["prob"], 4),
                    "ev_pct": round(row["ev"], 2),
                    "is_published": row["published"],
                }
            )
            should_persist = publish and (row["published"] or store_shadow)
            if should_persist:
                saved = insert_pick(conn, enriched)
                if saved:
                    sealed_groups_by_fixture[fkey].add(side_grp)
                    inserted.append(
                        {
                            "pick_id": str(saved[0]),
                            "seal_hash": saved[1],
                            "league_code": code,
                            "match": f"{home} vs {away}",
                            "kickoff_utc": kickoff.isoformat(),
                            "market": row["market"],
                            "line": row["line"],
                            "selection": row["side"],
                            "tier": row["tier"],
                            "best_bookmaker": row["book"],
                            "best_odds": row["odds"],
                            "sharp_fair_odds": round(1.0 / row["prob"], 4),
                            "ev_pct": round(row["ev"], 2),
                        }
                    )

    return {
        "fixtures_scanned": len(fixtures),
        "fixtures_by_league": {c: league_counts[c] for c in leagues},
        "active_quotes_by_book": {b: len(f) for b, f in sorted(book_counts.items())},
        "counts": dict(counts),
        "inserted_count": len(inserted),
        "inserted": inserted,
        "preview_count": len(preview_picks),
        "preview_high_confidence": [p for p in preview_picks if p["tier"] == "HIGH_CONFIDENCE"],
    }


def main() -> int:
    p = argparse.ArgumentParser(description="SALMO Quota-Guarded 7-Day Live Prematch +EV Scanner")
    p.add_argument("--days", type=int, default=7, choices=range(1, 8))
    p.add_argument("--leagues", default=",".join(LEAGUES.keys()))
    p.add_argument("--max-calls", type=int, default=12, choices=range(1, 13))
    p.add_argument("--start-date", type=date.fromisoformat, help="Window start date in WIB; end is +days")
    p.add_argument("--dry-run", action="store_true", help="Zero provider calls and zero DB writes")
    p.add_argument("--store-shadow", action="store_true", help="Also seal SHADOW picks (is_published=false)")
    p.add_argument("--snapshot-dir", type=Path, help="Replay local snapshot JSONs (dry-run only)")
    a = p.parse_args()

    if a.snapshot_dir and not a.dry_run:
        p.error("Local snapshot replay is dry-run only")
    leagues = list(dict.fromkeys(a.leagues.upper().split(",")))
    unknown = set(leagues) - set(LEAGUES.keys())
    if unknown:
        p.error(f"Unknown league code(s): {sorted(unknown)}")

    configure()
    now = datetime.now(timezone.utc)
    start = datetime.combine(a.start_date, datetime.min.time(), ZoneInfo("Asia/Jakarta")) if a.start_date else now
    end = start + timedelta(days=a.days)
    if end <= now:
        p.error("Scan horizon has expired")

    run = uuid4()
    boards: List[Any] = []
    quota_report: Dict[str, Any] = {"billable_calls_used": 0}

    with connect() as conn:
        if a.dry_run:
            if a.snapshot_dir:
                boards = [json.loads(f.read_bytes()) for f in sorted(a.snapshot_dir.glob("*.json"))]
        else:
            info = probe(conn, run, cap=a.max_calls, ensure_tournament_cache=True)
            roster = info["roster"]
            scan_books = roster["all_scan_slugs"]
            batches = build_batches(leagues, batch_size=5)
            total_needed = len(batches) * len(scan_books)
            if total_needed > a.max_calls:
                max_books = max(2, a.max_calls // len(batches))
                scan_books = scan_books[:max_books]
            if not roster["sharp_slug"] and len(scan_books) < 4:
                raise RuntimeError("No sharp bookmaker or >=4 soft bookmakers available within budget")

            snap_dir = DEFAULT_CACHE_DIR / "oddspapi_scans" / str(run)
            snap_dir.mkdir(parents=True, exist_ok=True)
            failed_calls: List[dict] = []
            calls_made = 0

            for b_idx, batch_codes in enumerate(batches, start=1):
                t_ids = ",".join(str(LEAGUES[c].tournament) for c in batch_codes)
                for book in scan_books:
                    try:
                        data, _ = request(
                            conn,
                            "oddspapi",
                            "/odds-by-tournaments",
                            run,
                            a.max_calls,
                            {
                                "tournamentIds": t_ids,
                                "bookmaker": book,
                                "language": "en",
                                "verbosity": 3,
                            },
                            odds_key(),
                        )
                        calls_made += 1
                        boards.append(data)
                        safe_book = book.replace("+", "_plus_")
                        (snap_dir / f"batch{b_idx}_{safe_book}.json").write_text(
                            json.dumps(data), encoding="utf-8"
                        )
                    except RuntimeError as exc:
                        calls_made += 1
                        failed_calls.append({"batch": batch_codes, "bookmaker": book, "error": str(exc)})
                    # Enforce OddsPapi /v4/odds-by-tournaments >= 1.1s cooldown
                    time.sleep(1.15)

            quota_report = {
                "scan_id": str(run),
                "plan": info["plan"],
                "account_used_before": info["used"],
                "account_limit": info["limit"],
                "billable_calls_used": calls_made,
                "estimated_used_after": info["used"] + calls_made,
                "roster": roster,
                "batches": batches,
                "snapshot_dir": str(snap_dir),
                "failed_calls": failed_calls,
            }

        with conn.transaction():
            if a.dry_run:
                conn.execute("SET TRANSACTION READ ONLY")
            result = evaluate(conn, boards, leagues, start, end, publish=not a.dry_run, store_shadow=a.store_shadow)

    print(json.dumps({"quota": quota_report, "scan": result}, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
