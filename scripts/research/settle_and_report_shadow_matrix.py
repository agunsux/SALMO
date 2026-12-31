"""
SALMO Phase 11K — Zero-Credit Settlement & CLV/ROI Reporter for `salmo_shadow_matrix_signals`.

Strictly 0 paid API credits:
  - Scores resolved from `archive.matches_canonical` (Tier 2, 0 API) or already-settled
    rows in `public.salmo_picks_ledger` (0 API). Never calls any paid scores endpoint.
  - Closing fair price resolved via a 0-credit cascade:
      1. Optional OddsPapi `GET /v4/historical-odds` (`cost = 0`, strict `pinnacle` only,
         no `pinnacle+30` fallback, `>= 5.25s` sleep) when `--use-historical-odds` is passed.
      2. Latest pre-kickoff `sharp_source = 'pinnacle'` snapshot in
         `public.salmo_shadow_ev_candidates` for the exact same `(fixture_key, market, selection, line_key)`.
      3. `archive.matches_canonical` Pinnacle closing odds (`ML`, `OU 2.5`, or matching `AH` close line).
  - Exact 5-outcome settlement (`WIN`, `HALF_WIN`, `PUSH`, `HALF_LOSS`, `LOSS`) & 1-Unit PnL
    across all `.0`, `.25`, `.5`, `.75` AH & OU lines, plus BTTS and ML.
  - CLV & ROI reporting strictly filtered to `experiment_rule_version = 'phase11k_v1'`,
    partitioned by `market x pricing_type x is_outlier`, with fixture-clustered 95% CI
    and explicit `BUILDING_SAMPLE` status whenever group `n < 100`.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal
import json
from math import isfinite
from pathlib import Path
import sys
import time
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from uuid import uuid4

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dotenv import load_dotenv

from pipelines.archive.db import get_connection
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.scanner.fair_price_telemetry import savepoint_write
from pipelines.scanner.pricing import SIDES, devig_market, pnl as pricing_pnl, status as pricing_status
from pipelines.scanner.providers import odds_key, request
from pipelines.scanner.run_7day_scan import MARKET_ID_LOOKUP, timestamp
from pipelines.scanner.settle_picks import CLV_SLEEP_SECONDS, archive_result, teams_match
from pipelines.scanner.sharp_matrix_v2 import (
    EXPERIMENT_RULE_VERSION,
    PHASE11K_MIN_SAMPLE_PER_GROUP,
)

BOOTSTRAP_SEED = 20261228
DEFAULT_BOOTSTRAP_RESAMPLES = 1000
OUTCOMES = ("LOSS", "HALF_LOSS", "PUSH", "HALF_WIN", "WIN")


def _load_env() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    for path in (repo_root / ".env", repo_root / ".env.local"):
        if path.is_file():
            load_dotenv(path, override=False)


# ---------------------------------------------------------------------------
# Exact 5-Outcome Settlement & Push-Adjusted / Naive CLV
# ---------------------------------------------------------------------------

def settle_signal_outcome(
    home_goals: int,
    away_goals: int,
    market: str,
    line: Optional[float],
    selection: str,
    odds: float | str | Decimal,
) -> Tuple[str, Decimal]:
    """
    Exact 5-outcome settlement and 1-Unit net PnL across ALL `.0`, `.25`, `.5`, `.75`
    Asian Handicap & Asian Totals lines (including extended OU lines > 4.5), BTTS, and ML.
    Delegates to `pipelines.scanner.pricing.status` on all canonical lines for 100% parity.
    """
    if any(type(n) is not int or n < 0 for n in (home_goals, away_goals)):
        raise ValueError("Goals must be non-negative integers")
    mkt = str(market).strip().upper()
    sel = str(selection).strip().upper()
    if mkt not in SIDES or sel not in SIDES[mkt]:
        raise ValueError(f"Unsupported market/selection: {market}/{selection}")

    if mkt == "OU" and line is not None:
        q = float(line) * 4.0
        if not isfinite(q) or abs(q - round(q)) > 1e-9 or round(q) < 2:
            raise ValueError(f"Invalid OU line: {line}")
        qi = int(round(q))
        if qi <= 18:
            res = pricing_status(home_goals, away_goals, mkt, float(line), sel)
        else:
            # Extended alternate OU lines (> 4.5) use the exact same 5-outcome split algebra
            d = (4 * (home_goals + away_goals) - qi) * (1 if sel == "OVER" else -1)
            offset = abs(qi) % 2
            sign = lambda x: int(x > 0) - int(x < 0)
            res = OUTCOMES[2 + sign(d - offset) + sign(d + offset)]
    else:
        res = pricing_status(home_goals, away_goals, mkt, None if line is None else float(line), sel)

    return res, pricing_pnl(res, odds)


def compute_clv_metrics(
    best_soft_odds: float,
    closing_sharp_fair_odds: float,
    active_stake_r: float = 1.0,
) -> Tuple[float, float]:
    """Return `(push_adjusted_clv_pct, naive_clv_pct)` rounded to 4 decimal places."""
    if not (isfinite(best_soft_odds) and best_soft_odds > 1.0):
        raise ValueError("Invalid best_soft_odds")
    if not (isfinite(closing_sharp_fair_odds) and closing_sharp_fair_odds > 1.0):
        raise ValueError("Invalid closing_sharp_fair_odds")
    if not (isfinite(active_stake_r) and 0.0 < active_stake_r <= 1.0 + 1e-12):
        raise ValueError("Invalid active_stake_r")
    naive_clv = 100.0 * (float(best_soft_odds) / float(closing_sharp_fair_odds) - 1.0)
    push_adj_clv = float(active_stake_r) * naive_clv
    return round(push_adj_clv, 4), round(naive_clv, 4)


# ---------------------------------------------------------------------------
# Zero-Credit Closing Fair Price Resolvers (Strict Pinnacle Only)
# ---------------------------------------------------------------------------

def extract_strict_pinnacle_close_from_historical(
    hist_payload: Mapping[str, Any],
    market: str,
    line: Optional[float],
    selection: str,
    kickoff_utc: datetime,
) -> Tuple[Optional[float], Optional[datetime]]:
    """
    Extract last active pre-kickoff STRICT `pinnacle` closing fair odds & timestamp
    from OddsPapi `GET /v4/historical-odds` (`cost = 0`).
    Strictly forbids `pinnacle+30` fallback. Supports ML, BTTS, all 17 OU lines, all 49 AH lines.
    """
    mkt = str(market).strip().upper()
    sel = str(selection).strip().upper()
    if mkt not in SIDES or sel not in SIDES[mkt]:
        return None, None

    if mkt == "AH" and line is not None:
        base_line = round(-float(line) if sel == "AWAY" else float(line), 2)
    elif line is not None:
        base_line = round(float(line), 2)
    else:
        base_line = None

    mid = MARKET_ID_LOOKUP.get((mkt, base_line))
    if mid is None:
        return None, None

    bms = hist_payload.get("bookmakers") or hist_payload.get("bookmakerOdds") or {}
    bm_board = bms.get("pinnacle")  # Strict pinnacle ONLY — never pinnacle+30
    if not isinstance(bm_board, dict):
        return None, None

    m_data = (bm_board.get("markets") or {}).get(str(mid))
    if not isinstance(m_data, dict):
        return None, None

    sides = SIDES[mkt]
    closing_prices: List[float] = []
    tick_times: List[datetime] = []
    ko_utc = kickoff_utc.replace(tzinfo=timezone.utc) if kickoff_utc.tzinfo is None else kickoff_utc.astimezone(timezone.utc)

    for idx in range(len(sides)):
        oid = str(mid + idx)
        ticks = (m_data.get("outcomes") or {}).get(oid, {}).get("players", {}).get("0")
        if not isinstance(ticks, list):
            return None, None
        best_tick: Optional[Tuple[datetime, float]] = None
        for tk in ticks:
            if not isinstance(tk, dict) or tk.get("active") is not True:
                continue
            try:
                ts = timestamp(tk["createdAt"])
                pr = float(tk["price"])
            except (KeyError, ValueError, TypeError):
                continue
            if ts < ko_utc and isfinite(pr) and pr > 1.0:
                if best_tick is None or ts > best_tick[0]:
                    best_tick = (ts, pr)
        if best_tick is None:
            return None, None
        tick_times.append(best_tick[0])
        closing_prices.append(best_tick[1])

    try:
        fair_probs = devig_market(mkt, closing_prices)
    except ValueError:
        return None, None
    fair_prob = float(fair_probs[sides.index(sel)])
    if not (0.0 < fair_prob < 1.0):
        return None, None
    return round(1.0 / fair_prob, 6), max(tick_times)


def resolve_closing_from_shadow_ev_candidates(
    conn,
    signal: Mapping[str, Any],
) -> Tuple[Optional[float], Optional[str], Optional[datetime]]:
    """0-API DB lookup: latest pre-kickoff strict `pinnacle` fair odds in `salmo_shadow_ev_candidates`."""
    row = conn.execute(
        """
        SELECT sharp_fair_odds::float, observed_at
        FROM public.salmo_shadow_ev_candidates
        WHERE fixture_key = %s
          AND market = %s
          AND selection = %s
          AND line_key = %s
          AND sharp_source = 'pinnacle'
          AND observed_at < kickoff_utc
        ORDER BY observed_at DESC
        LIMIT 1
        """,
        (signal["fixture_key"], signal["market"], signal["selection"], signal["line_key"]),
    ).fetchone()
    if not row or row[0] is None or not isfinite(float(row[0])) or float(row[0]) <= 1.0:
        return None, None, None
    return round(float(row[0]), 6), "shadow_ev_last_pinnacle", row[1]


def resolve_closing_from_archive(
    conn,
    signal: Mapping[str, Any],
    matcher: Optional[TeamMatcher] = None,
) -> Tuple[Optional[float], Optional[str], Optional[datetime]]:
    """0-API DB lookup: `archive.matches_canonical` Pinnacle closing odds (ML, OU 2.5, matching AH)."""
    ko = signal["kickoff_utc"]
    ko_utc = ko.replace(tzinfo=timezone.utc) if ko.tzinfo is None else ko.astimezone(timezone.utc)
    rows = conn.execute(
        """
        SELECT home_team_name, away_team_name,
               pin_close_h::float, pin_close_d::float, pin_close_a::float,
               pin_close_over25::float, pin_close_under25::float,
               ah_line_close::float, pin_close_ah_home::float, pin_close_ah_away::float
        FROM archive.matches_canonical
        WHERE league_code = %s
          AND match_date BETWEEN (%s::date - 1) AND (%s::date + 1)
          AND (kickoff_utc IS NULL OR kickoff_utc BETWEEN %s - interval '4 hours' AND %s + interval '4 hours')
        """,
        (signal["league_code"], ko_utc, ko_utc, ko_utc, ko_utc),
    ).fetchall()
    matches = [
        r for r in rows
        if teams_match(str(r[0] or ""), str(r[1] or ""), signal["home_team"], signal["away_team"], signal["league_code"], matcher)
    ]
    if len(matches) != 1:
        return None, None, None
    _, _, ph, pd, pa, pov, pun, ahl, pahh, paha = matches[0]
    mkt = signal["market"]
    sel = signal["selection"]
    line = signal.get("line")

    try:
        if mkt == "ML" and all(v is not None and isfinite(v) and v > 1.0 for v in (ph, pd, pa)):
            p = devig_market("ML", [ph, pd, pa])[SIDES["ML"].index(sel)]
            return round(1.0 / p, 6), "archive_pinnacle_close", ko_utc
        if mkt == "OU" and line is not None and abs(float(line) - 2.5) < 1e-6:
            if all(v is not None and isfinite(v) and v > 1.0 for v in (pov, pun)):
                p = devig_market("OU", [pov, pun])[SIDES["OU"].index(sel)]
                return round(1.0 / p, 6), "archive_pinnacle_close", ko_utc
        if mkt == "AH" and line is not None and ahl is not None:
            expected_home_line = -float(line) if sel == "AWAY" else float(line)
            if abs(float(ahl) - expected_home_line) < 1e-6 and all(
                v is not None and isfinite(v) and v > 1.0 for v in (pahh, paha)
            ):
                p = devig_market("AH", [pahh, paha])[SIDES["AH"].index(sel)]
                return round(1.0 / p, 6), "archive_pinnacle_close", ko_utc
    except ValueError:
        return None, None, None
    return None, None, None


def resolve_score_zero_credit(
    conn,
    signal: Mapping[str, Any],
    matcher: Optional[TeamMatcher] = None,
) -> Optional[Tuple[int, int]]:
    """0-API FT goal lookup via `archive.matches_canonical`, falling back to settled `salmo_picks_ledger`."""
    ko = signal["kickoff_utc"]
    ko_utc = ko.replace(tzinfo=timezone.utc) if ko.tzinfo is None else ko.astimezone(timezone.utc)
    res = archive_result(conn, signal["league_code"], ko_utc, signal["home_team"], signal["away_team"], matcher=matcher)
    if res is not None and res[0] == "FT" and res[1] is not None and res[2] is not None:
        return int(res[1]), int(res[2])

    # Fallback: read-only check for an already-settled pick on the exact same fixture_key
    row = conn.execute(
        """
        SELECT final_home_goals, final_away_goals
        FROM public.salmo_picks_ledger
        WHERE fixture_key = %s
          AND final_home_goals IS NOT NULL
          AND final_away_goals IS NOT NULL
        ORDER BY settled_at DESC NULLS LAST
        LIMIT 1
        """,
        (signal["fixture_key"],),
    ).fetchone()
    if row and row[0] is not None and row[1] is not None:
        return int(row[0]), int(row[1])
    return None


# ---------------------------------------------------------------------------
# Fixture-Clustered Bootstrap 95% CI & Structured CLV/ROI Report
# ---------------------------------------------------------------------------

def _fixture_clustered_ci95(
    fixture_means: Sequence[float],
    fixture_weights: Sequence[float],
    *,
    resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> Tuple[Optional[float], Optional[float]]:
    n_fx = len(fixture_means)
    if n_fx < 2:
        return None, None
    means = np.asarray(fixture_means, dtype=np.float64)
    weights = np.asarray(fixture_weights, dtype=np.float64)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_fx, size=(resamples, n_fx))
    w_sum = np.sum(weights[idx], axis=1)
    boot = np.sum(means[idx] * weights[idx], axis=1) / np.maximum(w_sum, 1e-12)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return round(float(lo), 4), round(float(hi), 4)


def _summarize_group(
    rows: Sequence[Mapping[str, Any]],
    *,
    min_sample: int = PHASE11K_MIN_SAMPLE_PER_GROUP,
    resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
) -> Dict[str, Any]:
    n_total = len(rows)
    settled = [r for r in rows if r.get("settled_result") in ("WIN", "HALF_WIN", "PUSH", "HALF_LOSS", "LOSS")]
    with_clv = [r for r in rows if r.get("clv_pct") is not None and isfinite(float(r["clv_pct"]))]
    unique_fixtures = len({r["fixture_key"] for r in rows})

    outcome_counts = Counter(r.get("settled_result") for r in settled)

    mean_clv: Optional[float] = None
    mean_naive_clv: Optional[float] = None
    clv_ci_lo: Optional[float] = None
    clv_ci_hi: Optional[float] = None
    if with_clv:
        clv_vals = [float(r["clv_pct"]) for r in with_clv]
        mean_clv = round(float(np.mean(clv_vals)), 4)
        naive_vals = [
            float(r["naive_clv_pct"])
            for r in with_clv
            if r.get("naive_clv_pct") is not None and isfinite(float(r["naive_clv_pct"]))
        ]
        mean_naive_clv = round(float(np.mean(naive_vals)), 4) if naive_vals else None

        by_fx_clv: Dict[str, List[float]] = defaultdict(list)
        for r in with_clv:
            by_fx_clv[str(r["fixture_key"])].append(float(r["clv_pct"]))
        fx_means = [float(np.mean(v)) for v in by_fx_clv.values()]
        fx_weights = [float(len(v)) for v in by_fx_clv.values()]
        clv_ci_lo, clv_ci_hi = _fixture_clustered_ci95(fx_means, fx_weights, resamples=resamples)

    total_pnl: Optional[float] = None
    roi_pct: Optional[float] = None
    roi_ci_lo: Optional[float] = None
    roi_ci_hi: Optional[float] = None
    if settled:
        pnl_vals = [float(r["pnl_units"]) for r in settled if r.get("pnl_units") is not None]
        if pnl_vals:
            total_pnl = round(float(np.sum(pnl_vals)), 4)
            roi_pct = round(100.0 * float(np.mean(pnl_vals)), 4)
            by_fx_pnl: Dict[str, List[float]] = defaultdict(list)
            for r in settled:
                if r.get("pnl_units") is not None:
                    by_fx_pnl[str(r["fixture_key"])].append(100.0 * float(r["pnl_units"]))
            fx_means_p = [float(np.mean(v)) for v in by_fx_pnl.values()]
            fx_weights_p = [float(len(v)) for v in by_fx_pnl.values()]
            roi_ci_lo, roi_ci_hi = _fixture_clustered_ci95(fx_means_p, fx_weights_p, resamples=resamples)

    n_settled = len(settled)
    n_with_clv = len(with_clv)
    unique_fixtures_settled = len({r["fixture_key"] for r in settled})
    unique_fixtures_with_clv = len({r["fixture_key"] for r in with_clv})
    ready = n_with_clv >= min_sample and n_settled >= min_sample
    sample_status = "READY" if ready else "BUILDING_SAMPLE"
    if not ready:
        verdict = "NOT_READY_SAMPLE_LT_100"
    elif clv_ci_lo is not None and clv_ci_lo > 0.0:
        verdict = "PROMOTE_CANDIDATE"
    else:
        verdict = "KILL_OR_HOLD"

    return {
        "n_total": n_total,
        "n_settled": n_settled,
        "n_with_clv": n_with_clv,
        "unique_fixtures": unique_fixtures,
        "unique_fixtures_settled": unique_fixtures_settled,
        "unique_fixtures_with_clv": unique_fixtures_with_clv,
        "sample_status": sample_status,
        "samples_remaining": max(0, min_sample - min(n_settled, n_with_clv)),
        "promotion_verdict": verdict,
        "mean_clv_pct": mean_clv,
        "clv_ci95_low": clv_ci_lo,
        "clv_ci95_high": clv_ci_hi,
        "mean_naive_clv_pct": mean_naive_clv,
        "total_pnl_units": total_pnl,
        "roi_pct": roi_pct,
        "roi_ci95_low": roi_ci_lo,
        "roi_ci95_high": roi_ci_hi,
        "outcomes": {
            "WIN": int(outcome_counts.get("WIN", 0)),
            "HALF_WIN": int(outcome_counts.get("HALF_WIN", 0)),
            "PUSH": int(outcome_counts.get("PUSH", 0)),
            "HALF_LOSS": int(outcome_counts.get("HALF_LOSS", 0)),
            "LOSS": int(outcome_counts.get("LOSS", 0)),
        },
    }


def build_clv_report(
    rows: Sequence[Mapping[str, Any]],
    *,
    rule_version: str = EXPERIMENT_RULE_VERSION,
    activation_utc: Optional[datetime] = None,
    min_sample: int = PHASE11K_MIN_SAMPLE_PER_GROUP,
    resamples: int = DEFAULT_BOOTSTRAP_RESAMPLES,
) -> Dict[str, Any]:
    """
    Generate structured CLV & ROI report split by `market x pricing_type x is_outlier`.
    Enforces locked `experiment_rule_version` and forward-only `activation_utc` filter,
    marking any group with `< min_sample` (default 100) as `BUILDING_SAMPLE`.
    """
    eligible: List[Mapping[str, Any]] = []
    for r in rows:
        if r.get("experiment_rule_version") != rule_version:
            continue
        if activation_utc is not None:
            obs = r.get("observed_at")
            if not isinstance(obs, datetime):
                continue
            obs_utc = obs.replace(tzinfo=timezone.utc) if obs.tzinfo is None else obs.astimezone(timezone.utc)
            act_utc = activation_utc.replace(tzinfo=timezone.utc) if activation_utc.tzinfo is None else activation_utc.astimezone(timezone.utc)
            if obs_utc < act_utc:
                continue
        eligible.append(r)

    by_cell: Dict[Tuple[str, str, bool], List[Mapping[str, Any]]] = defaultdict(list)
    by_type_outlier: Dict[Tuple[str, bool], List[Mapping[str, Any]]] = defaultdict(list)
    for r in eligible:
        mkt = str(r["market"])
        ptype = str(r["pricing_type"])
        outlier = bool(r["is_outlier"])
        by_cell[(mkt, ptype, outlier)].append(r)
        by_type_outlier[(ptype, outlier)].append(r)

    groups_market_type_outlier: Dict[str, Dict[str, Any]] = {}
    for (mkt, ptype, outlier), group_rows in sorted(by_cell.items()):
        key = f"{mkt}|{ptype}|outlier={str(outlier).lower()}"
        groups_market_type_outlier[key] = {
            "market": mkt,
            "pricing_type": ptype,
            "is_outlier": outlier,
            **_summarize_group(group_rows, min_sample=min_sample, resamples=resamples),
        }

    groups_type_outlier: Dict[str, Dict[str, Any]] = {}
    for (ptype, outlier), group_rows in sorted(by_type_outlier.items()):
        key = f"{ptype}|outlier={str(outlier).lower()}"
        groups_type_outlier[key] = {
            "pricing_type": ptype,
            "is_outlier": outlier,
            **_summarize_group(group_rows, min_sample=min_sample, resamples=resamples),
        }

    ah_clean = [r for r in eligible if str(r.get("market")) == "AH" and not bool(r.get("is_outlier"))]
    ah_summary = _summarize_group(ah_clean, min_sample=min_sample, resamples=resamples)
    ah_fx_ready = min(ah_summary["unique_fixtures_settled"], ah_summary["unique_fixtures_with_clv"])
    ah_clv_ok = (
        ah_summary["mean_clv_pct"] is not None
        and ah_summary["mean_clv_pct"] >= 1.5
        and ah_summary["clv_ci95_low"] is not None
        and ah_summary["clv_ci95_low"] > 0.0
    )
    pilot_gate_passed = ah_fx_ready >= 100 and ah_clv_ok
    full_gate_passed = ah_fx_ready >= 200 and ah_clv_ok
    if full_gate_passed:
        ah_gate_status = "FULL_GATE_PASSED_MANUAL_REVIEW"
    elif pilot_gate_passed:
        ah_gate_status = "PILOT_GATE_PASSED_MANUAL_REVIEW"
    elif ah_fx_ready < min_sample:
        ah_gate_status = "BUILDING_SAMPLE"
    else:
        ah_gate_status = "HOLD_OR_FAIL"

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "experiment_rule_version": rule_version,
        "activation_utc": activation_utc.isoformat() if activation_utc else None,
        "min_sample_per_group": min_sample,
        "total_signals_matched": len(eligible),
        "overall": _summarize_group(eligible, min_sample=min_sample, resamples=resamples),
        "by_pricing_type_x_outlier": groups_type_outlier,
        "by_market_x_pricing_type_x_outlier": groups_market_type_outlier,
        "ah_shadow_gate": {
            "benchmark_source": "PIN",
            "blended": False,
            "auto_promote_public": False,
            "thresholds": {
                "pilot_min_unique_fixtures": 100,
                "full_min_unique_fixtures": 200,
                "min_mean_clv_pct": 1.5,
                "min_ci95_lower_pct": 0.0,
            },
            "pilot_gate_passed": pilot_gate_passed,
            "full_gate_passed": full_gate_passed,
            "gate_status": ah_gate_status,
            **ah_summary,
        },
    }


# ---------------------------------------------------------------------------
# End-to-End Settlement Runner (0 Paid API Credits, Read-Only by Default)
# ---------------------------------------------------------------------------

def settle_shadow_matrix_signals(
    conn,
    *,
    apply: bool = False,
    use_historical_odds: bool = False,
    oddspapi_key: Optional[str] = None,
    req_fn: Callable = request,
    sleep_fn: Callable[[float], None] = time.sleep,
    now_utc: Optional[datetime] = None,
    matcher: Optional[TeamMatcher] = None,
) -> Dict[str, int]:
    """
    Settle completed `salmo_shadow_matrix_signals` rows using 0 paid API credits.
    Defaults to read-only dry-run unless `apply=True`.
    """
    now = now_utc or datetime.now(timezone.utc)
    if not apply:
        conn.execute("SET TRANSACTION READ ONLY")

    cols = (
        "signal_id", "observed_at", "fixture_key", "league_code", "home_team", "away_team",
        "kickoff_utc", "provider", "market", "selection", "line", "line_key",
        "best_soft_odds", "active_stake_r",
    )
    rows = conn.execute(
        f"""
        SELECT {', '.join(cols)}
        FROM public.salmo_shadow_matrix_signals
        WHERE settled_at IS NULL
          AND kickoff_utc < %s::timestamptz - INTERVAL '130 minutes'
        ORDER BY kickoff_utc, signal_id
        """,
        (now,),
    ).fetchall()

    stats: Counter = Counter()
    stats["eligible"] = len(rows)
    if not rows:
        return dict(stats)

    if matcher is None:
        try:
            matcher = TeamMatcher.from_database(conn)
        except Exception:
            matcher = TeamMatcher()

    run_id = uuid4()
    hist_cache: Dict[str, Optional[dict]] = {}

    for raw in rows:
        sig = dict(zip(cols, raw))
        score = resolve_score_zero_credit(conn, sig, matcher=matcher)
        if score is None:
            stats["unresolved_score"] += 1
            continue
        hg, ag = score
        line_f = None if sig["line"] is None else float(sig["line"])
        result_str, pnl_u = settle_signal_outcome(
            hg, ag, sig["market"], line_f, sig["selection"], sig["best_soft_odds"]
        )

        # 0-credit closing fair odds cascade
        closing_fair: Optional[float] = None
        closing_source: Optional[str] = None
        closing_at: Optional[datetime] = None

        fkey = str(sig["fixture_key"])
        if use_historical_odds and oddspapi_key and fkey.startswith("oddspapi:"):
            fid = fkey.split(":", 1)[1]
            if fid not in hist_cache:
                try:
                    payload, _ = req_fn(
                        conn,
                        "oddspapi",
                        "/historical-odds",
                        run_id,
                        200,
                        {"fixtureId": fid, "bookmakers": "pinnacle"},
                        oddspapi_key,
                    )
                    hist_cache[fid] = payload if isinstance(payload, dict) else None
                    stats["historical_odds_zero_cost_calls"] += 1
                except RuntimeError:
                    hist_cache[fid] = None
                sleep_fn(CLV_SLEEP_SECONDS)
            if hist_cache.get(fid):
                c_fair, c_ts = extract_strict_pinnacle_close_from_historical(
                    hist_cache[fid], sig["market"], line_f, sig["selection"], sig["kickoff_utc"]
                )
                if c_fair is not None:
                    closing_fair, closing_source, closing_at = c_fair, "oddspapi_historical_pinnacle", c_ts

        if closing_fair is None:
            closing_fair, closing_source, closing_at = resolve_closing_from_shadow_ev_candidates(conn, sig)

        if closing_fair is None:
            closing_fair, closing_source, closing_at = resolve_closing_from_archive(conn, sig, matcher=matcher)

        clv_pct: Optional[float] = None
        naive_clv_pct: Optional[float] = None
        if closing_fair is not None:
            clv_pct, naive_clv_pct = compute_clv_metrics(
                float(sig["best_soft_odds"]), closing_fair, float(sig["active_stake_r"])
            )
            stats[f"clv_{closing_source}"] += 1
        else:
            stats["missing_closing_price"] += 1

        if not apply:
            stats["would_settle"] += 1
            continue

        params = {
            "signal_id": sig["signal_id"],
            "closing_sharp_fair_odds": closing_fair,
            "closing_source": closing_source,
            "closing_captured_at": closing_at,
            "clv_pct": clv_pct,
            "naive_clv_pct": naive_clv_pct,
            "final_home_goals": hg,
            "final_away_goals": ag,
            "settled_result": result_str,
            "pnl_units": pnl_u,
            "settled_at": now,
        }
        ok = savepoint_write(
            conn,
            lambda p=params: conn.execute(
                """
                UPDATE public.salmo_shadow_matrix_signals
                SET closing_sharp_fair_odds = %(closing_sharp_fair_odds)s,
                    closing_source = %(closing_source)s,
                    closing_captured_at = %(closing_captured_at)s,
                    clv_pct = %(clv_pct)s,
                    naive_clv_pct = %(naive_clv_pct)s,
                    final_home_goals = %(final_home_goals)s,
                    final_away_goals = %(final_away_goals)s,
                    settled_result = %(settled_result)s,
                    pnl_units = %(pnl_units)s,
                    settled_at = %(settled_at)s
                WHERE signal_id = %(signal_id)s AND settled_at IS NULL
                """,
                p,
            ),
        )
        stats["settled" if ok else "write_failed"] += 1

    if apply:
        conn.commit()
    return dict(stats)


def fetch_signals_for_report(conn, *, rule_version: str = EXPERIMENT_RULE_VERSION) -> List[Dict[str, Any]]:
    cols = (
        "signal_id", "observed_at", "fixture_key", "league_code", "market", "selection",
        "line", "experiment_rule_version", "pricing_type", "is_outlier",
        "best_soft_odds", "active_stake_r", "true_ev_pct",
        "closing_sharp_fair_odds", "closing_source", "clv_pct", "naive_clv_pct",
        "settled_result", "pnl_units", "settled_at",
    )
    rows = conn.execute(
        f"""
        SELECT {', '.join(cols)}
        FROM public.salmo_shadow_matrix_signals
        WHERE experiment_rule_version = %s
        ORDER BY observed_at, signal_id
        """,
        (rule_version,),
    ).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Phase 11K zero-credit shadow matrix settlement & CLV reporter")
    parser.add_argument("--apply", action="store_true", help="Write settlements to salmo_shadow_matrix_signals (default dry-run)")
    parser.add_argument("--use-historical-odds", action="store_true", help="Enable 0-quota OddsPapi /v4/historical-odds lookup")
    parser.add_argument("--rule-version", default=EXPERIMENT_RULE_VERSION, help="Locked experiment_rule_version filter")
    parser.add_argument("--activation-utc", default=None, help="Optional ISO-8601 UTC forward activation cutoff")
    parser.add_argument("--report-only", action="store_true", help="Skip settlement pass and only print CLV/ROI report")
    args = parser.parse_args(argv)

    _load_env()
    act_dt = timestamp(args.activation_utc) if args.activation_utc else None
    op_key: Optional[str] = None
    if args.use_historical_odds:
        try:
            op_key = odds_key()
        except RuntimeError:
            op_key = None

    with get_connection() as conn:
        settle_stats: Dict[str, int] = {}
        if not args.report_only:
            settle_stats = settle_shadow_matrix_signals(
                conn,
                apply=args.apply,
                use_historical_odds=args.use_historical_odds,
                oddspapi_key=op_key,
            )
            if not args.apply:
                conn.rollback()
        conn.execute("SET TRANSACTION READ ONLY")
        signals = fetch_signals_for_report(conn, rule_version=args.rule_version)
        report = build_clv_report(signals, rule_version=args.rule_version, activation_utc=act_dt)

    print(json.dumps({"settlement": settle_stats, "report": report}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
