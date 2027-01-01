"""
SALMO / HandicapLab — Quota-Guarded 7-Day Live Prematch +EV Scanner.

Uses OddsPapi tournament batches (6 calls for Core-5, 12 for all leagues), with
The Odds API EU moneyline odds as an automatic quota fallback.
Supports ML, Quarter-Line AH, ALL Asian Goal Lines (0.75..4.25), and Shadow BTTS,
with strict FeedOutlierGuard (EV <= +15%), odds band [1.45, 4.50], dynamic best-line
selection per (fixture, market), and cryptographic SHA-256 pre-kickoff sealing.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
from datetime import date, datetime, timedelta, timezone
import json
import logging
from math import isfinite
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


from pipelines.archive.config import DEFAULT_CACHE_DIR, LEAGUE_REGISTRY, REPO_ROOT
from pipelines.archive.transform.team_matcher import normalize_team_name
from pipelines.quant.features import classify_regime
from pipelines.quant.data_loader import var_era_start
from pipelines.quant.models import fit_live_league_params
from pipelines.quant.score_matrix import dixon_coles_matrix
from pipelines.scanner.league_registry import (
    ALL_SCAN_LEAGUES,
    BASELINE_10_LEAGUES,
    BATCH3_SHADOW_LEAGUES,
    EUROPEAN_EARLY_START_MONTHS,
    EUROPEAN_MAIN_MONTHS,
    LEAGUES,
    PAID_STAGE1_EXTRA_LEAGUES,
    POPULAR,
    SHADOW_EXPANSION_CODES,
    build_league_batches as build_batches,
    is_league_in_season,
)
from pipelines.scanner.pricing import (
    SIDES,
    devig_market,
    distribution,
    power,
    score_matrix_from_sharp_odds,
)
from pipelines.scanner.probe_oddspapi import SOFT_ROSTER_FALLBACKS, SOFT_ROSTER_PRIMARY, probe
from pipelines.scanner.providers import (
    ODDSPAPI_SAFE_MONTHLY_CAP,
    THE_ODDS_API_BOOSTER_MONTHLY_CAP,
    OddsPapiQuotaStop,
    OddsPapiUnavailable,
    TheOddsApiProvider,
    TheOddsApiQuotaStop,
    check_local_oddspapi_quota,
    check_local_the_odds_api_quota,
    compute_throttle_plan,
    configure,
    connect,
    odds_key,
    prioritize_leagues_for_throttle,
    quota_available,
    request,
    resolve_expansion_shadow_policy,
    resolve_quota_policy,
    the_odds_api_key,
)
from pipelines.scanner.seal import digest, insert_pick
from pipelines.scanner.bookmaker_offers import SHARP_BOOKS, rank_offers
from pipelines.scanner.admin_alert import alert_on_failure, send_admin_alert, record_run
from pipelines.scanner.telegram_notify import notify_scan, save_scan_batch
from pipelines.scanner.fair_price_telemetry import (
    build_matrix_signals,
    build_observations,
    write_matrix_signals,
    write_observations,
)
from pipelines.scanner.team_dedupe import build_alias_lookup, fixtures_match_for_dedupe

MODEL_VERSION = "live-dc-elo-bivariate-v1"
POLICY_PATH = REPO_ROOT / "src/lib/archive/edgePolicyConfig.ts"
logger = logging.getLogger(__name__)


def _phase11k_log(event: str, **fields: object) -> None:
    """Telemetry must never interrupt the scan, including on logging failure."""
    try:
        logger.warning('%s %s', event, ' '.join(f'{key}={value}' for key, value in fields.items()))
    except Exception:
        pass


def _phase11k_error(stage: str, exc: Exception) -> None:
    """Use an entirely redacted message: arbitrary provider errors can contain secrets."""
    try:
        tb = exc.__traceback__
        while tb and tb.tb_next:
            tb = tb.tb_next
        location = f'{Path(tb.tb_frame.f_code.co_filename).name}:{tb.tb_lineno}' if tb else 'unknown:0'
        _phase11k_log('PHASE11K_MATRIX_ERROR', stage=stage, error_type=type(exc).__name__,
                      location=location, message='[redacted]')
    except Exception:
        pass

# App-owned UUIDv8 prefixes distinguish successful production scan modes in the
# existing ops table without repurposing model/policy fields or requiring DDL.
SCAN_OPS_PREFIX = {"full": "5a1f0900", "ml-booster": "5a1f0901"}


def successful_scan_ops_id(mode: str) -> UUID:
    bits = uuid4().hex
    return UUID(hex=SCAN_OPS_PREFIX[mode] + bits[8:12] + "8" + bits[13:])


def recent_scan_success(conn, mode: str) -> bool:
    return conn.execute(
        """SELECT EXISTS (
               SELECT 1 FROM public.salmo_ops_runs
               WHERE job = 'scanner' AND finished_at >= clock_timestamp() - interval '5 hours'
                 AND run_id::text LIKE %s
           )""",
        (f"{SCAN_OPS_PREFIX[mode]}-____-8%",),
    ).fetchone()[0]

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


def parse_boards(item: dict, now: datetime, kickoff: datetime, *, with_timestamps=False):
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
            prices: List[Optional[float]] = [None] * len(SIDES[market])
            times = [None] * len(prices)
            for i in range(len(SIDES[market])):
                p = (raw.get("outcomes") or {}).get(str(mid + i), {}).get("players", {}).get("0", {})
                if not isinstance(p, dict):
                    continue
                try:
                    raw_ts = p.get("bookmakerChangedAt") or p.get("changedAt")
                    ts = timestamp(raw_ts)
                    price = float(p["price"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if not (
                    p.get("active") is True
                    and isfinite(price)
                    and price > 1.0
                    and max_age <= ts < kickoff
                    and ts <= max_future_skew
                ):
                    continue
                prices[i] = price
                times[i] = ts
            if with_timestamps and any(p is not None for p in prices):
                yield (market, line), book, prices, times
            elif all(p is not None for p in prices):
                yield (market, line), book, prices


def read_policy(source=None) -> Tuple[Dict[Tuple[str, str], dict], Dict[str, float]]:
    if source is None:
        source = POLICY_PATH.read_text(encoding="utf-8")
    decode = json.JSONDecoder().raw_decode
    pockets = decode(source.split("LEAGUE_MARKET_EDGE_POLICIES: LeagueMarketEdgePolicy[] =", 1)[1].lstrip())[0]
    weights = decode(source.split("HYBRID_BLEND_WEIGHTS: Record<string, number> =", 1)[1].lstrip())[0]
    return {(p["leagueCode"], p["market"]): p for p in pockets}, weights


def select_leagues(leagues, core_only):
    if not core_only:
        return leagues
    pockets, _ = read_policy()
    go_leagues = {code for (code, _), pocket in pockets.items() if pocket["status"] == "GO"}
    return [code for code in leagues if code in go_leagues]


def pocket_status(pockets, code, market):
    if code in BATCH3_SHADOW_LEAGUES or code in SHADOW_EXPANSION_CODES:
        return "SHADOW" if market in ("ML", "AH", "OU", "BTTS") else "DISABLED"
    status = pockets.get((code, "OU25" if market == "OU" else market), {}).get("status")
    if market == "BTTS":
        return "SHADOW" if status in ("GO", "SHADOW", "PILOT_WATCHLIST") else "DISABLED"
    if status == "GO":
        return "ACTIVE"
    if status == "PILOT_WATCHLIST":
        return "PILOT"
    if status == "SHADOW":
        return "SHADOW"
    return "DISABLED"


def _norm_team(name: str) -> str:
    normalized = normalize_team_name(name)
    if normalized == "erzurumspor":
        return normalized
    return "".join(c for c in name.casefold() if c.isalnum())


def _resolve_team_id(name: str, aliases: Dict[str, set]) -> Optional[str]:
    ids = aliases.get(_norm_team(name), set())
    return next(iter(ids)) if len(ids) == 1 else None


def _calendar_regime_fallback(kickoff: datetime, code: Optional[str] = None) -> str:
    if code is not None and code in ALL_SCAN_LEAGUES:
        months = ALL_SCAN_LEAGUES[code].active_months
        if months not in (EUROPEAN_MAIN_MONTHS, EUROPEAN_EARLY_START_MONTHS) and kickoff.month in months:
            idx = months.index(kickoff.month)
            if idx < 2:
                return "EARLY_SEASON"
            if idx >= len(months) - 2:
                return "LATE_SEASON"
            return "MID_SEASON"
    if kickoff.month in (7, 8, 9):
        return "EARLY_SEASON"
    if kickoff.month in (4, 5, 6):
        return "LATE_SEASON"
    return "MID_SEASON"


def archive_anchor(history, team_aliases, code: str, kickoff: datetime, teams: Tuple[str, str], asof: datetime,
                   params=(-0.05, 0.0), metadata=None):
    """
    Strictly point-in-time Elo + Dixon-Coles score matrix and season matchday regime
    from `archive.matches_canonical` (match_date < min(asof, kickoff)).
    """
    cutoff = min(asof.date(), kickoff.date())
    rows = [r[:-1] for r in history if var_era_start(code) <= r[-1] < cutoff]
    if len(rows) < 60:
        return None, _calendar_regime_fallback(kickoff, code)

    aliases: Dict[str, set] = defaultdict(set)
    historical_ids = set()
    for h_id, a_id, _, __, hn, an, ___ in rows:
        historical_ids.update((h_id, a_id))
        aliases[_norm_team(hn)].add(h_id)
        aliases[_norm_team(an)].add(a_id)
    for alias_name, team_id in team_aliases:
        aliases[_norm_team(alias_name)].add(team_id)

    season_start = kickoff.year - (kickoff.month < 7)
    season = f"{season_start % 100:02d}{(season_start + 1) % 100:02d}"
    games = Counter(t for x, y, _, __, ___, ____, s in rows if s == season for t in (x, y))
    league_median_md = int(median(games.values())) + 1 if games else None
    fallback_regime = classify_regime(league_median_md, code) if league_median_md else _calendar_regime_fallback(kickoff, code)

    h = _resolve_team_id(teams[0], aliases)
    a = _resolve_team_id(teams[1], aliases)
    if h not in historical_ids or a not in historical_ids or h == a:
        logger.warning("Archive anchor cannot resolve both teams to history: %s %r (%s, %s)", code, teams, h, a)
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
    if metadata is not None:
        metadata.update(mu=mu, home_elo=elo[h], away_elo=elo[a], model_source="archive_elo")
    return dixon_coles_matrix(mu * share, mu * (1.0 - share), rho=params[0], lam_3=params[1]), regime


def _sharp_grid_fallback(boards: dict, params, metadata) -> Optional[Any]:
    """Derive zero-leakage prematch Dixon-Coles matrix from the fixture's own sharp ML + OU 2.5 odds."""
    ml_probs = None
    ou25_over = None
    ml_books = boards.get(("ML", None), {})
    for s in ("pinnacle", "pinnacle+30", "singbet", "sbobet"):
        if s in ml_books and None not in ml_books[s]:
            try:
                ml_probs = devig_market("ML", ml_books[s])
                break
            except ValueError:
                pass
    ou_books = boards.get(("OU", 2.5), {})
    for s in ("pinnacle", "pinnacle+30", "singbet", "sbobet"):
        if s in ou_books and None not in ou_books[s]:
            try:
                ou25_over = power(ou_books[s])[0]
                break
            except ValueError:
                pass
    if ml_probs is None and ou25_over is None:
        return None
    return score_matrix_from_sharp_odds(ml_probs=ml_probs, ou25_over_prob=ou25_over,
                                       rho=params[0], lam_3=params[1], metadata=metadata)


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


def prices_for_fixture(boards, grid, code: str, regime: str, pockets, weights, metrics,
                       params=(-0.05, 0.0), metadata=None, quote_times=None, scan_mode: str = "full"):
    """
    Evaluate ALL available markets (ML, AH quarter/half/integer, Asian Totals 0.75..4.25, BTTS)
    against Sharp Anchor (Pinnacle primary, Singbet/SBOBET fallback) or >=4-book consensus,
    selecting at most one highest-+EV pick per (fixture, market) and per (fixture, correlated_side_group).
    In `ml-booster` mode, strictly evaluates ML against Pinnacle (`M4_TOPDOWN_SHARP`) with odds in [1.50, 4.50].
    """
    is_ml_booster = scan_mode == "ml-booster"
    min_odds_band = 1.50 if is_ml_booster else 1.45
    statuses = {market: pocket_status(pockets, code, market) for market, _ in boards}
    if all(status == "DISABLED" for status in statuses.values()):
        metrics["disabled_pocket_skips"] += len(boards)
        return []
    effective_grid = grid if grid is not None else _sharp_grid_fallback(boards, params, metadata)
    is_popular = ALL_SCAN_LEAGUES[code].group == POPULAR
    hc_floor = 3.5 if is_popular else 3.0
    std_floor = 2.0 if is_popular else 2.5

    best_by_market: Dict[str, dict] = {}
    tier_priority = {"HIGH_CONFIDENCE": 2, "STANDARD_VALUE": 1, "SHADOW": 0}
    for (market, line), books in boards.items():
        if is_ml_booster and market != "ML":
            continue
        status = statuses[market]
        if status == "DISABLED":
            metrics["disabled_pocket_skips"] += 1
            continue
        # Priority 1: Direct Sharp Book (pinnacle / pinnacle+30 -> singbet -> sbobet)
        if is_ml_booster:
            sharp = "pinnacle" if ("pinnacle" in books and None not in books["pinnacle"]) else None
            if not sharp:
                metrics["ml_booster_no_pinnacle"] += 1
                continue
            candidates = []
        else:
            sharp = next((b for b in SHARP_BOOKS if b in books and None not in books[b]), None)
            candidates = [b for b in SOFT_SLUGS if b in books and None not in books[b]]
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

            for book in ([sharp] if sharp else sorted(books)):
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
                    w = weights.get(f"tier{LEAGUE_REGISTRY[code].tier if code in LEAGUE_REGISTRY else 2}_{policy_market}_{regime}", 0.0)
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

                if not (0.01 < fair < 0.99 and risk > 1e-9):
                    continue
                floor = max(std_floor, float(pockets.get((code, policy_market), {}).get("minEvPct", 0)))
                if market == "OU" and line == 2.5:
                    floor = max(floor, 4.0)
                if market == "BTTS":
                    floor = max(floor, 3.0)
                times = (quote_times or {}).get((market, line), {})
                best, shopping = rank_offers(
                    books,
                    i,
                    fair,
                    floor,
                    lambda key: times[key][i].isoformat() if key in times else None,
                    min_odds=min_odds_band,
                )
                if sharp:
                    metrics["outlier_rejections"] += sum(o["execution_band"] == "OUTLIER_REJECTED" for o in shopping["offers"])
                    if market == "OU" and line == 2.5:
                        metrics["ou25_strict_filtered"] += sum(0 < o["ev_pct"] < 4 for o in shopping["offers"])
                # In consensus mode, the winning quote must be excluded from its own benchmark.
                if best is None or (not sharp and best["bookmaker_key"] != book):
                    continue
                ev = best["ev_pct"]

                # Tier classification respecting hard invariants & DB CHECK constraints
                if market == "BTTS":
                    # BTTS strictly RESEARCH_ONLY / SHADOW
                    if ev < 3.0:
                        continue
                    tier = "SHADOW"
                    is_published = False
                elif status in ("ACTIVE", "PILOT") and sharp is not None and regime != "LATE_SEASON":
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
                sealed_odds = best["net_odds"]
                row = dict(
                    market=market,
                    line=signed,
                    side=side,
                    odds=sealed_odds,
                    book=best["bookmaker_key"],
                    ev=ev,
                    prob=round(fair, 10),
                    model=round(model_prob, 10) if model_prob is not None else None,
                    tier=tier,
                    published=is_published,
                    status="ACTIVE" if is_published else "SHADOW",
                    risk_tier="HIGH_VARIANCE" if sealed_odds >= 2.80 else "CORE",
                    ref_stake_u=0.50 if sealed_odds >= 2.80 else 1.00,
                    sharp=sharp_source,
                    strategy=strategy_tag,
                    **shopping,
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


def _resolve_git_sha() -> str:
    """Resolve current 40/64-char git revision, falling back to CI commit env vars if .git is absent."""
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
        if re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", sha):
            return sha
    except Exception:
        pass
    for env_var in ("GITHUB_SHA", "VERCEL_GIT_COMMIT_SHA"):
        sha = os.getenv(env_var, "").strip().lower()
        if re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", sha):
            return sha
    raise RuntimeError("Unable to resolve valid 40/64-char git revision for ledger seal")


def evaluate(
    conn,
    boards: List[Any],
    leagues: List[str],
    start: datetime,
    end: datetime,
    publish: bool,
    data_provider: str = "oddspapi",
    scan_mode: str = "full",
) -> dict:
    now = datetime.now(timezone.utc)
    desks = {ALL_SCAN_LEAGUES[c].tournament: c for c in leagues}
    fixtures: Dict[str, Tuple[tuple, dict]] = {}
    book_counts: Dict[str, set] = defaultdict(set)
    timestamps = defaultdict(lambda: defaultdict(dict))
    counts: Counter = Counter()
    policy_source = POLICY_PATH.read_text(encoding="utf-8")
    pockets, weights = read_policy(policy_source)
    versions = {}
    if publish:
        version = re.search(r'^export const POLICY_VERSION = "([a-zA-Z0-9._-]+)";', policy_source, re.MULTILINE)
        if version is None:
            raise ValueError("Missing policy version in edgePolicyConfig.ts")
        versions = {
            "model_version": MODEL_VERSION,
            "policy_version": version[1],
            "git_sha": _resolve_git_sha(),
            "snapshot_hash": digest(json.dumps(boards, sort_keys=True, separators=(",", ":"), allow_nan=False)),
        }

    for page in boards:
        if not isinstance(page, list):
            raise RuntimeError(f"Unexpected {data_provider} batch schema (expected list of fixtures)")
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
            for key, book, prices, times in parse_boards(item, now, kickoff, with_timestamps=True):
                stored = quotes[key].setdefault(book, [None] * len(prices))
                seen = timestamps[fid][key].setdefault(book, [None] * len(times))
                for i, ts in enumerate(times):
                    if ts is not None and (seen[i] is None or (ts, prices[i]) > (seen[i], stored[i])):
                        stored[i], seen[i] = prices[i], ts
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
        if r[2] is not None and r[3] is not None and var_era_start(code) <= r[-1]:
            histories[code].append(r)

    for code, name, team in conn.execute(
        "SELECT league_code, source_team_name, canonical_team_id FROM archive.team_aliases WHERE league_code = ANY(%s)",
        (leagues,),
    ):
        aliases[code].append((name, team))

    # Preload already-sealed markets and correlated side groups from public.salmo_picks_ledger so repeat
    # 7-day scans cannot duplicate (fixture_key, market) or stack correlated 1U exposure on the same fixture.
    sealed_groups_by_fixture: Dict[str, set[str]] = defaultdict(set)
    sealed_markets_by_fixture: Dict[str, set[str]] = defaultdict(set)
    other_provider_picks = defaultdict(list)
    if fixtures:
        fkeys = [f"{data_provider}:{fid}" for fid in fixtures]
        for fkey, ex_mkt, ex_sel in conn.execute(
            """
            SELECT fixture_key, market, selection
            FROM public.salmo_picks_ledger
            WHERE fixture_key = ANY(%s)
            """,
            (fkeys,),
        ):
            sealed_markets_by_fixture[str(fkey)].add(str(ex_mkt))
            sealed_groups_by_fixture[str(fkey)].add(correlated_side_group(str(ex_mkt), str(ex_sel)))
        other_prefix = "oddspapi:%" if data_provider == "the_odds_api" else "the\\_odds\\_api:%"
        for code, ko, home, away, market, side in conn.execute(
            """SELECT league_code, kickoff_utc, home_team, away_team, market, selection
               FROM public.salmo_picks_ledger
               WHERE league_code = ANY(%s) AND fixture_key LIKE %s
                 AND kickoff_utc BETWEEN %s - interval '4 hours' AND %s + interval '4 hours'""",
            (leagues, other_prefix, start, end),
        ):
            other_provider_picks[code].append((ko, home, away, market, side))

    alias_lookups = {code: build_alias_lookup(aliases[code]) for code in aliases}

    inserted: List[dict] = []
    preview_picks: List[dict] = []
    phase11k_matrix_signals: List[dict] = []
    phase11k_eligible = publish and data_provider == "oddspapi" and scan_mode == "full"
    phase11k_collection_errors = 0
    league_counts: Counter = Counter()
    league_params = {}

    for fid, ((code, kickoff, home, away), quotes) in sorted(fixtures.items(), key=lambda kv: kv[1][0][1]):
        league_counts[code] += 1
        if not quotes:
            continue
        fkey = f"{data_provider}:{fid}"
        other_markets = set()
        for ko, h, a, market, side in other_provider_picks[code]:
            if fixtures_match_for_dedupe(
                code, ko, h, a,
                code, kickoff, home, away,
                alias_map=alias_lookups.get(code),
                max_kickoff_delta_seconds=14_400.0,
            ):
                other_markets.add(market)
                sealed_groups_by_fixture[fkey].add(correlated_side_group(market, side))
        cutoff = min(now.date(), kickoff.date())
        param_key = (code, cutoff)
        if param_key not in league_params:
            league_params[param_key] = fit_live_league_params(
                code, [r for r in histories[code] if r[-1] < cutoff]
            )
        params = league_params[param_key]
        metadata = dict(mu=None, home_elo=None, away_elo=None, model_source="unavailable",
                        rho=params[0], lam_3=params[1], data_provider=data_provider, scan_mode=scan_mode)
        grid, regime = archive_anchor(histories[code], aliases[code], code, kickoff, (home, away), now, params, metadata)
        # Capture every side before production PLAYABLE/EV selection. This data
        # never joins preview_picks, inserted, seal payloads, or notifications.
        telemetry = ([], [])
        if publish:
            telemetry_grid = grid
            telemetry_metadata = dict(metadata)
            try:
                if telemetry_grid is None:
                    telemetry_grid = _sharp_grid_fallback(quotes, params, telemetry_metadata)
                telemetry = build_observations(
                    quotes, telemetry_grid, telemetry_metadata, fixture_key=fkey, code=code,
                    home=home, away=away, kickoff=kickoff, observed_at=now, provider=data_provider,
                )
            except Exception as exc:
                logger.warning('Phase11 collection skipped (%s)', type(exc).__name__)
            if data_provider == "oddspapi" and scan_mode == "full":
                try:
                    phase11k_matrix_signals.extend(
                        build_matrix_signals(
                            quotes, telemetry_grid, telemetry_metadata, fixture_key=fkey, code=code,
                            home=home, away=away, kickoff=kickoff, observed_at=now,
                            provider=data_provider, quote_times=timestamps[fid],
                        )
                    )
                except Exception as exc:
                    phase11k_collection_errors += 1
                    _phase11k_error('collection', exc)
        for row in prices_for_fixture(
            quotes, grid, code, regime, pockets, weights, counts, params, metadata, timestamps[fid], scan_mode
        ):
            policy_status = pocket_status(pockets, code, row["market"])
            if policy_status == "DISABLED":
                continue
            if policy_status == "SHADOW" or regime == "LATE_SEASON" or row["sharp"] == "sharp_consensus_devig":
                row = dict(row, status="SHADOW", tier="SHADOW", published=False)
            pick_metadata = dict(metadata)
            pick_metadata["policy_tier"] = (
                "PILOT_WATCHLIST" if policy_status == "PILOT" else ("GO" if policy_status == "ACTIVE" else "SHADOW")
            )
            if code in SHADOW_EXPANSION_CODES:
                pick_metadata["expansion_cohort"] = "FORWARD_SHADOW_9H"
            side_grp = correlated_side_group(row["market"], row["side"])
            if (
                row["market"] in sealed_markets_by_fixture[fkey]
                or row["market"] in other_markets
                or side_grp in sealed_groups_by_fixture[fkey]
            ):
                counts["correlated_side_db_skipped"] += 1
                continue
            counts["selected_" + row["tier"]] += 1
            lg = ALL_SCAN_LEAGUES[code]
            enriched = {
                **row,
                **versions,
                "model_metadata": pick_metadata,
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
                    "status": row["status"],
                    "risk_tier": row["risk_tier"],
                    "model_metadata": pick_metadata,
                }
            )
            if publish:
                saved = insert_pick(conn, enriched)
                if saved:
                    sealed_markets_by_fixture[fkey].add(row["market"])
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

        if publish:
            write_observations(conn, *telemetry)

    if publish and phase11k_matrix_signals:
        try:
            write_matrix_signals(conn, phase11k_matrix_signals)
        except Exception as exc:
            _phase11k_error('write', exc)

    if phase11k_eligible:
        _phase11k_log('PHASE11K_MATRIX_SUMMARY', signals=len(phase11k_matrix_signals),
                      collection_errors=phase11k_collection_errors)
    else:
        _phase11k_log('PHASE11K_MATRIX_SKIP', reason='guard_not_eligible')

    return {
        "fixtures_scanned": len(fixtures),
        "versions": versions,
        "fixtures_by_league": {c: league_counts[c] for c in leagues},
        "active_quotes_by_book": {b: len(f) for b, f in sorted(book_counts.items())},
        "counts": dict(counts),
        "inserted_count": len(inserted),
        "inserted": inserted,
        "preview_count": len(preview_picks),
        "preview_high_confidence": [p for p in preview_picks if p["tier"] == "HIGH_CONFIDENCE"],
    }


def _all_events_already_sealed(
    conn,
    code: str,
    events: List[dict],
    *,
    start: Optional[datetime],
    end: Optional[datetime],
) -> bool:
    """Return True if every upcoming in-window event for `code` already has a sealed PENDING ML pick."""
    if not events:
        return False
    event_keys = [
        f"the_odds_api:{e['id']}"
        for e in events
        if isinstance(e, dict) and isinstance(e.get("id"), str) and e["id"].strip()
    ]
    if not event_keys:
        return False

    with conn.transaction():
        same_rows = conn.execute(
            """SELECT fixture_key, market, selection FROM public.salmo_picks_ledger
               WHERE fixture_key = ANY(%s) AND settlement_status = 'PENDING'""",
            (event_keys,),
        ).fetchall()
        same_sealed = {fk for fk, mkt, _ in same_rows if mkt == "ML"}

        if len(same_sealed) >= len(set(event_keys)):
            return True

        window_lo = (start or datetime.now(timezone.utc)) - timedelta(hours=12)
        window_hi = (end or (datetime.now(timezone.utc) + timedelta(days=7))) + timedelta(hours=12)
        cross_rows = conn.execute(
            """SELECT league_code, kickoff_utc, home_team, away_team, market, selection
               FROM public.salmo_picks_ledger
               WHERE league_code = %s AND settlement_status = 'PENDING'
                 AND kickoff_utc >= %s AND kickoff_utc <= %s""",
            (code, window_lo, window_hi),
        ).fetchall()

    cross_ml: List[Tuple[datetime, str, str]] = []
    for _, ko_db, h_db, a_db, mkt, _ in cross_rows:
        if mkt != "ML" or ko_db is None:
            continue
        ko_utc = ko_db.replace(tzinfo=timezone.utc) if ko_db.tzinfo is None else ko_db.astimezone(timezone.utc)
        cross_ml.append((ko_utc, str(h_db or ""), str(a_db or "")))

    for ev in events:
        eid = ev.get("id")
        if not isinstance(eid, str) or not eid.strip():
            return False
        fk = f"the_odds_api:{eid}"
        if fk in same_sealed:
            continue
        raw_ko = ev.get("commence_time")
        ev_h_raw = str(ev.get("home_team") or "")
        ev_a_raw = str(ev.get("away_team") or "")
        if not isinstance(raw_ko, str) or not ev_h_raw.strip() or not ev_a_raw.strip():
            return False
        try:
            ko_ev = timestamp(raw_ko)
        except ValueError:
            return False
        matched_cross = any(
            fixtures_match_for_dedupe(
                code, ko_db, h_db, a_db,
                code, ko_ev, ev_h_raw, ev_a_raw,
                max_kickoff_delta_seconds=43_200.0,
            )
            for ko_db, h_db, a_db in cross_ml
        )
        if not matched_cross:
            return False
    return True


def _preflight_fixture_radar(
    conn,
    target_leagues: List[str],
    *,
    run,
    cap: int,
    start: Optional[datetime],
    end: Optional[datetime],
    asof_date: date,
    toa_key: Optional[str],
) -> Dict[str, Any]:
    """
    Zero-credit Pre-Flight Fixture Radar shared by BOTH OddsPapi and The Odds API:
      1. Static calendar guard (`is_league_in_season`, 0 API calls).
      2. Free `GET /v4/sports` (0 credits) to skip inactive/off-season leagues.
      3. Free `GET /v4/sports/{sport_key}/events` (0 credits) + ledger check (`_all_events_already_sealed`)
         to skip empty-schedule weeks (international breaks / no midweek matches) and leagues whose
         upcoming fixtures in [window_start, end) are already freshly sealed PENDING.
    Fails open gracefully on transient network errors or if THE_ODDS_API_KEY is absent.
    """
    skipped_off_season: List[str] = []
    skipped_empty: List[str] = []
    skipped_dedup: List[str] = []
    in_season: List[str] = []
    for code in target_leagues:
        if is_league_in_season(code, asof_date):
            in_season.append(code)
        else:
            skipped_off_season.append(code)

    if not in_season or not toa_key:
        return {
            "needed_leagues": in_season,
            "skipped_off_season_leagues": skipped_off_season,
            "skipped_empty_schedule_leagues": skipped_empty,
            "skipped_deduplicated_leagues": skipped_dedup,
            "quota_stopped_reason": None,
            "radar_used": False,
        }

    source = TheOddsApiProvider(toa_key)
    active_keys = None
    try:
        active_keys = source.active_sport_keys(conn, run, cap)
    except TheOddsApiQuotaStop as exc:
        return {
            "needed_leagues": [],
            "skipped_off_season_leagues": skipped_off_season,
            "skipped_empty_schedule_leagues": skipped_empty,
            "skipped_deduplicated_leagues": skipped_dedup,
            "quota_stopped_reason": str(exc),
            "radar_used": True,
        }
    except RuntimeError as exc:
        logger.warning("Pre-flight /sports check failed; falling back to static season filter: %s", exc)

    candidate_leagues: List[str] = []
    for code in in_season:
        lg = ALL_SCAN_LEAGUES[code]
        if lg.sport_key and lg.toa_sport_key_verified and active_keys is not None and lg.sport_key not in active_keys:
            skipped_off_season.append(code)
            continue
        candidate_leagues.append(code)

    now_utc = datetime.now(timezone.utc)
    window_start = max(now_utc + timedelta(minutes=15), start) if start is not None else None
    needed: List[str] = []
    for code in candidate_leagues:
        lg = ALL_SCAN_LEAGUES[code]
        if not lg.sport_key or not lg.toa_sport_key_verified:
            needed.append(code)
            continue
        events: Optional[List[dict]] = None
        try:
            events = source.upcoming_events(conn, code, run, cap, start=window_start, end=end)
        except TheOddsApiQuotaStop as exc:
            return {
                "needed_leagues": needed,
                "skipped_off_season_leagues": skipped_off_season,
                "skipped_empty_schedule_leagues": skipped_empty,
                "skipped_deduplicated_leagues": skipped_dedup,
                "quota_stopped_reason": str(exc),
                "radar_used": True,
            }
        except RuntimeError as exc:
            logger.warning("Pre-flight /events check failed for %s; keeping league in scan: %s", code, exc)
            events = None
        if events is not None and not events:
            skipped_empty.append(code)
            continue
        if events and _all_events_already_sealed(conn, code, events, start=window_start, end=end):
            skipped_dedup.append(code)
            continue
        needed.append(code)

    return {
        "needed_leagues": needed,
        "skipped_off_season_leagues": skipped_off_season,
        "skipped_empty_schedule_leagues": skipped_empty,
        "skipped_deduplicated_leagues": skipped_dedup,
        "quota_stopped_reason": None,
        "radar_used": True,
    }


def fetch_scan_boards(
    conn,
    run,
    leagues,
    cap,
    provider,
    *,
    mode: str = "full",
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
):
    policy = resolve_quota_policy()
    exp_policy = resolve_expansion_shadow_policy()
    asof_date = (start or datetime.now(timezone.utc)).date()
    effective_provider = "the_odds_api" if mode == "ml-booster" else provider
    requested_leagues = list(dict.fromkeys(leagues))
    if not exp_policy.active:
        requested_leagues = [c for c in requested_leagues if c not in PAID_STAGE1_EXTRA_LEAGUES]
        if exp_policy.enabled_flag:
            # Interlock tripped (budget < 10000): fall back strictly to 10-league Free Tier baseline.
            requested_leagues = [c for c in requested_leagues if c in BASELINE_10_LEAGUES]
    if effective_provider == "the_odds_api":
        # Keep TOA Free strictly on verified leagues + Radar + Tennis Beta.
        requested_leagues = [c for c in requested_leagues if c not in PAID_STAGE1_EXTRA_LEAGUES]
    leagues = requested_leagues
    report: Dict[str, Any] = {
        "scan_id": str(run),
        "scan_mode": mode,
        "effective_mode": "ml-booster" if effective_provider == "the_odds_api" else "full",
        "billable_calls_used": 0,
        "quota_stopped": False,
        "failed_calls": [],
        "expansion_shadow": {
            "enabled_flag": exp_policy.enabled_flag,
            "wave": exp_policy.wave,
            "active": exp_policy.active,
            "reason": exp_policy.reason,
            "oddspapi_batches": exp_policy.oddspapi_batches,
            "oddspapi_runs_per_week": exp_policy.oddspapi_runs_per_week,
        },
        "quota_policy": {
            "oddspapi_budget": policy.oddspapi_budget,
            "oddspapi_scanner_cap": policy.oddspapi_scanner_cap,
            "oddspapi_settlement_cap": policy.oddspapi_settlement_cap,
            "the_odds_api_budget": policy.the_odds_api_budget,
            "the_odds_api_scanner_cap": policy.the_odds_api_scanner_cap,
            "the_odds_api_settlement_cap": policy.the_odds_api_settlement_cap,
            "scanner_hard_stop_pct": policy.scanner_hard_stop_pct,
            "hard_stop_pct": policy.hard_stop_pct,
        },
    }
    if effective_provider != "the_odds_api":
        report["data_provider"] = "oddspapi"
        try:
            try:
                key = odds_key()
            except RuntimeError as exc:
                raise OddsPapiUnavailable(str(exc)) from None
            op_used, op_budget = check_local_oddspapi_quota(conn)
            op_throttle = compute_throttle_plan(
                op_used,
                op_budget,
                policy.scanner_hard_stop_pct,
                provider="oddspapi",
                scanner_cap=policy.oddspapi_scanner_cap,
                scanner_hard_stop_pct=policy.scanner_hard_stop_pct,
                today_utc=asof_date,
                base_max_calls=cap,
                leagues=list(leagues),
            )
            report["throttle"] = {
                "mode": op_throttle.mode,
                "used": op_throttle.used,
                "budget": op_throttle.budget,
                "used_pct": op_throttle.used_pct,
                "days_remaining": op_throttle.days_remaining,
                "remaining_runs_this_month": op_throttle.remaining_runs_this_month,
                "safe_budget_per_run": op_throttle.safe_budget_per_run,
                "burn_ratio": op_throttle.burn_ratio,
                "effective_max_calls": op_throttle.effective_max_calls,
                "reason": op_throttle.reason,
            }
            if op_throttle.skip_scan:
                raise OddsPapiQuotaStop(op_throttle.reason, op_used, op_budget)

            scan_leagues = list(op_throttle.selected_leagues) or list(leagues)
            op_effective_cap = max(1, min(cap, op_throttle.effective_max_calls))

            # Free 0-credit Pre-Flight Fixture Radar: skip empty weeks / already-sealed batches BEFORE spending OddsPapi quota!
            preflight = _preflight_fixture_radar(
                conn,
                scan_leagues,
                run=run,
                cap=len(ALL_SCAN_LEAGUES),
                start=start,
                end=end,
                asof_date=asof_date,
                toa_key=the_odds_api_key(),
            )
            report["skipped_off_season_leagues"] = preflight["skipped_off_season_leagues"]
            report["skipped_empty_schedule_leagues"] = preflight["skipped_empty_schedule_leagues"]
            report["skipped_deduplicated_leagues"] = preflight["skipped_deduplicated_leagues"]
            needed_leagues = preflight["needed_leagues"]
            full_batch_count = len(build_batches(scan_leagues, batch_size=5))
            if not needed_leagues:
                report["preflight_skipped"] = True
                report["batches"] = []
                report["skipped_batches_count"] = full_batch_count
                report["reason"] = "Zero unsealed upcoming fixtures in scan window (0-credit pre-flight skip)"
                logger.info(
                    "OddsPapi scan skipped cleanly (0 requests used): %d empty, %d deduplicated, %d off-season",
                    len(preflight["skipped_empty_schedule_leagues"]),
                    len(preflight["skipped_deduplicated_leagues"]),
                    len(preflight["skipped_off_season_leagues"]),
                )
                return [], report

            # The canonical tournament IDs are already in ALL_SCAN_LEAGUES; no paid metadata call on a cold runner.
            info = probe(conn, run, cap=op_effective_cap, ensure_tournament_cache=False)
            live_exp_policy = resolve_expansion_shadow_policy(account_limit=info["limit"])
            report["expansion_shadow"]["account_limit"] = info["limit"]
            report["expansion_shadow"]["live_active"] = live_exp_policy.active
            if not live_exp_policy.active:
                needed_leagues = [c for c in needed_leagues if c not in PAID_STAGE1_EXTRA_LEAGUES]
                if live_exp_policy.enabled_flag:
                    needed_leagues = [c for c in needed_leagues if c in BASELINE_10_LEAGUES]
                    report["expansion_shadow"]["reason"] = live_exp_policy.reason
                op_effective_cap = min(op_effective_cap, 18)
                if not needed_leagues:
                    report["preflight_skipped"] = True
                    report["batches"] = []
                    report["reason"] = f"Expansion interlock blocked ({live_exp_policy.reason})"
                    return [], report
            roster = info["roster"]
            # Pack only active leagues with unsealed upcoming fixtures into 5-tournament batches (saves 6 req per empty batch).
            batches = build_batches(needed_leagues, batch_size=5)
            report["skipped_batches_count"] = max(0, full_batch_count - len(batches))
            scan_books = roster["all_scan_slugs"][: op_effective_cap // len(batches)]
            if not scan_books or (not roster["sharp_slug"] and len(scan_books) < 4):
                raise OddsPapiUnavailable("No sharp bookmaker or >=4 soft bookmakers within budget")
            planned_calls = len(scan_books) * len(batches)
            # Avoid paying for partial boards when the fresh account snapshot cannot cover the batch.
            if not quota_available(
                info["used"], 0, 0, 0, op_used, info["limit"], policy.oddspapi_scanner_cap, planned_calls
            ):
                raise OddsPapiQuotaStop("OddsPapi monthly quota cannot cover the planned scan")

            snap_dir = DEFAULT_CACHE_DIR / "oddspapi_scans" / str(run)
            snap_dir.mkdir(parents=True, exist_ok=True)
            report.update(plan=info["plan"], account_used_before=info["used"], account_limit=info["limit"],
                          roster=roster, batches=batches, snapshot_dir=str(snap_dir))
            boards = []
            for b_idx, batch_codes in enumerate(batches, start=1):
                t_ids = ",".join(str(ALL_SCAN_LEAGUES[c].tournament) for c in batch_codes)
                for book in scan_books:
                    try:
                        data, _ = request(
                            conn, "oddspapi", "/odds-by-tournaments", run, op_effective_cap,
                            {"tournamentIds": t_ids, "bookmaker": book, "language": "en", "verbosity": 3}, key,
                        )
                    except OddsPapiQuotaStop:
                        raise
                    except OddsPapiUnavailable:
                        report["billable_calls_used"] += 1
                        raise
                    except RuntimeError as exc:
                        report["failed_calls"].append({"batch": batch_codes, "bookmaker": book, "error": str(exc)})
                    else:
                        boards.append(data)
                        safe_book = book.replace("+", "_plus_")
                        (snap_dir / f"batch{b_idx}_{safe_book}.json").write_text(json.dumps(data), encoding="utf-8")
                    report["billable_calls_used"] += 1
                    time.sleep(1.15)
            report["estimated_used_after"] = info["used"] + report["billable_calls_used"]
            return boards, report
        except (OddsPapiUnavailable, OddsPapiQuotaStop) as exc:
            reason = str(exc.args[0])
            if effective_provider == "oddspapi":
                logger.warning("OddsPapi scan stopped: %s", reason)
                return [], dict(report, quota_stopped=True, reason=reason)
            # Failover shares the original per-run budget; charge attempted paid calls too.
            cap -= report["billable_calls_used"]
            if cap <= 0:
                return [], dict(report, quota_stopped=True, reason="Per-run budget exhausted before failover")
            logger.warning("Switching scan from OddsPapi to The Odds API (ml-booster): %s", reason)
            send_admin_alert("Scanner provider fallback", f"Switching from OddsPapi to The Odds API. {reason}")
            report = {
                "scan_id": str(run),
                "scan_mode": mode,
                "effective_mode": "ml-booster",
                "billable_calls_used": 0,
                "quota_stopped": False,
                "fallback_reason": reason,
                "oddspapi_attempt": report,
                "failed_calls": [],
                "quota_policy": report["quota_policy"],
            }

    # Never merge odds from different providers; that would mix event identities and provenance.
    report["data_provider"] = "the_odds_api"
    report["effective_mode"] = "ml-booster"
    report["skipped_off_season_leagues"] = []
    report["skipped_empty_schedule_leagues"] = []
    report["skipped_deduplicated_leagues"] = []
    key = the_odds_api_key()
    if not key:
        if effective_provider == "the_odds_api":
            raise RuntimeError("The Odds API key not configured")
        logger.warning("Provider fallback unavailable: THE_ODDS_API_KEY is not configured")
        return [], dict(report, quota_stopped=True, reason="The Odds API key not configured")

    # Enforce scanner monthly cap BEFORE any external network calls (reserves >= 10% for daily settlement).
    try:
        toa_monthly_used, toa_reported_used = check_local_the_odds_api_quota(
            conn, monthly_cap=policy.the_odds_api_scanner_cap, cost=1
        )
    except TheOddsApiQuotaStop as exc:
        report.update(quota_stopped=True, reason=str(exc))
        logger.warning("The Odds API scan stopped: %s", report["reason"])
        return [], report

    toa_used = max(toa_monthly_used, toa_reported_used)
    toa_throttle = compute_throttle_plan(
        toa_used,
        policy.the_odds_api_budget,
        policy.scanner_hard_stop_pct,
        provider="the_odds_api",
        scanner_cap=policy.the_odds_api_scanner_cap,
        scanner_hard_stop_pct=policy.scanner_hard_stop_pct,
        today_utc=asof_date,
        base_max_calls=min(cap, len(LEAGUES)),
        leagues=list(leagues),
    )
    report["throttle"] = {
        "mode": toa_throttle.mode,
        "used": toa_throttle.used,
        "budget": toa_throttle.budget,
        "used_pct": toa_throttle.used_pct,
        "days_remaining": toa_throttle.days_remaining,
        "remaining_runs_this_month": toa_throttle.remaining_runs_this_month,
        "safe_budget_per_run": toa_throttle.safe_budget_per_run,
        "burn_ratio": toa_throttle.burn_ratio,
        "effective_max_calls": toa_throttle.effective_max_calls,
        "reason": toa_throttle.reason,
    }
    if toa_throttle.skip_scan:
        report.update(quota_stopped=True, reason=toa_throttle.reason)
        logger.warning("The Odds API scan stopped: %s", report["reason"])
        return [], report

    effective_cap = max(1, min(cap, len(LEAGUES), toa_throttle.effective_max_calls))
    base_targets = list(toa_throttle.selected_leagues) or list(leagues)
    # Always prioritize the 8 published leagues strictly ahead of all SHADOW leagues in ml-booster.
    target_leagues = list(prioritize_leagues_for_throttle(base_targets, len(base_targets)))

    preflight = _preflight_fixture_radar(
        conn,
        target_leagues,
        run=run,
        cap=effective_cap,
        start=start,
        end=end,
        asof_date=asof_date,
        toa_key=key,
    )
    report["skipped_off_season_leagues"] = preflight["skipped_off_season_leagues"]
    report["skipped_empty_schedule_leagues"] = preflight["skipped_empty_schedule_leagues"]
    report["skipped_deduplicated_leagues"] = preflight["skipped_deduplicated_leagues"]
    if preflight["quota_stopped_reason"]:
        report.update(quota_stopped=True, reason=preflight["quota_stopped_reason"])
        logger.warning("The Odds API scan stopped: %s", report["reason"])
        return [], report

    needed_leagues = preflight["needed_leagues"]
    if not needed_leagues:
        report["preflight_skipped"] = True
        report["reason"] = "Zero unsealed upcoming fixtures in scan window (0-credit pre-flight skip)"
        return [], report

    source = TheOddsApiProvider(key)
    boards = []
    for code in needed_leagues:
        if report["billable_calls_used"] >= effective_cap:
            break
        try:
            boards.append(source.fetch(conn, code, run, effective_cap))
        except TheOddsApiQuotaStop as exc:
            report.update(quota_stopped=True, reason=str(exc))
            break
        except RuntimeError as exc:
            report["failed_calls"].append({"league": code, "error": str(exc)})
        report["billable_calls_used"] += 1
        if source.buffer_reached:
            report.update(quota_stopped=True, reason="The Odds API remaining credits below 15")
            break
    report["requests_remaining"] = source.remaining
    if report["quota_stopped"]:
        logger.warning("The Odds API scan stopped: %s", report["reason"])
    return boards, report


def verify_batch3_readiness(*, http_get=None, db_conn=None, now_utc: Optional[datetime] = None) -> dict:
    """
    Zero-credit readiness probe for the 15-slot (3-batch) registry:
      1. Calls GET /v4/sports?all=true (0 credits; logs x-requests-last/used/remaining) to verify all 15 sport_keys.
      2. When a DB connection (or SUPABASE_DB_URL) is available, runs read-only independent calibration
         (`fit_live_league_params` + recent mean goals `mu`) for AUT, DNK, JPN, POL, SWZ alongside E0 reference.
    Never calls /odds or /scores and never writes to any table.
    """
    import httpx

    now = now_utc or datetime.now(timezone.utc)
    getter = http_get or httpx.get
    toa_key = the_odds_api_key()
    sport_status: Dict[str, Any] = {
        "checked": False,
        "x_requests_last": None,
        "x_requests_used": None,
        "x_requests_remaining": None,
        "leagues": {},
        "batch3_all_present": False,
        "all_15_present": False,
    }
    if toa_key:
        resp = getter(
            "https://api.the-odds-api.com/v4/sports",
            params={"all": "true", "apiKey": toa_key},
            headers={"Accept": "application/json"},
            timeout=httpx.Timeout(30, connect=8),
            follow_redirects=False,
        )
        sport_status["x_requests_last"] = resp.headers.get("x-requests-last")
        sport_status["x_requests_used"] = resp.headers.get("x-requests-used")
        sport_status["x_requests_remaining"] = resp.headers.get("x-requests-remaining")
        if resp.status_code != 200:
            raise RuntimeError(f"Zero-credit /v4/sports?all=true failed with HTTP {resp.status_code}")
        payload = resp.json()
        if not isinstance(payload, list):
            raise RuntimeError("Unexpected /v4/sports?all=true payload")
        by_key = {
            item["key"]: item
            for item in payload
            if isinstance(item, dict) and isinstance(item.get("key"), str)
        }
        sport_status["checked"] = True
        for code, lg in LEAGUES.items():
            entry = by_key.get(lg.sport_key)
            sport_status["leagues"][code] = {
                "sport_key": lg.sport_key,
                "found": entry is not None,
                "active": bool(entry.get("active")) if entry else False,
                "title": entry.get("title") if entry else None,
                "is_shadow_batch3": code in BATCH3_SHADOW_LEAGUES,
            }
        sport_status["batch3_all_present"] = all(
            sport_status["leagues"][c]["found"] for c in sorted(BATCH3_SHADOW_LEAGUES)
        )
        sport_status["all_15_present"] = all(v["found"] for v in sport_status["leagues"].values())

    calibration: Dict[str, Any] = {}
    check_codes = ["E0", "AUT", "DNK", "JPN", "POL", "SWZ"]

    def _run_calibration(conn: Any) -> None:
        with conn.transaction():
            conn.execute("SET TRANSACTION READ ONLY")
            for code in check_codes:
                rows = conn.execute(
                    """
                    SELECT home_team_id, away_team_id, home_goals, away_goals,
                           home_team_name, away_team_name, season_code, match_date
                    FROM archive.matches_canonical
                    WHERE league_code = %s AND match_date < %s
                    ORDER BY match_date, kickoff_utc, home_team_id, away_team_id
                    """,
                    (code, now.date()),
                ).fetchall()
                valid = [r for r in rows if r[2] is not None and r[3] is not None and var_era_start(code) <= r[-1]]
                if len(valid) >= 60:
                    rho, lam_3 = fit_live_league_params(code, valid)
                    recent = valid[-400:]
                    mu = sum(r[2] + r[3] for r in recent) / len(recent)
                    fallback_used = False
                else:
                    rho, lam_3, mu = -0.05, 0.0, None
                    fallback_used = True
                calibration[code] = {
                    "n_matches": len(valid),
                    "first_date": str(valid[0][-1]) if valid else None,
                    "last_date": str(valid[-1][-1]) if valid else None,
                    "rho": round(float(rho), 6),
                    "lambda_3": round(float(lam_3), 6),
                    "mu": round(float(mu), 6) if mu is not None else None,
                    "fallback_used": fallback_used,
                }

    if db_conn is not None:
        _run_calibration(db_conn)
    elif os.getenv("SUPABASE_DB_URL", "").strip():
        with connect() as conn:
            _run_calibration(conn)

    e0_sig = (
        (calibration["E0"]["rho"], calibration["E0"]["lambda_3"], calibration["E0"]["mu"])
        if "E0" in calibration
        else None
    )
    distinct_from_e0 = {}
    if e0_sig is not None:
        for code in ("AUT", "DNK", "JPN", "POL", "SWZ"):
            c = calibration[code]
            distinct_from_e0[code] = (not c["fallback_used"]) and ((c["rho"], c["lambda_3"], c["mu"]) != e0_sig)

    return {
        "mode": "verify_batch3_readiness",
        "paid_api_calls": 0,
        "oddspapi_requests": 0,
        "total_leagues": len(LEAGUES),
        "batches": [list(b) for b in build_batches(list(LEAGUES.keys()), batch_size=5)],
        "sports_api": sport_status,
        "calibration": calibration,
        "independent_from_e0": distinct_from_e0,
    }


@alert_on_failure("scanner")
def main() -> int:
    p = argparse.ArgumentParser(description="SALMO Quota-Guarded 7-Day Live Prematch +EV Scanner")
    p.add_argument("--days", type=int, default=7, choices=range(1, 8))
    p.add_argument("--leagues", default=None)
    p.add_argument("--core-only", action="store_true", help="Scan only leagues with a GO policy pocket")
    p.add_argument(
        "--mode",
        choices=("full", "ml-booster"),
        default="full",
        help="Scan mode: 'full' (OddsPapi multi-market with automatic ml-booster failover) or 'ml-booster' (The Odds API EU h2h)",
    )
    p.add_argument("--provider", choices=("auto", "oddspapi", "the_odds_api"), default="auto")
    p.add_argument("--max-calls", type=int, default=None, choices=range(1, 31))
    p.add_argument("--force-scan", action="store_true", help="Bypass the production cooldown, not locks or quota")
    p.add_argument("--start-date", type=date.fromisoformat, help="Window start date in WIB; end is +days")
    p.add_argument(
        "--verify-batch3-readiness",
        action="store_true",
        help="Zero-credit /v4/sports?all=true check + read-only independent calibration report for Batch-3 leagues",
    )
    preview = p.add_mutually_exclusive_group()
    preview.add_argument("--dry-run", action="store_true", help="Zero provider calls and zero DB writes")
    preview.add_argument("--live-preview", action="store_true", help="Fetch live odds and meter quota without sealing picks")
    p.add_argument("--store-shadow", action="store_true", help="Retained for compatibility; SHADOW picks are always private")
    p.add_argument("--snapshot-dir", type=Path, help="Replay local snapshot JSONs (dry-run only)")
    a = p.parse_args()

    if a.verify_batch3_readiness:
        configure()
        print(json.dumps(verify_batch3_readiness(), indent=2, ensure_ascii=True))
        return 0

    if a.snapshot_dir and not a.dry_run:
        p.error("Local snapshot replay is dry-run only")
    if a.mode == "ml-booster" and a.provider == "oddspapi":
        p.error("--mode ml-booster requires The Odds API provider")

    configure()
    exp_policy = resolve_expansion_shadow_policy()
    if a.leagues is not None:
        leagues = list(dict.fromkeys(a.leagues.upper().split(",")))
    elif exp_policy.active:
        leagues = list(exp_policy.target_leagues)
    elif exp_policy.enabled_flag:
        # Interlock tripped (EXPANSION_SHADOW_ENABLED=true but ODDSPAPI_MONTHLY_BUDGET < 10000): stay on 10L Free Tier.
        leagues = list(BASELINE_10_LEAGUES)
    else:
        leagues = list(LEAGUES.keys())
    unknown = set(leagues) - set(ALL_SCAN_LEAGUES.keys())
    if unknown:
        p.error(f"Unknown league code(s): {sorted(unknown)}")
    leagues = select_leagues(leagues, a.core_only)
    if not leagues:
        p.error("No requested leagues have a GO policy pocket")

    resolved_max_calls = (
        a.max_calls
        if a.max_calls is not None
        else (exp_policy.recommended_max_calls if exp_policy.active else (12 if exp_policy.enabled_flag else 18))
    )

    now = datetime.now(timezone.utc)
    start = datetime.combine(a.start_date, datetime.min.time(), ZoneInfo("Asia/Jakarta")) if a.start_date else now
    end = start + timedelta(days=a.days)
    if end <= now:
        p.error("Scan horizon has expired")

    effective_provider = "the_odds_api" if a.mode == "ml-booster" else a.provider
    effective_cap = min(resolved_max_calls, len(LEAGUES)) if a.mode == "ml-booster" else resolved_max_calls

    run = uuid4()
    boards: List[Any] = []
    quota_report: Dict[str, Any] = {
        "billable_calls_used": 0,
        "scan_mode": a.mode,
        "effective_mode": "ml-booster" if effective_provider == "the_odds_api" else a.mode,
        "data_provider": "the_odds_api" if effective_provider == "the_odds_api" else "oddspapi",
    }
    publish = not (a.dry_run or a.live_preview)

    with ExitStack() as stack:
        if publish:
            # Use a separate xact-scoped lock connection so scanner commits cannot
            # release the lock early, and poolers cannot retain a session lock.
            lock_conn = stack.enter_context(connect())
            stack.enter_context(lock_conn.transaction())
            acquired = lock_conn.execute(
                "SELECT pg_try_advisory_xact_lock(hashtext(%s))", ("salmo-prematch-scan",)
            ).fetchone()[0]
            status = None
            if not acquired:
                status = "SKIPPED_SCAN_ALREADY_RUNNING"
            elif not a.force_scan and recent_scan_success(lock_conn, a.mode):
                status = "SKIPPED_RECENT_SLOT_COOLDOWN"
            if status:
                print(json.dumps({"status": status, "quota": quota_report, "scan": {"inserted_count": 0}}))
                return 0

        conn = stack.enter_context(connect())
        if a.dry_run:
            if a.snapshot_dir:
                boards = [json.loads(f.read_bytes()) for f in sorted(a.snapshot_dir.glob("*.json"))]
        else:
            boards, quota_report = fetch_scan_boards(
                conn, run, leagues, effective_cap, effective_provider, mode=a.mode, start=start, end=end
            )

        if not boards and quota_report.get("quota_stopped"):
            print(json.dumps({"quota": quota_report, "scan": {"inserted_count": 0, "fixtures_scanned": 0}}, indent=2))
            return 0

        with conn.transaction():
            if not publish:
                conn.execute("SET TRANSACTION READ ONLY")
            result = evaluate(
                conn,
                boards,
                leagues,
                start,
                end,
                publish=publish,
                data_provider=quota_report["data_provider"],
                scan_mode=quota_report.get("effective_mode", a.mode),
            )
            if publish:
                successful = (
                    (bool(boards) or quota_report.get("preflight_skipped"))
                    and not quota_report.get("quota_stopped") and not quota_report.get("failed_calls")
                )
                record_run(conn, "scanner", result["inserted_count"], versions=result["versions"],
                           run_id=successful_scan_ops_id(a.mode) if successful else None)
                inserted_ids = [p['pick_id'] for p in result['inserted']]
                run_label = f"{a.mode} · {run}"
                batch = save_scan_batch(conn, inserted_ids, run_label)

        if publish:
            conn.commit()  # Notify only after ledger and chain rows are visible to readers.
            notify_scan(conn, inserted_ids, batch, run_label)

    if publish and not quota_report.get("quota_stopped") and not quota_report.get("preflight_skipped") and result["fixtures_scanned"] == 0:
        send_admin_alert("Scanner returned zero fixtures", "A live scan found no eligible fixtures in the requested window.")

    print(json.dumps({"quota": quota_report, "scan": result}, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
