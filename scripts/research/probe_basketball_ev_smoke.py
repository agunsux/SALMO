"""
SALMO Phase 13A (Stage 1) — Isolated Basketball Smoke Probe (`EuroLeague`, `NCAAB`, `NBA`).

Research-only script evaluating whether the Top-Down Pinnacle 2-Way Power De-Vig
architecture from `pipelines/tennis/pricing.py` transfers cleanly to basketball
`h2h` (moneyline) and `spreads` (exact-point matching only) on The Odds API v4.

Strict safety guardrails:
  - 0 OddsPapi calls, 0 API-Football calls, $0.00 Monid, 0 database connections/writes.
  - Hard credit cap: <= 6 credits total on The Odds API v4.
    Default `--live` query uses a curated 10-bookmaker EU+US pack (`ceil(10/10) * 2 = 2`
    credits/league x 3 leagues = 6 credits max), because `regions=eu,us` with 2 markets
    costs 4 credits/league (12 credits for 3 leagues).
  - Fails closed immediately if `x-requests-remaining < 100` before or after any call.
  - Writes raw JSON snapshots strictly outside git (`C:\\Users\\RYZEN\\.antigravity-ide\\SALMO-basketball-probe-out`).
  - Never prints or logs API keys/secrets.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from math import exp, expm1, isfinite, log
import os
from pathlib import Path
import re
import statistics
import sys
from typing import Any, Callable, Mapping, Sequence

import httpx
from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[2]
MAIN_CHECKOUT_ROOT = Path(r"c:\Users\RYZEN\.antigravity-ide\SALMO")

THE_ODDS_API_BASE = "https://api.the-odds-api.com/v4"
TARGET_SPORTS: tuple[str, ...] = (
    "basketball_euroleague",
    "basketball_ncaab",
    "basketball_nba",
)
TARGET_MARKETS: tuple[str, ...] = ("h2h", "spreads")

# Exact 10 bookmakers = 1 region-equivalent in TOA v4 billing (ceil(10/10) * 2 markets = 2 credits/league).
DEFAULT_CURATED_BOOKMAKERS: tuple[str, ...] = (
    "pinnacle",
    "onexbet",
    "bet365",
    "unibet_eu",
    "draftkings",
    "fanduel",
    "williamhill",
    "betmgm",
    "marathonbet",
    "betsson",
)
TRACKED_BOOKMAKERS: tuple[str, ...] = (
    "pinnacle",
    "onexbet",
    "22bet",
    "bet365",
    "unibet",
    "unibet_eu",
    "draftkings",
    "fanduel",
    "williamhill",
    "betmgm",
    "marathonbet",
    "betsson",
)
BLOCKED_EXCHANGES: frozenset[str] = frozenset({
    "betfair",
    "betfair_ex_eu",
    "betfair_ex_uk",
    "betfair_ex_au",
    "betfair_exchange",
    "betfair-ex",
    "matchbook",
    "smarkets",
    "betdaq",
    "orbitx",
})

MIN_EV_PCT = 2.5
MAX_EV_PCT = 12.0
STALE_MEDIAN_GAP_PCT = 8.0
MIN_SOFT_BOOKS_FOR_MEDIAN = 3
HARD_CREDIT_CAP = 6
MIN_REMAINING_CREDITS = 100

DEFAULT_RAW_OUT_DIR = Path(r"C:\Users\RYZEN\.antigravity-ide\SALMO-basketball-probe-out")
DEFAULT_REPORT_PATH = REPO_ROOT / "docs" / "research" / "BASKETBALL_SMOKE_PROBE_202701.md"


# ---------------------------------------------------------------------------
# Exact Tennis-Parity 2-Way Power De-Vig & EV Math (Isolated Local Replica)
# ---------------------------------------------------------------------------

def _validate_odds(o: float) -> float:
    if isinstance(o, bool) or not isinstance(o, (int, float)) or not isfinite(o) or o <= 1.0:
        raise ValueError("Decimal odds must be finite and greater than one")
    return float(o)


def power_devig(odds_a: float, odds_b: float) -> tuple[float, float]:
    """Exact 128-iteration bisection matching `pipelines/tennis/pricing.py`."""
    a, b = log(_validate_odds(odds_a)), log(_validate_odds(odds_b))
    a, b = max(a, b), min(a, b)
    lo, hi = 0.0, 1.0
    while exp(-hi * a) > -expm1(-hi * b):
        hi *= 2.0
    for _ in range(128):
        k = (lo + hi) / 2.0
        if k in (lo, hi):
            break
        if exp(-k * a) > -expm1(-k * b):
            lo = k
        else:
            hi = k
    longshot = exp(-((lo + hi) / 2.0) * a)
    pair = (longshot, 1.0 - longshot)
    return pair if odds_a >= odds_b else pair[::-1]


def expected_value_pct(p_sharp: float, soft_odds: float) -> float:
    if isinstance(p_sharp, bool) or not isinstance(p_sharp, (int, float)) or not (0.0 <= p_sharp <= 1.0):
        raise ValueError("Invalid probability")
    return (float(p_sharp) * _validate_odds(soft_odds) - 1.0) * 100.0


def estimate_odds_credit_cost(
    *,
    markets: Sequence[str],
    regions: Sequence[str] | None = None,
    bookmakers: Sequence[str] | None = None,
) -> int:
    """TOA v4 billing formula: ceil(len(bookmakers)/10) * markets OR len(regions) * markets."""
    n_markets = len(list(dict.fromkeys(m.strip().lower() for m in markets if m.strip())))
    if n_markets <= 0:
        raise ValueError("At least one market is required")
    if bookmakers:
        n_books = len(list(dict.fromkeys(b.strip().lower() for b in bookmakers if b.strip())))
        if n_books <= 0:
            raise ValueError("Bookmakers list cannot be empty")
        return math.ceil(n_books / 10) * n_markets
    if not regions:
        raise ValueError("Either regions or bookmakers must be provided")
    n_regions = len(list(dict.fromkeys(r.strip().lower() for r in regions if r.strip())))
    if n_regions <= 0:
        raise ValueError("At least one region is required")
    return n_regions * n_markets


# ---------------------------------------------------------------------------
# Strict Parsing, Line Matching, EV & Anti-Stale Outlier Filtering
# ---------------------------------------------------------------------------

def _parse_int_header(headers: Mapping[str, str], name: str) -> int | None:
    target = name.lower()
    for key, raw in headers.items():
        if key.lower() == target:
            try:
                val = int(str(raw).strip())
                return val if val >= 0 else None
            except ValueError:
                return None
    return None


def _is_valid_price(val: Any) -> bool:
    return not isinstance(val, bool) and isinstance(val, (int, float)) and isfinite(val) and float(val) > 1.0


def _is_valid_point(val: Any) -> bool:
    return not isinstance(val, bool) and isinstance(val, (int, float)) and isfinite(val)


def _extract_h2h(bookmaker: Mapping[str, Any], home: str, away: str) -> tuple[float, float] | None:
    markets = bookmaker.get("markets")
    if not isinstance(markets, list):
        return None
    h_key, a_key = home.casefold(), away.casefold()
    for mkt in markets:
        if not isinstance(mkt, dict) or mkt.get("key") != "h2h":
            continue
        outcomes = mkt.get("outcomes")
        if not isinstance(outcomes, list):
            continue
        prices: dict[str, float] = {}
        for out in outcomes:
            if not isinstance(out, dict):
                continue
            name = str(out.get("name") or "").strip().casefold()
            price = out.get("price")
            if name in (h_key, a_key) and _is_valid_price(price):
                prices[name] = float(price)
        if h_key in prices and a_key in prices:
            return prices[h_key], prices[a_key]
    return None


def _extract_spreads_map(
    bookmaker: Mapping[str, Any],
    home: str,
    away: str,
) -> dict[tuple[str, float], float]:
    """Return mapping `(team_casefold, round(point, 4)) -> decimal_odds`."""
    out_map: dict[tuple[str, float], float] = {}
    markets = bookmaker.get("markets")
    if not isinstance(markets, list):
        return out_map
    h_key, a_key = home.casefold(), away.casefold()
    for mkt in markets:
        if not isinstance(mkt, dict) or mkt.get("key") != "spreads":
            continue
        outcomes = mkt.get("outcomes")
        if not isinstance(outcomes, list):
            continue
        for out in outcomes:
            if not isinstance(out, dict):
                continue
            name = str(out.get("name") or "").strip().casefold()
            point = out.get("point")
            price = out.get("price")
            if name in (h_key, a_key) and _is_valid_point(point) and _is_valid_price(price):
                out_map[(name, round(float(point), 4))] = float(price)
    return out_map


def _extract_pinnacle_spread_pair(
    pin_map: Mapping[tuple[str, float], float],
    home: str,
    away: str,
) -> tuple[float, float, float, float] | None:
    """Return `(home_point, home_price, away_point, away_price)` for a unique symmetric pair."""
    h_key, a_key = home.casefold(), away.casefold()
    home_entries = [(pt, pr) for (nm, pt), pr in pin_map.items() if nm == h_key]
    if not home_entries:
        return None
    matches: list[tuple[float, float, float, float]] = []
    for h_pt, h_pr in home_entries:
        a_pt = round(-h_pt, 4)
        if abs(a_pt) == 0.0:
            a_pt = 0.0
        a_pr = pin_map.get((a_key, a_pt))
        if a_pr is not None:
            matches.append((h_pt, h_pr, a_pt, a_pr))
    if not matches:
        return None
    # Deterministic tie-break: smallest |spread| (main line closest to balanced).
    matches.sort(key=lambda t: (abs(t[0]), t[0]))
    return matches[0]


def _evaluate_side_quotes(
    *,
    event_id: str,
    match_label: str,
    market: str,
    selection: str,
    point: float | None,
    p_sharp: float,
    soft_quotes: Sequence[tuple[str, float]],
) -> dict[str, Any] | None:
    """Evaluate a single side against Pinnacle fair prob with EV & anti-stale filters."""
    if not soft_quotes or not (0.0 < p_sharp < 1.0):
        return None
    best_book, best_odds = min(soft_quotes, key=lambda kv: (-kv[1], kv[0]))
    ev_pct = expected_value_pct(p_sharp, best_odds)
    if ev_pct < MIN_EV_PCT:
        return None

    soft_count = len(soft_quotes)
    soft_median: float | None = None
    median_odds_gap_pct: float | None = None
    median_implied_gap_pct: float | None = None
    if soft_count >= MIN_SOFT_BOOKS_FOR_MEDIAN:
        soft_median = float(statistics.median(o for _, o in soft_quotes))
        median_odds_gap_pct = (best_odds / soft_median - 1.0) * 100.0
        median_implied_gap_pct = ((1.0 / soft_median) - (1.0 / best_odds)) * 100.0

    flag = "CLEAN_CANDIDATE"
    reason = "OK"
    if ev_pct > MAX_EV_PCT:
        flag = "REJECT_OUTLIER_EV_GT_12"
        reason = "EV_GT_12"
    elif soft_count < 2:
        flag = "FLAG_STALE_OUTLIER"
        reason = "ISOLATED_SINGLE_SOFT_BOOK"
    elif (
        soft_count >= MIN_SOFT_BOOKS_FOR_MEDIAN
        and (
            (median_odds_gap_pct is not None and median_odds_gap_pct > STALE_MEDIAN_GAP_PCT)
            or (median_implied_gap_pct is not None and median_implied_gap_pct > STALE_MEDIAN_GAP_PCT)
        )
    ):
        flag = "FLAG_STALE_OUTLIER"
        reason = "BEST_EXCEEDS_SOFT_MEDIAN_GT_8PCT"

    return {
        "event_id": event_id,
        "match": match_label,
        "market": market,
        "selection": selection,
        "point": point,
        "pinnacle_fair_odds": round(1.0 / p_sharp, 4),
        "pinnacle_fair_prob": round(p_sharp, 6),
        "best_soft_book": best_book,
        "best_soft_odds": round(best_odds, 4),
        "soft_book_count": soft_count,
        "soft_median_odds": round(soft_median, 4) if soft_median is not None else None,
        "median_odds_gap_pct": round(median_odds_gap_pct, 3) if median_odds_gap_pct is not None else None,
        "median_implied_gap_pct": round(median_implied_gap_pct, 3) if median_implied_gap_pct is not None else None,
        "ev_pct": round(ev_pct, 4),
        "flag": flag,
        "reason": reason,
    }


def analyze_sport_events(sport_key: str, events: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Analyze a single sport's events across `h2h` and `spreads` with zero network/DB calls."""
    valid_events = [e for e in events if isinstance(e, dict)]
    total_events = len(valid_events)

    bookmaker_event_counts: Counter[str] = Counter()
    all_bookmakers_seen: set[str] = set()

    market_stats: dict[str, dict[str, Any]] = {}
    for market in TARGET_MARKETS:
        pin_count = 0
        ge3_soft_count = 0
        raw_ev = 0
        rej_ev_gt_12 = 0
        rej_stale = 0
        clean_list: list[dict[str, Any]] = []
        flagged_list: list[dict[str, Any]] = []
        top_soft_counter: Counter[str] = Counter()
        mkt_books_seen: Counter[str] = Counter()

        for ev in valid_events:
            ev_id = str(ev.get("id") or "").strip()
            home = str(ev.get("home_team") or "").strip()
            away = str(ev.get("away_team") or "").strip()
            bms = ev.get("bookmakers")
            if not ev_id or not home or not away or home == away or not isinstance(bms, list):
                continue
            match_label = f"{home} vs {away}"

            pin_bm: dict[str, Any] | None = None
            soft_bms: list[tuple[str, dict[str, Any]]] = []
            seen_in_ev: set[str] = set()
            for bm in bms:
                if not isinstance(bm, dict):
                    continue
                bkey = str(bm.get("key") or "").strip().lower()
                if not bkey:
                    continue
                if market == "h2h":
                    # Track overall event-level presence once (in the first market loop).
                    if bkey not in seen_in_ev:
                        bookmaker_event_counts[bkey] += 1
                        all_bookmakers_seen.add(bkey)
                        seen_in_ev.add(bkey)
                if bkey == "pinnacle":
                    pin_bm = bm
                elif bkey in BLOCKED_EXCHANGES:
                    continue
                else:
                    soft_bms.append((bkey, bm))

            if pin_bm is None:
                continue

            if market == "h2h":
                pin_pair = _extract_h2h(pin_bm, home, away)
                if pin_pair is None:
                    continue
                mkt_books_seen["pinnacle"] += 1
                try:
                    p_home, p_away = power_devig(pin_pair[0], pin_pair[1])
                except ValueError:
                    continue
                soft_home: list[tuple[str, float]] = []
                soft_away: list[tuple[str, float]] = []
                for bkey, sbm in soft_bms:
                    spair = _extract_h2h(sbm, home, away)
                    if spair is not None:
                        mkt_books_seen[bkey] += 1
                        soft_home.append((bkey, spair[0]))
                        soft_away.append((bkey, spair[1]))
                h_pt = None
                a_pt = None
            else:
                pin_smap = _extract_spreads_map(pin_bm, home, away)
                spread_pair = _extract_pinnacle_spread_pair(pin_smap, home, away)
                if spread_pair is None:
                    continue
                h_pt, h_pin_pr, a_pt, a_pin_pr = spread_pair
                mkt_books_seen["pinnacle"] += 1
                try:
                    p_home, p_away = power_devig(h_pin_pr, a_pin_pr)
                except ValueError:
                    continue
                h_lookup = (home.casefold(), round(h_pt, 4))
                a_lookup = (away.casefold(), round(a_pt, 4))
                soft_home = []
                soft_away = []
                for bkey, sbm in soft_bms:
                    smap = _extract_spreads_map(sbm, home, away)
                    sh = smap.get(h_lookup)
                    sa = smap.get(a_lookup)
                    if sh is not None:
                        soft_home.append((bkey, sh))
                    if sa is not None:
                        soft_away.append((bkey, sa))
                    if sh is not None or sa is not None:
                        mkt_books_seen[bkey] += 1

            pin_count += 1
            if min(len(soft_home), len(soft_away)) >= MIN_SOFT_BOOKS_FOR_MEDIAN:
                ge3_soft_count += 1

            for side_name, side_pt, p_sharp, s_quotes in (
                (home, h_pt, p_home, soft_home),
                (away, a_pt, p_away, soft_away),
            ):
                res = _evaluate_side_quotes(
                    event_id=ev_id,
                    match_label=match_label,
                    market=market,
                    selection=side_name,
                    point=side_pt,
                    p_sharp=p_sharp,
                    soft_quotes=s_quotes,
                )
                if res is None:
                    continue
                raw_ev += 1
                if res["flag"] == "CLEAN_CANDIDATE":
                    clean_list.append(res)
                    top_soft_counter[res["best_soft_book"]] += 1
                elif res["flag"] == "REJECT_OUTLIER_EV_GT_12":
                    rej_ev_gt_12 += 1
                    flagged_list.append(res)
                else:
                    rej_stale += 1
                    flagged_list.append(res)

        top_5 = [
            {"bookmaker": bk, "count": cnt}
            for bk, cnt in sorted(top_soft_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
        ]
        market_stats[market] = {
            "total_events": total_events,
            "events_with_pinnacle": pin_count,
            "pinnacle_coverage_pct": round(100.0 * pin_count / total_events, 2) if total_events else 0.0,
            "events_with_ge3_soft": ge3_soft_count,
            "ge3_soft_pct": round(100.0 * ge3_soft_count / total_events, 2) if total_events else 0.0,
            "raw_ev_candidates": raw_ev,
            "rejected_ev_gt_12": rej_ev_gt_12,
            "rejected_stale_outlier": rej_stale,
            "clean_ev_candidates": len(clean_list),
            "clean_mean_ev_pct": (
                round(statistics.fmean(c["ev_pct"] for c in clean_list), 3) if clean_list else None
            ),
            "clean_mean_odds": (
                round(statistics.fmean(c["best_soft_odds"] for c in clean_list), 3) if clean_list else None
            ),
            "top_5_soft_books": top_5,
            "market_bookmaker_event_counts": dict(sorted(mkt_books_seen.items())),
        }

    tracked = {bk: int(bookmaker_event_counts.get(bk, 0)) for bk in TRACKED_BOOKMAKERS}
    return {
        "sport_key": sport_key,
        "total_events": total_events,
        "tracked_bookmaker_counts": tracked,
        "all_bookmakers_seen": sorted(all_bookmakers_seen),
        "markets": market_stats,
    }


# ---------------------------------------------------------------------------
# Key Loader (In-Memory Only — Never Prints or Copies Secrets)
# ---------------------------------------------------------------------------

def load_toa_key_in_memory(env: Mapping[str, str] | None = None) -> str | None:
    if env is not None:
        val = (env.get("THE_ODDS_API_KEY") or "").strip()
        return val or None
    val = (os.getenv("THE_ODDS_API_KEY") or "").strip()
    if val:
        return val
    for root in (REPO_ROOT, MAIN_CHECKOUT_ROOT):
        for fname in (".env", ".env.local"):
            path = root / fname
            if path.is_file():
                parsed = dotenv_values(path)
                raw = (parsed.get("THE_ODDS_API_KEY") or "").strip()
                if raw:
                    return raw
    return None


# ---------------------------------------------------------------------------
# Synthetic Dry-Run Fixtures (0 Credits, Exercises Every Filter)
# ---------------------------------------------------------------------------

def build_dry_run_fixtures() -> dict[str, list[dict[str, Any]]]:
    """Deterministic synthetic fixtures covering clean EV, EV>12%, stale outlier, exchange block, and spread mismatch."""
    return {
        "basketball_euroleague": [
            {
                "id": "dry-el-1",
                "sport_key": "basketball_euroleague",
                "commence_time": "2027-01-03T19:00:00Z",
                "home_team": "Real Madrid",
                "away_team": "Fenerbahce",
                "bookmakers": [
                    {
                        "key": "pinnacle",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Real Madrid", "price": 1.65}, {"name": "Fenerbahce", "price": 2.38}]},
                            {"key": "spreads", "outcomes": [{"name": "Real Madrid", "point": -4.5, "price": 1.95}, {"name": "Fenerbahce", "point": 4.5, "price": 1.95}]},
                        ],
                    },
                    {
                        "key": "onexbet",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Real Madrid", "price": 1.72}, {"name": "Fenerbahce", "price": 2.25}]},
                            {"key": "spreads", "outcomes": [{"name": "Real Madrid", "point": -4.5, "price": 2.08}, {"name": "Fenerbahce", "point": 4.5, "price": 1.85}]},
                        ],
                    },
                    {
                        "key": "unibet_eu",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Real Madrid", "price": 1.66}, {"name": "Fenerbahce", "price": 2.30}]},
                            {"key": "spreads", "outcomes": [{"name": "Real Madrid", "point": -4.5, "price": 1.96}, {"name": "Fenerbahce", "point": 4.5, "price": 1.90}]},
                        ],
                    },
                    {
                        "key": "bet365",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Real Madrid", "price": 1.64}, {"name": "Fenerbahce", "price": 2.32}]},
                            {"key": "spreads", "outcomes": [{"name": "Real Madrid", "point": -4.5, "price": 1.98}, {"name": "Fenerbahce", "point": 4.5, "price": 1.90}]},
                        ],
                    },
                    {
                        "key": "betfair_ex_eu",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Real Madrid", "price": 1.85}, {"name": "Fenerbahce", "price": 2.60}]},
                        ],
                    },
                ],
            },
            {
                "id": "dry-el-2-mismatch-and-nopin",
                "sport_key": "basketball_euroleague",
                "commence_time": "2027-01-03T20:00:00Z",
                "home_team": "Olympiacos",
                "away_team": "Panathinaikos",
                "bookmakers": [
                    {
                        "key": "bet365",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Olympiacos", "price": 1.80}, {"name": "Panathinaikos", "price": 2.10}]},
                        ],
                    },
                ],
            },
        ],
        "basketball_ncaab": [
            {
                "id": "dry-ncaab-1",
                "sport_key": "basketball_ncaab",
                "commence_time": "2027-01-04T00:00:00Z",
                "home_team": "Duke Blue Devils",
                "away_team": "North Carolina Tar Heels",
                "bookmakers": [
                    {
                        "key": "pinnacle",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Duke Blue Devils", "price": 1.50}, {"name": "North Carolina Tar Heels", "price": 2.75}]},
                            {"key": "spreads", "outcomes": [{"name": "Duke Blue Devils", "point": -6.5, "price": 1.95}, {"name": "North Carolina Tar Heels", "point": 6.5, "price": 1.95}]},
                        ],
                    },
                    {
                        "key": "draftkings",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Duke Blue Devils", "price": 1.48}, {"name": "North Carolina Tar Heels", "price": 3.25}]},
                            {"key": "spreads", "outcomes": [{"name": "Duke Blue Devils", "point": -6.5, "price": 1.92}, {"name": "North Carolina Tar Heels", "point": 6.5, "price": 2.30}]},
                        ],
                    },
                    {
                        "key": "fanduel",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Duke Blue Devils", "price": 1.49}, {"name": "North Carolina Tar Heels", "price": 2.70}]},
                            {"key": "spreads", "outcomes": [{"name": "Duke Blue Devils", "point": -6.5, "price": 1.93}, {"name": "North Carolina Tar Heels", "point": 6.5, "price": 1.91}]},
                        ],
                    },
                    {
                        "key": "betmgm",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Duke Blue Devils", "price": 1.47}, {"name": "North Carolina Tar Heels", "price": 2.68}]},
                            {"key": "spreads", "outcomes": [{"name": "Duke Blue Devils", "point": -6.5, "price": 1.90}, {"name": "North Carolina Tar Heels", "point": 6.5, "price": 1.92}]},
                        ],
                    },
                    {
                        "key": "williamhill",
                        "markets": [
                            {"key": "spreads", "outcomes": [{"name": "Duke Blue Devils", "point": -7.5, "price": 2.40}, {"name": "North Carolina Tar Heels", "point": 7.5, "price": 1.60}]},
                        ],
                    },
                ],
            },
        ],
        "basketball_nba": [
            {
                "id": "dry-nba-1",
                "sport_key": "basketball_nba",
                "commence_time": "2027-01-04T01:00:00Z",
                "home_team": "Boston Celtics",
                "away_team": "Denver Nuggets",
                "bookmakers": [
                    {
                        "key": "pinnacle",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": 1.80}, {"name": "Denver Nuggets", "price": 2.12}]},
                            {"key": "spreads", "outcomes": [{"name": "Boston Celtics", "point": -2.5, "price": 1.95}, {"name": "Denver Nuggets", "point": 2.5, "price": 1.95}]},
                        ],
                    },
                    {
                        "key": "draftkings",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": 1.82}, {"name": "Denver Nuggets", "price": 2.05}]},
                            {"key": "spreads", "outcomes": [{"name": "Boston Celtics", "point": -2.5, "price": 1.98}, {"name": "Denver Nuggets", "point": 2.5, "price": 1.88}]},
                        ],
                    },
                    {
                        "key": "fanduel",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": 1.90}, {"name": "Denver Nuggets", "price": 2.00}]},
                            {"key": "spreads", "outcomes": [{"name": "Boston Celtics", "point": -2.5, "price": 2.06}, {"name": "Denver Nuggets", "point": 2.5, "price": 1.84}]},
                        ],
                    },
                    {
                        "key": "bet365",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": 1.83}, {"name": "Denver Nuggets", "price": 2.04}]},
                            {"key": "spreads", "outcomes": [{"name": "Boston Celtics", "point": -2.5, "price": 1.95}, {"name": "Denver Nuggets", "point": 2.5, "price": 1.91}]},
                        ],
                    },
                    {
                        "key": "matchbook",
                        "markets": [
                            {"key": "h2h", "outcomes": [{"name": "Boston Celtics", "price": 2.05}, {"name": "Denver Nuggets", "price": 2.25}]},
                        ],
                    },
                ],
            },
        ],
    }


# ---------------------------------------------------------------------------
# Live Probe Runner (Hard-Capped <= 6 Credits, Remaining >= 100, 0 OddsPapi)
# ---------------------------------------------------------------------------

def _redact_error(text: str) -> str:
    return re.sub(r"apiKey=[^&\s\"']+", "apiKey=REDACTED", text or "")[:200]


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    path.write_bytes(normalized.encode("utf-8"))


def run_live_probe(
    *,
    api_key: str | None,
    sports: Sequence[str] = TARGET_SPORTS,
    markets: Sequence[str] = TARGET_MARKETS,
    bookmakers: Sequence[str] | None = DEFAULT_CURATED_BOOKMAKERS,
    regions: Sequence[str] | None = None,
    max_credits: int = HARD_CREDIT_CAP,
    min_remaining: int = MIN_REMAINING_CREDITS,
    raw_out_dir: Path = DEFAULT_RAW_OUT_DIR,
    http_get: Callable[..., Any] = httpx.get,
) -> dict[str, Any]:
    """Execute at most 1x /sports?all=true (0 cr) + <=6 credits of /odds snapshots."""
    effective_cap = min(max(0, int(max_credits)), HARD_CREDIT_CAP)
    result: dict[str, Any] = {
        "mode": "LIVE",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "OK",
        "stopped_reason": None,
        "oddspapi_requests": 0,
        "api_football_requests": 0,
        "monid_usd": 0.0,
        "credits_spent": 0,
        "x_requests_last_total": 0,
        "x_requests_remaining": None,
        "billing_mode": (
            f"bookmakers={','.join(bookmakers)}" if bookmakers else f"regions={','.join(regions or ())}"
        ),
        "estimated_cost_per_league": estimate_odds_credit_cost(
            markets=markets, regions=regions, bookmakers=bookmakers
        ),
        "max_credits_cap": effective_cap,
        "min_remaining_guard": min_remaining,
        "active_sports_verified": [],
        "raw_files_written": [],
        "sports": {},
    }

    if not api_key:
        result["status"] = "NO_API_KEY"
        result["stopped_reason"] = "THE_ODDS_API_KEY_NOT_CONFIGURED"
        return result

    # 1. Zero-credit GET /v4/sports?all=true
    sports_resp = http_get(
        f"{THE_ODDS_API_BASE}/sports",
        params={"all": "true", "apiKey": api_key},
        headers={"Accept": "application/json"},
        timeout=httpx.Timeout(30, connect=8),
        follow_redirects=False,
    )
    req_last = _parse_int_header(sports_resp.headers, "x-requests-last")
    req_rem = _parse_int_header(sports_resp.headers, "x-requests-remaining")
    result["x_requests_remaining"] = req_rem
    if req_last is not None:
        result["credits_spent"] += req_last
        result["x_requests_last_total"] += req_last
    if sports_resp.status_code != 200:
        raise RuntimeError(f"/v4/sports HTTP {sports_resp.status_code}: {_redact_error(sports_resp.text)}")

    sports_payload = sports_resp.json()
    if not isinstance(sports_payload, list):
        raise RuntimeError("Unexpected /v4/sports payload schema")

    active_set = {
        str(item["key"])
        for item in sports_payload
        if isinstance(item, dict) and item.get("active") is True and isinstance(item.get("key"), str)
    }
    target_active = [sk for sk in sports if sk in active_set]
    result["active_sports_verified"] = target_active

    if req_rem is not None and req_rem < min_remaining:
        result["status"] = "STOPPED_QUOTA_GUARD"
        result["stopped_reason"] = "REMAINING_BELOW_100"
        return result

    raw_out_dir.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    est_cost = result["estimated_cost_per_league"]

    # 2. Hard-capped 1x snapshot per active sport
    for sport_key in target_active:
        if result["x_requests_remaining"] is not None and result["x_requests_remaining"] < min_remaining:
            result["status"] = "STOPPED_QUOTA_GUARD"
            result["stopped_reason"] = "REMAINING_BELOW_100"
            break
        if result["credits_spent"] + est_cost > effective_cap:
            result["status"] = "STOPPED_CREDIT_CAP"
            result["stopped_reason"] = "HARD_CREDIT_CAP_REACHED"
            break

        params: dict[str, str] = {
            "markets": ",".join(markets),
            "oddsFormat": "decimal",
            "apiKey": api_key,
        }
        if bookmakers:
            params["bookmakers"] = ",".join(bookmakers)
        else:
            params["regions"] = ",".join(regions or ())

        odds_resp = http_get(
            f"{THE_ODDS_API_BASE}/sports/{sport_key}/odds",
            params=params,
            headers={"Accept": "application/json"},
            timeout=httpx.Timeout(30, connect=8),
            follow_redirects=False,
        )
        call_last = _parse_int_header(odds_resp.headers, "x-requests-last")
        call_rem = _parse_int_header(odds_resp.headers, "x-requests-remaining")
        charged = call_last if call_last is not None else est_cost
        result["credits_spent"] += charged
        result["x_requests_last_total"] += charged
        if call_rem is not None:
            result["x_requests_remaining"] = call_rem

        if odds_resp.status_code != 200:
            raise RuntimeError(
                f"/v4/sports/{sport_key}/odds HTTP {odds_resp.status_code}: {_redact_error(odds_resp.text)}"
            )

        payload = odds_resp.json()
        if not isinstance(payload, list):
            raise RuntimeError(f"Unexpected odds payload schema for {sport_key}")

        raw_path = raw_out_dir / f"{sport_key}_{ts_tag}.json"
        _write_lf(raw_path, json.dumps(payload, indent=2, ensure_ascii=True))
        result["raw_files_written"].append(str(raw_path))
        result["sports"][sport_key] = {
            **analyze_sport_events(sport_key, payload),
            "x_requests_last": call_last,
            "x_requests_remaining": call_rem,
        }

        if call_rem is not None and call_rem < min_remaining:
            result["status"] = "STOPPED_QUOTA_GUARD"
            result["stopped_reason"] = "REMAINING_BELOW_100"
            break

    return result


def run_dry_run_probe(*, raw_out_dir: Path = DEFAULT_RAW_OUT_DIR) -> dict[str, Any]:
    fixtures = build_dry_run_fixtures()
    raw_out_dir.mkdir(parents=True, exist_ok=True)
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_files: list[str] = []
    sports_out: dict[str, Any] = {}
    for sk in TARGET_SPORTS:
        payload = fixtures[sk]
        raw_path = raw_out_dir / f"dry_run_{sk}_{ts_tag}.json"
        _write_lf(raw_path, json.dumps(payload, indent=2, ensure_ascii=True))
        raw_files.append(str(raw_path))
        sports_out[sk] = analyze_sport_events(sk, payload)

    return {
        "mode": "DRY_RUN",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "DRY_RUN_SYNTHETIC_OK",
        "stopped_reason": None,
        "oddspapi_requests": 0,
        "api_football_requests": 0,
        "monid_usd": 0.0,
        "credits_spent": 0,
        "x_requests_last_total": 0,
        "x_requests_remaining": None,
        "billing_mode": f"bookmakers={','.join(DEFAULT_CURATED_BOOKMAKERS)}",
        "estimated_cost_per_league": estimate_odds_credit_cost(
            markets=TARGET_MARKETS, bookmakers=DEFAULT_CURATED_BOOKMAKERS
        ),
        "max_credits_cap": HARD_CREDIT_CAP,
        "min_remaining_guard": MIN_REMAINING_CREDITS,
        "active_sports_verified": list(TARGET_SPORTS),
        "raw_files_written": raw_files,
        "sports": sports_out,
    }


# ---------------------------------------------------------------------------
# Markdown Report Renderer (Aggregate Stats Only — No Raw Odds Arrays)
# ---------------------------------------------------------------------------

def render_markdown_report(result: Mapping[str, Any]) -> str:
    mode = str(result.get("mode") or "DRY_RUN")
    is_live = mode == "LIVE" and result.get("status") != "NO_API_KEY"
    lines: list[str] = [
        "# SALMO Phase 13A (Stage 1) — Basketball Smoke Probe (`EuroLeague`, `NCAAB`, `NBA`)",
        "",
        f"- **Generated (UTC):** `{result['generated_at_utc']}`",
        f"- **Mode:** `{mode}` (`{result['status']}`)"
        + ("" if is_live else " — **SYNTHETIC MOCK DATA ONLY; LIVE KEY NOT PRESENT**"),
        f"- **Billing Query Mode:** `{result['billing_mode']}` (`{result['estimated_cost_per_league']}` credits/league, hard cap `<= {result['max_credits_cap']}` credits)",
        f"- **Credits Spent (The Odds API):** `{result['credits_spent']}` (`x-requests-last` total: `{result['x_requests_last_total']}`, remaining: `{result['x_requests_remaining']}`)",
        f"- **OddsPapi / API-Football / Monid:** `0` / `0` / `$0.00`",
        f"- **Stopped Reason:** `{result.get('stopped_reason') or 'NONE'}`",
        f"- **Pricing & Filter Parity:** Pinnacle 2-Way Power De-Vig (`pipelines/tennis/pricing.py`), exact spread point match only, EV `[+2.5%, +12.0%]`, exchange blocklist, anti-stale median gap `<= +8.0%` (`>= 3` soft books; single isolated book flagged).",
        "",
        "## 1. League x Market Summary",
        "",
    ]
    if not is_live:
        lines.extend([
            "> **NOTE:** Tabel di bawah ini berasal dari **fixture sintetis `--dry-run`** untuk memverifikasi logika de-vig, matching garis spread, dan filter anti-stale. **Bukan data pasar live.**",
            "",
        ])

    lines.extend([
        "| League | Market | Events | Pinnacle Cov % | >=3 Soft % | Raw EV >=2.5% | Rej >12% | Rej Stale | Clean EV | Mean EV % | Mean Odds | Top Soft Books |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
    ])
    for sk in TARGET_SPORTS:
        sdata = (result.get("sports") or {}).get(sk)
        if not sdata:
            for mkt in TARGET_MARKETS:
                lines.append(f"| `{sk}` | `{mkt}` | 0 | 0.0% | 0.0% | 0 | 0 | 0 | 0 | n/a | n/a | - |")
            continue
        for mkt in TARGET_MARKETS:
            m = sdata["markets"][mkt]
            top_str = ", ".join(f"`{t['bookmaker']}`({t['count']})" for t in m["top_5_soft_books"]) or "-"
            mean_ev = f"{m['clean_mean_ev_pct']:+.3f}%" if m["clean_mean_ev_pct"] is not None else "n/a"
            mean_odds = f"{m['clean_mean_odds']:.3f}" if m["clean_mean_odds"] is not None else "n/a"
            lines.append(
                f"| `{sk}` | `{mkt}` | {m['total_events']} | {m['pinnacle_coverage_pct']:.1f}% | "
                f"{m['ge3_soft_pct']:.1f}% | {m['raw_ev_candidates']} | {m['rejected_ev_gt_12']} | "
                f"{m['rejected_stale_outlier']} | **{m['clean_ev_candidates']}** | {mean_ev} | {mean_odds} | {top_str} |"
            )

    lines.extend([
        "",
        "## 2. Tracked Bookmaker Coverage (Events Quoted)",
        "",
        "| Bookmaker | " + " | ".join(f"`{sk}`" for sk in TARGET_SPORTS) + " |",
        "| :--- | " + " | ".join("---:" for _ in TARGET_SPORTS) + " |",
    ])
    for bk in TRACKED_BOOKMAKERS:
        vals = [str((result.get("sports") or {}).get(sk, {}).get("tracked_bookmaker_counts", {}).get(bk, 0)) for sk in TARGET_SPORTS]
        lines.append(f"| `{bk}` | " + " | ".join(vals) + " |")

    lines.extend([
        "",
        "## 3. Stage 1 -> Stage 2 Verdict",
        "",
    ])
    if not is_live:
        lines.extend([
            "- **`basketball_euroleague` (`h2h` / `spreads`):** `PENDING_LIVE_PROBE` (menunggu `THE_ODDS_API_KEY`).",
            "- **`basketball_ncaab` (`h2h` / `spreads`):** `PENDING_LIVE_PROBE` (menunggu `THE_ODDS_API_KEY`).",
            "- **`basketball_nba` (`h2h` / `spreads`):** `PENDING_LIVE_PROBE` (menunggu `THE_ODDS_API_KEY`).",
            "",
            "### Perintah 1 Baris Saat `THE_ODDS_API_KEY` Tersedia",
            "",
            "```powershell",
            "$env:THE_ODDS_API_KEY='<KEY>'; python scripts/research/probe_basketball_ev_smoke.py --live",
            "```",
            "",
            "- Default `--live` memakai paket tepat 10 bandar EU+US (`2` kredit/liga x `3` liga = `<= 6` kredit total) dan berhenti otomatis jika `x-requests-remaining < 100`.",
            "- Catatan billing TOA v4: `regions=eu,us` + `markets=h2h,spreads` berbiaya `2 x 2 = 4` kredit/liga (`12` kredit untuk 3 liga), sehingga script membatasinya keras agar tidak melewati `6` kredit.",
        ])
    else:
        for sk in TARGET_SPORTS:
            sdata = (result.get("sports") or {}).get(sk)
            if not sdata:
                lines.append(f"- **`{sk}`:** `SKIPPED_OR_INACTIVE`")
                continue
            parts = []
            for mkt in TARGET_MARKETS:
                m = sdata["markets"][mkt]
                verdict = "CANDIDATE_FOR_STAGE2" if (m["pinnacle_coverage_pct"] >= 60.0 and m["ge3_soft_pct"] >= 50.0 and m["clean_ev_candidates"] >= 1) else "NO_GO_OR_THIN"
                parts.append(f"`{mkt}`={verdict} (Pin {m['pinnacle_coverage_pct']:.1f}%, >=3soft {m['ge3_soft_pct']:.1f}%, clean={m['clean_ev_candidates']})")
            lines.append(f"- **`{sk}`:** " + "; ".join(parts))

    lines.append("")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--dry-run", action="store_true", help="Zero credits; synthetic mock fixtures")
    mode_group.add_argument("--live", action="store_true", help="Execute live TOA snapshot (hard cap <= 6 credits)")
    parser.add_argument(
        "--regions",
        default=None,
        help="Optional comma-separated TOA regions (note: eu,us with h2h,spreads costs 4 cr/league; capped at 6 total)",
    )
    parser.add_argument(
        "--max-credits",
        type=int,
        default=HARD_CREDIT_CAP,
        help="Hard credit ceiling (clamped to <= 6)",
    )
    parser.add_argument("--raw-out-dir", type=Path, default=DEFAULT_RAW_OUT_DIR)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH)
    args = parser.parse_args(argv)

    if args.live:
        api_key = load_toa_key_in_memory()
        regions = [r.strip().lower() for r in args.regions.split(",") if r.strip()] if args.regions else None
        bookmakers = None if regions else DEFAULT_CURATED_BOOKMAKERS
        result = run_live_probe(
            api_key=api_key,
            sports=TARGET_SPORTS,
            markets=TARGET_MARKETS,
            bookmakers=bookmakers,
            regions=regions,
            max_credits=args.max_credits,
            raw_out_dir=args.raw_out_dir,
        )
    else:
        result = run_dry_run_probe(raw_out_dir=args.raw_out_dir)

    _write_lf(args.report_path, render_markdown_report(result))
    print(json.dumps({
        "mode": result["mode"],
        "status": result["status"],
        "stopped_reason": result["stopped_reason"],
        "credits_spent": result["credits_spent"],
        "x_requests_remaining": result["x_requests_remaining"],
        "oddspapi_requests": result["oddspapi_requests"],
        "report_path": str(args.report_path),
        "raw_files_count": len(result["raw_files_written"]),
        "sports_summary": {
            sk: {
                mkt: {
                    k: m[k]
                    for k in (
                        "total_events",
                        "pinnacle_coverage_pct",
                        "ge3_soft_pct",
                        "raw_ev_candidates",
                        "rejected_ev_gt_12",
                        "rejected_stale_outlier",
                        "clean_ev_candidates",
                        "clean_mean_ev_pct",
                    )
                }
                for mkt, m in sdata["markets"].items()
            }
            for sk, sdata in result["sports"].items()
        },
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
