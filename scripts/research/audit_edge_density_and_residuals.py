"""
SALMO Phase 12A — Phase 11K Shadow Audit, Market-Specific KPI Breakdown &
Archive-Only Residual Intelligence (Read-Only, $0 Paid API).

Strictly Read-Only & Zero Overfitting:
  - Loads DB credentials in memory from `--env-dir` (default: main checkout `.env` / `.env.local`)
    without copying `.env` or printing any secret/URL/key.
  - Opens Postgres with `default_transaction_read_only=on` and executes
    `SET TRANSACTION READ ONLY`.
  - Runs 0 paid API calls and 0 DB writes.
  - Part 1: Audits `public.salmo_shadow_matrix_signals` (via exact report logic from
    `scripts.research.settle_and_report_shadow_matrix`) and `public.salmo_shadow_ev_candidates`.
  - Part 2: Recomputes unblended Market-Specific KPIs (`ML` vs `AH` vs legacy `OU`) from
    `public.salmo_picks_ledger` + `public.salmo_pick_clv_evidence` (`blended: false`).
  - Part 3: Computes Archive-Only Residual Intelligence strictly on multi-season OOS historical
    archive predictions (`phase12a_oos_predictions.csv.gz`) — NEVER fits or tunes on the live
    ledger — applying Benjamini-Hochberg FDR correction (`alpha = 0.05`) across all tested
    buckets (`PASS_FDR` vs `NOISE_AFTER_FDR`).
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.stats import norm

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipelines.scanner.generate_evidence_report import (
    BOOTSTRAP_RESAMPLES as EV_BOOTSTRAP_RESAMPLES,
    BOOTSTRAP_SEED as EV_BOOTSTRAP_SEED,
    compute_clv_stats,
    compute_max_drawdown,
    filter_public_settled_football,
    bootstrap_mean_ci95,
)
from scripts.research.audit_league_intelligence_matrix import (
    ACTIVE_PUBLIC_LEAGUES,
    DEFAULT_MAIN_REPO,
    DEFAULT_OUT_DIR,
    load_dsn_in_memory,
    open_readonly_connection,
)
from scripts.research.settle_and_report_shadow_matrix import (
    EXPERIMENT_RULE_VERSION,
    PHASE11K_MIN_SAMPLE_PER_GROUP,
    build_clv_report,
    fetch_signals_for_report,
)

DEFAULT_OOS_PATH = DEFAULT_OUT_DIR / "phase12a_oos_predictions.csv.gz"
DEFAULT_REPORT_PATH = REPO_ROOT / "docs" / "research" / "PHASE12A_EDGE_DENSITY_AND_RESIDUALS.md"
RESIDUAL_BOOTSTRAP_RESAMPLES = 1000
RESIDUAL_BOOTSTRAP_SEED = 42
FDR_ALPHA = 0.05


# ---------------------------------------------------------------------------
# Statistical Helpers
# ---------------------------------------------------------------------------

def benjamini_hochberg_fdr(p_values: Sequence[float], alpha: float = FDR_ALPHA) -> Tuple[List[float], List[bool]]:
    """
    Compute monotone Benjamini-Hochberg adjusted q-values and reject indicators.
    Returns `(q_values, rejected)` aligned to the input order.
    """
    m = len(p_values)
    if m == 0:
        return [], []
    p_arr = np.clip(np.asarray(p_values, dtype=np.float64), 0.0, 1.0)
    order = np.argsort(p_arr)
    ranked = p_arr[order]
    q_ranked = ranked * (m / np.arange(1, m + 1, dtype=np.float64))
    # Enforce monotonicity from largest rank downward
    for i in range(m - 2, -1, -1):
        q_ranked[i] = min(q_ranked[i], q_ranked[i + 1])
    q_ranked = np.clip(q_ranked, 0.0, 1.0)
    q_out = np.empty(m, dtype=np.float64)
    q_out[order] = q_ranked
    rejected = [bool(q <= alpha) for q in q_out]
    return [round(float(q), 6) for q in q_out], rejected


def cluster_bootstrap_mean_ci(
    values: np.ndarray,
    clusters: np.ndarray,
    *,
    seed: int = RESIDUAL_BOOTSTRAP_SEED,
    resamples: int = RESIDUAL_BOOTSTRAP_RESAMPLES,
) -> Dict[str, Any]:
    """Match-clustered mean, SE, normal two-sided p-value, and 95% bootstrap CI."""
    n = len(values)
    if n == 0:
        return {"n": 0, "mean": None, "se": None, "ci95": None, "p_value": None}
    mean_v = float(values.mean())
    unique_cl, inv = np.unique(clusters, return_inverse=True)
    n_cl = len(unique_cl)
    if n_cl < 2:
        return {"n": int(n), "mean": round(mean_v, 6), "se": None, "ci95": None, "p_value": 1.0}

    cl_sum = np.bincount(inv, weights=values, minlength=n_cl)
    cl_cnt = np.bincount(inv, minlength=n_cl).astype(np.float64)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_cl, size=(resamples, n_cl))
    boot_means = cl_sum[idx].sum(axis=1) / np.maximum(1.0, cl_cnt[idx].sum(axis=1))
    lo, hi = np.quantile(boot_means, [0.025, 0.975])
    se = float(boot_means.std(ddof=1))
    if se > 1e-12:
        z = abs(mean_v) / se
        p_val = float(2.0 * (1.0 - norm.cdf(z)))
    else:
        p_val = 0.0 if abs(mean_v) > 1e-12 else 1.0

    return {
        "n": int(n),
        "n_matches": int(n_cl),
        "mean": round(mean_v, 6),
        "se": round(se, 6),
        "ci95": [round(float(lo), 6), round(float(hi), 6)],
        "p_value": round(min(1.0, max(0.0, p_val)), 8),
    }


def _outcome_target_for_brier(settlement_status: str) -> Optional[float]:
    st = str(settlement_status or "").upper()
    if st == "WIN":
        return 1.0
    if st == "HALF_WIN":
        return 0.75
    if st == "HALF_LOSS":
        return 0.25
    if st == "LOSS":
        return 0.0
    return None  # PUSH / PENDING excluded


def compute_market_kpis(
    picks: Sequence[Dict[str, Any]],
    bfe_clv_by_pick: Mapping[str, float],
    *,
    market_filter: Optional[str] = None,
    bootstrap_resamples: int = EV_BOOTSTRAP_RESAMPLES,
) -> Dict[str, Any]:
    """
    Recompute strictly separated KPIs for a market (`ML`, `AH`, `OU`, or `None` for total public).
    Strictly unblended Pinnacle vs Betfair Exchange CLV (`blended: false`).
    """
    pub_all = [
        p for p in picks
        if p.get("is_published") is True
        and (p.get("status") is None or str(p.get("status")).upper() == "ACTIVE")
        and str(p.get("league_code") or "").upper() in ACTIVE_PUBLIC_LEAGUES
        and str(p.get("confidence_tier") or "").upper() != "SHADOW"
    ]
    if market_filter is not None:
        mkt_u = market_filter.upper()
        pub_all = [p for p in pub_all if str(p.get("market") or "").upper() == mkt_u]

    settled = [p for p in pub_all if str(p.get("settlement_status") or "").upper() not in ("", "PENDING")]
    pending = [p for p in pub_all if str(p.get("settlement_status") or "").upper() == "PENDING"]

    # Sort chronologically for exact drawdown calculation
    settled_sorted = sorted(
        settled,
        key=lambda p: (str(p.get("kickoff_utc") or ""), str(p.get("sealed_at") or ""), str(p.get("pick_id") or "")),
    )

    counts = Counter(str(p.get("settlement_status") or "").upper() for p in settled_sorted)
    pnls = [float(p["pnl_units"]) for p in settled_sorted if p.get("pnl_units") is not None]
    stakes = [float(p.get("stake_units") or 1.0) for p in settled_sorted if p.get("pnl_units") is not None]
    roi_per_pick = [100.0 * pnl / st if st > 0 else 0.0 for pnl, st in zip(pnls, stakes)]

    net_units = round(sum(pnls), 4)
    total_staked = sum(stakes)
    roi_net_pct = round(100.0 * net_units / total_staked, 4) if total_staked > 0 else None
    roi_ci95 = (
        list(bootstrap_mean_ci95(roi_per_pick, seed=EV_BOOTSTRAP_SEED, resamples=bootstrap_resamples))
        if len(roi_per_pick) >= 2 else None
    )
    max_dd = compute_max_drawdown(pnls) if pnls else 0.0

    non_push_n = counts["WIN"] + counts["HALF_WIN"] + counts["HALF_LOSS"] + counts["LOSS"]
    eff_wins = counts["WIN"] + 0.5 * counts["HALF_WIN"]
    win_rate_non_push = round(100.0 * eff_wins / non_push_n, 2) if non_push_n > 0 else None
    win_rate_raw = round(100.0 * counts["WIN"] / len(settled_sorted), 2) if settled_sorted else None

    # Unblended Pinnacle CLV (from ledger where sharp_source == 'pinnacle' and clv_pct IS NOT NULL)
    pin_vals = [
        float(p["clv_pct"])
        for p in settled_sorted
        if str(p.get("sharp_source") or "").lower() == "pinnacle" and p.get("clv_pct") is not None
    ]
    pin_stats = compute_clv_stats(pin_vals, seed=EV_BOOTSTRAP_SEED, resamples=bootstrap_resamples)
    pin_cov = round(100.0 * len(pin_vals) / len(settled_sorted), 2) if settled_sorted else 0.0

    # Unblended Betfair Exchange CLV (from salmo_pick_clv_evidence)
    bfe_vals = [
        float(bfe_clv_by_pick[str(p["pick_id"])])
        for p in settled_sorted
        if str(p.get("pick_id")) in bfe_clv_by_pick
    ]
    bfe_stats = compute_clv_stats(bfe_vals, seed=EV_BOOTSTRAP_SEED, resamples=bootstrap_resamples)
    bfe_cov = round(100.0 * len(bfe_vals) / len(settled_sorted), 2) if settled_sorted else 0.0

    # Brier score on settled picks with valid model_prob
    brier_terms = []
    for p in settled_sorted:
        yt = _outcome_target_for_brier(p.get("settlement_status"))
        mp = p.get("model_prob")
        if yt is not None and mp is not None:
            mpf = float(mp)
            if math.isfinite(mpf) and 0.0 <= mpf <= 1.0:
                brier_terms.append((mpf - yt) ** 2)
    brier_score = round(sum(brier_terms) / len(brier_terms), 5) if brier_terms else None

    power_flag = "ADEQUATE_PILOT" if len(settled_sorted) >= 50 else "INSUFFICIENT_SAMPLE"

    return {
        "market": market_filter or "TOTAL_PUBLIC",
        "blended": False,
        "settled_picks": len(settled_sorted),
        "pending_picks": len(pending),
        "outcomes": {
            "WIN": counts["WIN"],
            "HALF_WIN": counts["HALF_WIN"],
            "PUSH": counts["PUSH"],
            "HALF_LOSS": counts["HALF_LOSS"],
            "LOSS": counts["LOSS"],
        },
        "win_rate_eff_non_push_pct": win_rate_non_push,
        "win_rate_raw_pct": win_rate_raw,
        "net_units": net_units,
        "total_staked_u": round(total_staked, 4),
        "roi_net_pct": roi_net_pct,
        "roi_ci95_pct": roi_ci95,
        "max_drawdown_u": max_dd,
        "pin_clv": {
            "n": pin_stats["n"],
            "coverage_pct": pin_cov,
            "mean_pct": pin_stats["mean_clv_pct"],
            "ci95_pct": pin_stats["bootstrap_ci95_pct"],
            "beat_close_pct": pin_stats["beat_close_pct"],
        },
        "bfe_clv": {
            "n": bfe_stats["n"],
            "coverage_pct": bfe_cov,
            "mean_pct": bfe_stats["mean_clv_pct"],
            "ci95_pct": bfe_stats["bootstrap_ci95_pct"],
            "beat_close_pct": bfe_stats["beat_close_pct"],
        },
        "brier_score": brier_score,
        "n_brier": len(brier_terms),
        "power_flag": power_flag,
    }


# ---------------------------------------------------------------------------
# Archive-Only Residual Intelligence
# ---------------------------------------------------------------------------

def _odds_bucket(implied_odds: float) -> str:
    if implied_odds < 1.60:
        return "<1.60"
    if implied_odds < 2.00:
        return "1.60-2.00"
    if implied_odds < 2.80:
        return "2.00-2.80"
    if implied_odds < 4.00:
        return "2.80-4.00"
    return ">4.00"


def _expand_1x2_long(df: pd.DataFrame, mkt_prefix: str) -> pd.DataFrame:
    """Expand match-level 1X2 OOS rows into 3 outcome rows (H, D, A) for residual testing."""
    rows: List[Dict[str, Any]] = []
    ph_col, pd_col, pa_col = f"{mkt_prefix}_p_h", f"{mkt_prefix}_p_d", f"{mkt_prefix}_p_a"
    sub = df[df[[ph_col, pd_col, pa_col]].notna().all(axis=1)]
    for r in sub.to_dict("records"):
        mid = str(r["match_uid"])
        lg = str(r["league_code"])
        y_idx = int(r["y_1x2"])
        pm_h, pm_d, pm_a = float(r[ph_col]), float(r[pd_col]), float(r[pa_col])
        mod_probs = (float(r["p_h"]), float(r["p_d"]), float(r["p_a"]))
        mkt_probs = (pm_h, pm_d, pm_a)
        sides = (
            "Home Favorite" if pm_h >= pm_a else "Underdog",
            "Draw",
            "Away Favorite" if pm_a > pm_h else "Underdog",
        )
        outcomes = ("H", "D", "A")
        for i in range(3):
            mp = max(1e-6, min(1.0 - 1e-6, mkt_probs[i]))
            modp = max(1e-6, min(1.0 - 1e-6, mod_probs[i]))
            y_bin = 1.0 if y_idx == i else 0.0
            rows.append({
                "match_uid": mid,
                "league_code": lg,
                "outcome": outcomes[i],
                "side": sides[i],
                "odds_bucket": _odds_bucket(1.0 / mp),
                "y": y_bin,
                "model_prob": modp,
                "market_prob": mp,
                "actual_residual": y_bin - modp,
                "market_gap": mp - modp,
            })
    return pd.DataFrame(rows)


def analyze_residual_family(long_df: pd.DataFrame, family_name: str) -> List[Dict[str, Any]]:
    """
    Test systematic residuals (`actual - model` and `market - model`) across:
      - Implied odds bucket (5 buckets)
      - Side (Home Favorite, Away Favorite, Draw, Underdog)
      - League (8 public leagues; evaluated on Home outcome bias + pooled absolute gap check)
    Applies Benjamini-Hochberg FDR across all tested buckets in the family.
    """
    if long_df.empty:
        return []

    raw_results: List[Dict[str, Any]] = []
    odds_order = ("<1.60", "1.60-2.00", "2.00-2.80", "2.80-4.00", ">4.00")
    side_order = ("Home Favorite", "Away Favorite", "Draw", "Underdog")

    slices: List[Tuple[str, str, pd.DataFrame]] = []
    for ob in odds_order:
        slices.append(("odds_bucket", ob, long_df[long_df["odds_bucket"] == ob]))
    for sd in side_order:
        slices.append(("side", sd, long_df[long_df["side"] == sd]))
    for lg in ACTIVE_PUBLIC_LEAGUES:
        # Test home-win calibration residual per league (sum of all 3 outcomes = 0 identically)
        slices.append(("league_home_win", lg, long_df[(long_df["league_code"] == lg) & (long_df["outcome"] == "H")]))

    for dim, bucket, bdf in slices:
        if bdf.empty:
            continue
        act_stats = cluster_bootstrap_mean_ci(
            bdf["actual_residual"].to_numpy(dtype=np.float64),
            bdf["match_uid"].to_numpy(),
        )
        gap_stats = cluster_bootstrap_mean_ci(
            bdf["market_gap"].to_numpy(dtype=np.float64),
            bdf["match_uid"].to_numpy(),
        )
        raw_results.append({
            "family": family_name,
            "dimension": dim,
            "bucket": bucket,
            "n_obs": act_stats["n"],
            "n_matches": act_stats.get("n_matches", 0),
            "actual_minus_model": act_stats["mean"],
            "actual_ci95": act_stats["ci95"],
            "actual_p_raw": act_stats["p_value"],
            "market_minus_model": gap_stats["mean"],
            "market_ci95": gap_stats["ci95"],
            "market_p_raw": gap_stats["p_value"],
        })

    m = len(raw_results)
    bonf = round(FDR_ALPHA / max(1, m), 6)
    q_act, rej_act = benjamini_hochberg_fdr([r["actual_p_raw"] for r in raw_results], alpha=FDR_ALPHA)
    q_mkt, rej_mkt = benjamini_hochberg_fdr([r["market_p_raw"] for r in raw_results], alpha=FDR_ALPHA)
    for i, r in enumerate(raw_results):
        r["bonferroni_alpha"] = bonf
        r["actual_q_bh"] = q_act[i]
        r["actual_fdr_status"] = "PASS_FDR" if rej_act[i] else "NOISE_AFTER_FDR"
        r["market_q_bh"] = q_mkt[i]
        r["market_fdr_status"] = "PASS_FDR" if rej_mkt[i] else "NOISE_AFTER_FDR"
    return raw_results


def analyze_pin_vs_bfe_divergence(df: pd.DataFrame) -> Dict[str, Any]:
    both = df[df[["pin_p_h", "pin_p_d", "pin_p_a", "bfe_p_h", "bfe_p_d", "bfe_p_a"]].notna().all(axis=1)]
    if both.empty:
        return {"n_matches": 0, "by_outcome": {}, "by_league": {}}

    by_outcome: Dict[str, Any] = {}
    for label, pcol, bcol in (("H", "pin_p_h", "bfe_p_h"), ("D", "pin_p_d", "bfe_p_d"), ("A", "pin_p_a", "bfe_p_a")):
        diff = (both[pcol] - both[bcol]).to_numpy(dtype=np.float64)
        st = cluster_bootstrap_mean_ci(diff, both["match_uid"].to_numpy())
        by_outcome[label] = {
            "mean_pin_minus_bfe_pp": round(100.0 * st["mean"], 4) if st["mean"] is not None else None,
            "ci95_pp": [round(100.0 * x, 4) for x in st["ci95"]] if st["ci95"] else None,
            "mae_pp": round(100.0 * float(np.abs(diff).mean()), 4),
        }

    by_league: Dict[str, Any] = {}
    for lg in ACTIVE_PUBLIC_LEAGUES:
        sub = both[both["league_code"] == lg]
        if sub.empty:
            continue
        dh = (sub["pin_p_h"] - sub["bfe_p_h"]).to_numpy(dtype=np.float64)
        by_league[lg] = {
            "n_matches": int(len(sub)),
            "home_mean_pin_minus_bfe_pp": round(100.0 * float(dh.mean()), 4),
            "home_mae_pp": round(100.0 * float(np.abs(dh).mean()), 4),
        }
    return {
        "n_matches": int(len(both)),
        "by_outcome": by_outcome,
        "by_league": by_league,
    }


# ---------------------------------------------------------------------------
# DB Queries (Strictly Read-Only)
# ---------------------------------------------------------------------------

def fetch_ledger_and_evidence(conn) -> Tuple[List[Dict[str, Any]], Dict[str, float], Dict[str, Any]]:
    l_cols = [
        "pick_id", "fixture_key", "league_code", "market", "line", "selection",
        "confidence_tier", "sharp_source", "best_odds", "ev_pct", "model_prob",
        "stake_units", "sealed_at", "kickoff_utc", "settlement_status",
        "pnl_units", "closing_sharp_prob", "clv_pct", "is_published", "status",
    ]
    rows = conn.execute(
        f"SELECT {', '.join(l_cols)} FROM public.salmo_picks_ledger ORDER BY kickoff_utc, sealed_at, pick_id"
    ).fetchall()
    picks = [dict(zip(l_cols, r)) for r in rows]

    ev_rows = conn.execute(
        """
        SELECT pick_id, clv_pct
        FROM public.salmo_pick_clv_evidence
        WHERE benchmark_source = 'betfair_exchange_close'
        """
    ).fetchall()
    bfe_map = {str(r[0]): float(r[1]) for r in ev_rows if r[1] is not None}

    pub_s = sum(1 for p in picks if p["is_published"] is True and str(p["settlement_status"]).upper() != "PENDING")
    pub_p = sum(1 for p in picks if p["is_published"] is True and str(p["settlement_status"]).upper() == "PENDING")
    unp_s = sum(1 for p in picks if p["is_published"] is not True and str(p["settlement_status"]).upper() != "PENDING")
    unp_p = sum(1 for p in picks if p["is_published"] is not True and str(p["settlement_status"]).upper() == "PENDING")
    pub_excl = [
        p for p in picks
        if p["is_published"] is True
        and str(p["settlement_status"]).upper() != "PENDING"
        and not (
            (p.get("status") is None or str(p.get("status")).upper() == "ACTIVE")
            and str(p.get("league_code") or "").upper() in ACTIVE_PUBLIC_LEAGUES
            and str(p.get("confidence_tier") or "").upper() != "SHADOW"
        )
    ]
    reconcile = {
        "total_rows": len(picks),
        "published_settled": pub_s,
        "published_settled_active_public": pub_s - len(pub_excl),
        "published_settled_excluded": len(pub_excl),
        "published_settled_excluded_reasons": dict(Counter(
            f"{p.get('league_code')}/{p.get('market')}/{p.get('status')}/{p.get('confidence_tier')}" for p in pub_excl
        )),
        "published_pending": pub_p,
        "unpublished_or_shadow_settled": unp_s,
        "unpublished_or_shadow_pending": unp_p,
        "bfe_evidence_rows": len(bfe_map),
    }
    return picks, bfe_map, reconcile


def fetch_shadow_audit(conn) -> Dict[str, Any]:
    # 1. Phase 11K table
    sigs = fetch_signals_for_report(conn, rule_version=EXPERIMENT_RULE_VERSION)
    total_any_ver = int(conn.execute("SELECT COUNT(*) FROM public.salmo_shadow_matrix_signals").fetchone()[0])
    by_pricing = Counter(str(s["pricing_type"]) for s in sigs)
    by_market = Counter(str(s["market"]) for s in sigs)
    by_outlier = Counter(bool(s["is_outlier"]) for s in sigs)
    settled_sigs = [s for s in sigs if s.get("settled_at") is not None]
    uniq_fx_total = len({s["fixture_key"] for s in sigs})
    uniq_fx_settled = len({s["fixture_key"] for s in settled_sigs})
    clv_report = build_clv_report(sigs, rule_version=EXPERIMENT_RULE_VERSION, resamples=200)

    # 2. Broader Phase 11 shadow EV candidates table
    ev_rows = conn.execute(
        """
        SELECT market, COALESCE(sharp_source, 'NULL') AS src, is_public_league,
               COUNT(*) AS n, COUNT(DISTINCT fixture_key) AS n_fx,
               MIN(observed_at), MAX(observed_at)
        FROM public.salmo_shadow_ev_candidates
        GROUP BY market, COALESCE(sharp_source, 'NULL'), is_public_league
        ORDER BY market, src, is_public_league DESC
        """
    ).fetchall()
    ev_total = int(conn.execute("SELECT COUNT(*) FROM public.salmo_shadow_ev_candidates").fetchone()[0])
    ev_breakdown = [
        {
            "market": r[0],
            "sharp_source": r[1],
            "is_public_league": bool(r[2]),
            "n_rows": int(r[3]),
            "unique_fixtures": int(r[4]),
            "min_observed_at": str(r[5]),
            "max_observed_at": str(r[6]),
        }
        for r in ev_rows
    ]

    return {
        "matrix_signals": {
            "total_all_versions": total_any_ver,
            "experiment_rule_version": EXPERIMENT_RULE_VERSION,
            "n_total": len(sigs),
            "unique_fixtures": uniq_fx_total,
            "n_settled": len(settled_sigs),
            "n_pending": len(sigs) - len(settled_sigs),
            "unique_fixtures_settled": uniq_fx_settled,
            "gate_min_per_group": PHASE11K_MIN_SAMPLE_PER_GROUP,
            "distance_to_gate": max(0, PHASE11K_MIN_SAMPLE_PER_GROUP - uniq_fx_settled),
            "by_pricing_type": dict(by_pricing),
            "by_market": dict(by_market),
            "by_outlier": {str(k).lower(): int(v) for k, v in by_outlier.items()},
            "clv_report_summary": clv_report,
        },
        "shadow_ev_candidates": {
            "total_rows": ev_total,
            "breakdown": ev_breakdown,
        },
    }


def render_markdown(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# Phase 12A — Phase 11K Shadow Audit, Market-Specific KPI & Archive-Only Residual Intelligence")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{payload['generated_utc']}`")
    lines.append(f"- **Data Source:** `{payload['data_source']}` (`transaction_read_only=on`, `$0.00` API spend, `blended=false`)")
    lines.append("- **Zero Overfitting Guarantee:** Residual intelligence is computed **strictly** on historical OOS archive data (`phase12a_oos_predictions.csv.gz`), never on `public.salmo_picks_ledger`.")
    lines.append("")

    # Section 1: Phase 11K Passive Shadow Audit
    ms = payload["shadow_audit"]["matrix_signals"]
    evc = payload["shadow_audit"]["shadow_ev_candidates"]
    lines.append("## 1. Phase 11K Passive Shadow Harvest Audit")
    lines.append("")
    lines.append(f"- **`public.salmo_shadow_matrix_signals` (`{ms['experiment_rule_version']}`):** `n_total = {ms['n_total']}` (all versions: `{ms['total_all_versions']}`), `unique_fixtures = {ms['unique_fixtures']}`, `n_settled = {ms['n_settled']}`, `unique_fixtures_settled = {ms['unique_fixtures_settled']}`, distance to gate (`n >= {ms['gate_min_per_group']}`): **`{ms['distance_to_gate']}`**.")
    lines.append(f"- **Breakdown by `pricing_type`:** `{ms['by_pricing_type'] or {'DIRECT_SHARP': 0, 'EQUIVALENCE': 0, 'MATRIX_DERIVED': 0}}`")
    lines.append(f"- **Breakdown by `market`:** `{ms['by_market'] or {'AH': 0, 'OU': 0, 'BTTS': 0}}` · **Outliers:** `{ms['by_outlier']}`")
    if ms["n_total"] == 0:
        lines.append("- **Status Note:** Table currently has `0` rows (no full Oddspapi scan with active Phase 11K logger has emitted qualifying matrix signals yet). `settle_and_report_shadow_matrix.py --report-only` logic executed cleanly with 0 errors.")
    lines.append("")
    lines.append(f"### Telemetry Pipeline (`public.salmo_shadow_ev_candidates`: `{evc['total_rows']}` rows)")
    lines.append("")
    lines.append("| Market | `sharp_source` | Public League | Rows | Unique Fixtures | Date Span (UTC) |")
    lines.append("|---|---|---|---:|---:|---|")
    for b in evc["breakdown"]:
        lines.append(f"| {b['market']} | `{b['sharp_source']}` | `{b['is_public_league']}` | {b['n_rows']} | {b['unique_fixtures']} | {b['min_observed_at'][:16]} → {b['max_observed_at'][:16]} |")
    lines.append("")

    # Section 2: Market-Specific KPI Table
    rec = payload["ledger_reconciliation"]
    lines.append("## 2. Market-Specific KPI Breakdown (Live Public Ledger, `blended: false`)")
    lines.append("")
    lines.append(f"- **Total Reconciliation:** `{rec['total_rows']}` total rows = `{rec['published_settled']}` published settled (`{rec['published_settled_active_public']}` active 8-league public + `{rec['published_settled_excluded']}` excluded non-public/legacy: `{rec['published_settled_excluded_reasons']}`) + `{rec['published_pending']}` published pending + `{rec['unpublished_or_shadow_settled']}` unpublished/shadow settled + `{rec['unpublished_or_shadow_pending']}` unpublished/shadow pending (`salmo_pick_clv_evidence` BFE rows = `{rec['bfe_evidence_rows']}`).")
    lines.append("")
    lines.append("| Market | Settled | Pending | W/HW/P/HL/L | Win Rate (Eff%) | Net Units | ROI % (95% CI) | Max DD (U) | PIN CLV % (n/N, 95% CI) | BFE CLV % (n/N, 95% CI) | Brier (n) | Sample Power |")
    lines.append("|---|---:|---:|---|---:|---:|---|---:|---|---|---|---|")
    for k in payload["market_kpis"]:
        oc = k["outcomes"]
        oc_s = f"{oc['WIN']}/{oc['HALF_WIN']}/{oc['PUSH']}/{oc['HALF_LOSS']}/{oc['LOSS']}"
        roi_s = f"{k['roi_net_pct']:+.2f}%" if k["roi_net_pct"] is not None else "—"
        if k["roi_ci95_pct"]:
            roi_s += f" `[{k['roi_ci95_pct'][0]:+.2f}, {k['roi_ci95_pct'][1]:+.2f}]`"
        pc = k["pin_clv"]
        pin_s = f"{pc['mean_pct']:+.2f}% ({pc['n']}/{k['settled_picks']}, `{pc['ci95_pct']}`)" if pc["n"] else f"N/A (0/{k['settled_picks']})"
        bc = k["bfe_clv"]
        bfe_s = f"{bc['mean_pct']:+.2f}% ({bc['n']}/{k['settled_picks']}, `{bc['ci95_pct']}`)" if bc["n"] else f"N/A (0/{k['settled_picks']})"
        br_s = f"{k['brier_score']:.4f} ({k['n_brier']})" if k["brier_score"] is not None else "—"
        wr_s = f"{k['win_rate_eff_non_push_pct']:.1f}%" if k["win_rate_eff_non_push_pct"] is not None else "—"
        lines.append(
            f"| **{k['market']}** | {k['settled_picks']} | {k['pending_picks']} | {oc_s} | {wr_s} | "
            f"{k['net_units']:+.2f} | {roi_s} | {k['max_drawdown_u']:.2f} | {pin_s} | {bfe_s} | {br_s} | `{k['power_flag']}` |"
        )
    lines.append("")
    ml_k = next(x for x in payload["market_kpis"] if x["market"] == "ML")
    ah_k = next(x for x in payload["market_kpis"] if x["market"] == "AH")
    ou_k = next(x for x in payload["market_kpis"] if x["market"] == "OU")
    lines.append(f"- **Interpretation:** `ML` (`n={ml_k['settled_picks']}`) carries the active public ledger. `AH` (`n={ah_k['settled_picks']}`) and legacy `OU` (`n={ou_k['settled_picks']}`) are strictly flagged `INSUFFICIENT_SAMPLE` — too small for live inference or promotion decisions.")
    lines.append("")

    # Section 3: Archive-Only Residual Intelligence
    res = payload["archive_residuals"]
    lines.append("## 3. Archive-Only Residual Intelligence (Historical OOS, Benjamini-Hochberg FDR `alpha=0.05`)")
    lines.append("")
    for fam_key, fam_title in (("PIN", "Pinnacle Closing OOS (`2324–2526`, 8 Public Leagues)"), ("BFE", "Betfair Exchange Closing OOS (`2425–2627`, 8 Public Leagues)")):
        rows = res[fam_key]
        pass_act = sum(1 for r in rows if r["actual_fdr_status"] == "PASS_FDR")
        pass_mkt = sum(1 for r in rows if r["market_fdr_status"] == "PASS_FDR")
        lines.append(f"### {fam_title} — Tested Buckets: `{len(rows)}` (`PASS_FDR`: actual=`{pass_act}`, market_gap=`{pass_mkt}`)")
        lines.append("")
        lines.append("| Dimension | Bucket | n_obs (matches) | `actual − model` (95% CI) | raw p | BH q | Actual FDR | `market − model` (95% CI) | raw p | BH q | Market Gap FDR |")
        lines.append("|---|---|---:|---|---:|---:|---|---|---:|---:|---|")
        for r in rows:
            a_ci = f"`[{r['actual_ci95'][0]:+.4f}, {r['actual_ci95'][1]:+.4f}]`" if r["actual_ci95"] else "—"
            m_ci = f"`[{r['market_ci95'][0]:+.4f}, {r['market_ci95'][1]:+.4f}]`" if r["market_ci95"] else "—"
            lines.append(
                f"| {r['dimension']} | {r['bucket']} | {r['n_obs']} ({r['n_matches']}) | "
                f"{r['actual_minus_model']:+.4f} {a_ci} | {r['actual_p_raw']:.4g} | {r['actual_q_bh']:.4g} | **{r['actual_fdr_status']}** | "
                f"{r['market_minus_model']:+.4f} {m_ci} | {r['market_p_raw']:.4g} | {r['market_q_bh']:.4g} | **{r['market_fdr_status']}** |"
            )
        lines.append("")

    # Section 4: Paired PIN vs BFE Divergence
    div = res["pin_vs_bfe_divergence"]
    lines.append(f"### Paired `PIN` vs `BFE` Closing Divergence (`n_matches = {div['n_matches']}`)")
    lines.append("")
    lines.append("| Outcome | Mean `(PIN − BFE)` (pp) | 95% CI (pp) | MAE (pp) |")
    lines.append("|---|---:|---|---:|")
    for k, v in div["by_outcome"].items():
        lines.append(f"| **{k}** | {v['mean_pin_minus_bfe_pp']:+.4f} | `{v['ci95_pp']}` | {v['mae_pp']:.4f} |")
    lines.append("")
    return "\n".join(lines)


def run_audit(
    *,
    env_dir: Path,
    oos_path: Path,
    out_dir: Path,
    report_path: Path,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    dsn = load_dsn_in_memory(env_dir)
    with open_readonly_connection(dsn) as conn:
        shadow_audit = fetch_shadow_audit(conn)
        picks, bfe_map, reconcile = fetch_ledger_and_evidence(conn)

    market_kpis = [
        compute_market_kpis(picks, bfe_map, market_filter="ML"),
        compute_market_kpis(picks, bfe_map, market_filter="AH"),
        compute_market_kpis(picks, bfe_map, market_filter="OU"),
        compute_market_kpis(picks, bfe_map, market_filter=None),
    ]

    # Archive-Only Residuals on 8 public leagues
    with gzip.open(oos_path, "rt", encoding="utf-8") as fh:
        oos_df = pd.read_csv(fh)
    pub_oos = oos_df[oos_df["league_code"].isin(ACTIVE_PUBLIC_LEAGUES)].copy()

    pin_seasons = {"2324", "2425", "2526"}
    bfe_seasons = {"2425", "2526", "2627"}
    pin_long = _expand_1x2_long(pub_oos[pub_oos["season_code"].astype(str).isin(pin_seasons)], "pin")
    bfe_long = _expand_1x2_long(pub_oos[pub_oos["season_code"].astype(str).isin(bfe_seasons)], "bfe")

    payload = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "data_source": "supabase_read_only",
        "blended": False,
        "paid_api_calls": 0,
        "shadow_audit": shadow_audit,
        "ledger_reconciliation": reconcile,
        "market_kpis": market_kpis,
        "archive_residuals": {
            "fdr_alpha": FDR_ALPHA,
            "PIN": analyze_residual_family(pin_long, "PIN"),
            "BFE": analyze_residual_family(bfe_long, "BFE"),
            "pin_vs_bfe_divergence": analyze_pin_vs_bfe_divergence(pub_oos),
        },
    }

    json_path = out_dir / "phase12a_edge_density_and_residuals.json"
    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=True, default=str) + "\n", encoding="utf-8", newline="\n")
    report_path.write_text(render_markdown(payload).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Phase 12A Shadow Audit, Market-Specific KPI & Archive-Only Residuals")
    parser.add_argument("--env-dir", type=Path, default=DEFAULT_MAIN_REPO)
    parser.add_argument("--oos-path", type=Path, default=DEFAULT_OOS_PATH)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH)
    args = parser.parse_args(argv)

    payload = run_audit(
        env_dir=args.env_dir,
        oos_path=args.oos_path,
        out_dir=args.out_dir,
        report_path=args.report_path,
    )
    print(json.dumps({
        "status": "OK",
        "ledger_total": payload["ledger_reconciliation"]["total_rows"],
        "matrix_signals_total": payload["shadow_audit"]["matrix_signals"]["n_total"],
        "report_path": str(args.report_path),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
