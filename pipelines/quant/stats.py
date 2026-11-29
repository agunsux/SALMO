"""
SALMO / HandicapLab — Statistical Significance, Calibration, CLV & Bankroll Metrics.

Implements:
- Proper scoring rules: Brier Score, Log-Loss, Brier Skill Score (BSS), ECE
- 1,000x Block-Bootstrap resampling by ISO matchweek block (fixed seed determinism)
  returning 95% CIs and one-sided p-values against H0: Yield <= 0 / CLV <= 0
- Flat 1-unit ROI/Yield & Fractional Kelly (0.25x, max 3% cap) equity curve,
  Max Drawdown, Sharpe, and Sortino ratios
- Salmo Sprint 1 Probability Distribution Sanity Assertions
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd


def brier_binary(y_true: np.ndarray, p: np.ndarray) -> float:
    mask = np.isfinite(y_true) & np.isfinite(p)
    if not np.any(mask):
        return float("nan")
    return float(np.mean((p[mask] - y_true[mask]) ** 2))


def log_loss_binary(y_true: np.ndarray, p: np.ndarray, eps: float = 1e-6) -> float:
    mask = np.isfinite(y_true) & np.isfinite(p)
    if not np.any(mask):
        return float("nan")
    pc = np.clip(p[mask], eps, 1.0 - eps)
    yt = y_true[mask]
    return float(-np.mean(yt * np.log(pc) + (1.0 - yt) * np.log(1.0 - pc)))


def brier_multiclass_3way(y_idx: np.ndarray, probs_3: np.ndarray) -> float:
    """3-way Brier score = mean(sum_k (p_k - y_k)^2), standard soccer convention in [0, 2]."""
    mask = np.isfinite(y_idx) & np.all(np.isfinite(probs_3), axis=1)
    if not np.any(mask):
        return float("nan")
    yi = y_idx[mask].astype(int)
    p = probs_3[mask]
    one_hot = np.zeros_like(p)
    one_hot[np.arange(len(yi)), yi] = 1.0
    return float(np.mean(np.sum((p - one_hot) ** 2, axis=1)))


def log_loss_multiclass_3way(y_idx: np.ndarray, probs_3: np.ndarray, eps: float = 1e-6) -> float:
    mask = np.isfinite(y_idx) & np.all(np.isfinite(probs_3), axis=1)
    if not np.any(mask):
        return float("nan")
    yi = y_idx[mask].astype(int)
    p = np.clip(probs_3[mask], eps, 1.0 - eps)
    p = p / np.sum(p, axis=1, keepdims=True)
    return float(-np.mean(np.log(p[np.arange(len(yi)), yi])))


def brier_skill_score(model_brier: float, ref_brier: float) -> float:
    if not (math.isfinite(model_brier) and math.isfinite(ref_brier)) or ref_brier <= 1e-12:
        return float("nan")
    return float(1.0 - (model_brier / ref_brier))


def expected_calibration_error(y_true: np.ndarray, p: np.ndarray, n_bins: int = 10) -> float:
    """Weighted L1 Expected Calibration Error across `n_bins` probability bins."""
    mask = np.isfinite(y_true) & np.isfinite(p)
    if not np.any(mask):
        return float("nan")
    yt = y_true[mask]
    pr = np.clip(p[mask], 0.0, 1.0)
    n = len(yt)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    for b in range(n_bins):
        lo, hi = edges[b], edges[b + 1]
        in_bin = (pr >= lo) & (pr <= hi if b == n_bins - 1 else pr < hi)
        cnt = int(np.sum(in_bin))
        if cnt > 0:
            ece += (cnt / n) * abs(float(np.mean(yt[in_bin])) - float(np.mean(pr[in_bin])))
    return float(ece)


def expected_calibration_error_3way(y_idx: np.ndarray, probs_3: np.ndarray, n_bins: int = 10) -> float:
    """Average class-wise ECE across Home / Draw / Away outcomes."""
    mask = np.isfinite(y_idx) & np.all(np.isfinite(probs_3), axis=1)
    if not np.any(mask):
        return float("nan")
    yi = y_idx[mask].astype(int)
    p = probs_3[mask]
    return float(np.mean([expected_calibration_error((yi == c).astype(float), p[:, c], n_bins) for c in range(3)]))


@dataclass(frozen=True)
class BootstrapResult:
    mean: float
    ci_low: float
    ci_high: float
    p_value_gt_zero: float
    n_obs: int
    n_blocks: int


def block_bootstrap_mean(
    values: np.ndarray,
    block_ids: np.ndarray,
    *,
    n_boot: int = 1000,
    seed: int = 42,
) -> BootstrapResult:
    """
    Deterministic block-bootstrap resampling by matchweek/calendar-week block to
    preserve same-day cross-match correlation.
    Returns 95% CI and one-sided p-value for H0: true mean <= 0.
    """
    mask = np.isfinite(values)
    vals = values[mask]
    blocks = block_ids[mask]
    n = len(vals)
    if n == 0:
        return BootstrapResult(float("nan"), float("nan"), float("nan"), 1.0, 0, 0)

    # Pre-aggregate sums and counts per block for blazing-fast vectorized bootstrap!
    unique_blocks, inv = np.unique(blocks, return_inverse=True)
    n_blocks = len(unique_blocks)
    block_sums = np.bincount(inv, weights=vals, minlength=n_blocks).astype(np.float64)
    block_cnts = np.bincount(inv, minlength=n_blocks).astype(np.float64)

    obs_mean = float(np.sum(block_sums) / np.sum(block_cnts))
    if n_blocks == 1:
        return BootstrapResult(obs_mean, obs_mean, obs_mean, 0.0 if obs_mean > 0 else 1.0, n, 1)

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n_blocks, size=(n_boot, n_blocks))
    boot_sums = np.sum(block_sums[idx], axis=1)
    boot_cnts = np.sum(block_cnts[idx], axis=1)
    boot_means = boot_sums / np.maximum(boot_cnts, 1.0)

    ci_low = float(np.percentile(boot_means, 2.5))
    ci_high = float(np.percentile(boot_means, 97.5))
    # One-sided p-value: fraction of bootstrap replicates <= 0 (with continuity floor)
    p_val = float((np.sum(boot_means <= 0.0) + 1.0) / (n_boot + 1.0))
    return BootstrapResult(
        mean=obs_mean,
        ci_low=ci_low,
        ci_high=ci_high,
        p_value_gt_zero=p_val,
        n_obs=n,
        n_blocks=n_blocks,
    )


def simulate_bankroll(
    pnls_unit: np.ndarray,
    odds: np.ndarray,
    model_ev: np.ndarray,
    block_ids: np.ndarray,
    *,
    kelly_fraction: float = 0.25,
    max_bet_frac: float = 0.03,
) -> Dict[str, float]:
    """
    Simulate both Flat 1-unit equity and Fractional Kelly (0.25x, capped at 3% bankroll).
    Returns flat yield, Kelly growth %, max drawdowns, Sharpe, and Sortino ratios.
    """
    n = len(pnls_unit)
    if n == 0:
        return {
            "flat_yield_pct": 0.0,
            "flat_total_units": 0.0,
            "flat_max_dd_units": 0.0,
            "kelly_final_bankroll": 1.0,
            "kelly_growth_pct": 0.0,
            "kelly_max_dd_pct": 0.0,
            "sharpe_weekly": 0.0,
            "sortino_weekly": 0.0,
        }

    # Flat 1-unit equity curve
    flat_cum = np.cumsum(pnls_unit)
    flat_peak = np.maximum.accumulate(np.concatenate([[0.0], flat_cum]))[1:]
    flat_dd = float(np.max(flat_peak - flat_cum)) if n > 0 else 0.0
    flat_yield = float(np.mean(pnls_unit))

    # Fractional Kelly (0.25x, capped at 3% bankroll)
    bankroll = 1.0
    peak = 1.0
    max_dd_pct = 0.0
    for pnl_u, dec_odds, ev in zip(pnls_unit, odds, model_ev):
        b = max(float(dec_odds) - 1.0, 1e-6)
        full_k = max(0.0, float(ev) / b)
        stake_frac = min(max_bet_frac, kelly_fraction * full_k)
        stake_amt = bankroll * stake_frac
        bankroll = max(1e-6, bankroll + stake_amt * float(pnl_u))
        if bankroll > peak:
            peak = bankroll
        dd = (peak - bankroll) / peak
        if dd > max_dd_pct:
            max_dd_pct = dd

    # Weekly Sharpe & Sortino on flat-unit weekly returns
    uniq_w, inv_w = np.unique(block_ids, return_inverse=True)
    weekly_pnl = np.bincount(inv_w, weights=pnls_unit, minlength=len(uniq_w)).astype(np.float64)
    w_mean = float(np.mean(weekly_pnl))
    w_std = float(np.std(weekly_pnl, ddof=1)) if len(weekly_pnl) > 1 else 0.0
    downside = weekly_pnl[weekly_pnl < 0.0]
    w_down = float(np.sqrt(np.mean(downside ** 2))) if len(downside) > 0 else 0.0

    sharpe = (w_mean / w_std) * math.sqrt(40.0) if w_std > 1e-9 else 0.0
    sortino = (w_mean / w_down) * math.sqrt(40.0) if w_down > 1e-9 else 0.0

    return {
        "flat_yield_pct": round(flat_yield * 100.0, 3),
        "flat_total_units": round(float(np.sum(pnls_unit)), 3),
        "flat_max_dd_units": round(flat_dd, 3),
        "kelly_final_bankroll": round(bankroll, 4),
        "kelly_growth_pct": round((bankroll - 1.0) * 100.0, 2),
        "kelly_max_dd_pct": round(max_dd_pct * 100.0, 2),
        "sharpe_weekly": round(sharpe, 3),
        "sortino_weekly": round(sortino, 3),
    }


def check_distribution_sanity(preds_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Salmo Sprint 1 Distribution Sanity Invariants:
    - Predicted AH home cover prob mean in [0.35, 0.65]
    - Predicted BTTS yes prob mean in [0.40, 0.70]
    - Predicted ML home prob mean <= 0.75 (no collapse to favorite)
    """
    ah_mean = float(preds_df["p_ah_home"].dropna().mean()) if "p_ah_home" in preds_df else float("nan")
    btts_mean = float(preds_df["p_btts_yes"].dropna().mean()) if "p_btts_yes" in preds_df else float("nan")
    ml_h_mean = float(preds_df["p_h"].dropna().mean()) if "p_h" in preds_df else float("nan")
    ou_mean = float(preds_df["p_over25"].dropna().mean()) if "p_over25" in preds_df else float("nan")

    ah_ok = (0.35 <= ah_mean <= 0.65) if math.isfinite(ah_mean) else False
    btts_ok = (0.40 <= btts_mean <= 0.70) if math.isfinite(btts_mean) else False
    ml_ok = (0.25 <= ml_h_mean <= 0.75) if math.isfinite(ml_h_mean) else False

    return {
        "ah_home_mean": round(ah_mean, 4) if math.isfinite(ah_mean) else None,
        "btts_yes_mean": round(btts_mean, 4) if math.isfinite(btts_mean) else None,
        "ml_home_mean": round(ml_h_mean, 4) if math.isfinite(ml_h_mean) else None,
        "ou25_over_mean": round(ou_mean, 4) if math.isfinite(ou_mean) else None,
        "all_invariants_passed": bool(ah_ok and btts_ok and ml_ok),
    }
