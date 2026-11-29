"""
SALMO / HandicapLab — Phase 4 & 5: 6-Layer Value Bet Filter & Walk-Forward Backtest Harness.

Evaluates Model Zoo (M0 SharpOpen/Close, M1 Baseline DC, M2 Enhanced DC-Elo-ProxyXG-Biv,
M3 Hybrid Market Blend, M4 Top-Down Sharp-vs-Soft) across:
  - Split 1: Primary Chronological Holdout (Train 2122-2324 -> Cal/Val 2425 -> OOS 2526-2627)
  - Split 2: Expanding-Window Walk-Forward (OOS 2324, 2425, 2526, 2627 -> 13,000+ matches)

Simultaneously measures:
  1. Probabilistic Accuracy vs Sharp Close: Brier Score, Log-Loss, ECE, BSS
  2. Multi-Venue Execution: Sharp Close, Bet365 (Soft Retail), Market Max (Soft Line-Shopping)
  3. 6-Layer Value Filter: L1 EV sweep, L2 Confidence > 0.65, L3 Same-Line CLV,
     L4 ECE < 0.05, L5 Sample Size >= 200, L6 Odds [1.45, 4.50] + Regime guardrails
  4. 1,000x Block-Bootstrap 95% CIs & one-sided p-values + 0.25x Fractional Kelly
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from pipelines.archive.config import DEFAULT_CACHE_DIR, REPO_ROOT
from pipelines.archive.db import fetch_archive_verification_report, get_connection
from pipelines.archive.transform.devig import compute_ah_profit, settle_asian_handicap
from pipelines.quant.data_loader import load_canonical_dataframe, persist_backtest_run
from pipelines.quant.features import ShotProxyXGModel, build_causal_features
from pipelines.quant.models import (
    BaselineDixonColesModel,
    EnhancedQuantModel,
    HybridMarketBlendModel,
    MarketBaselineModel,
)
from pipelines.quant.stats import (
    block_bootstrap_mean,
    brier_binary,
    brier_multiclass_3way,
    brier_skill_score,
    check_distribution_sanity,
    expected_calibration_error,
    expected_calibration_error_3way,
    log_loss_binary,
    log_loss_multiclass_3way,
    simulate_bankroll,
)

logger = logging.getLogger("salmo.quant")

EV_THRESHOLDS = (0.01, 0.02, 0.03, 0.05, 0.07)
ODDS_MIN = 1.45
ODDS_MAX = 4.50
MAX_EXECUTABLE_EV = 0.15  # FeedOutlierGuard cap: reject stale/palped soft-book outliers > +15% EV
REGIME_EV_SURCHARGE = {
    "EARLY_SEASON": 0.015,
    "MID_SEASON": 0.0,
    "LATE_SEASON": 0.015,
}
MIN_POWERED_SAMPLE = 200


def _iso_week_blocks(dates: Sequence[Any]) -> np.ndarray:
    """Map dates to integer ISO (year*100 + week) blocks for correlated block-bootstrap."""
    out = np.empty(len(dates), dtype=np.int64)
    for i, d in enumerate(dates):
        iso = d.isocalendar()
        out[i] = int(iso[0]) * 100 + int(iso[1])
    return out


def _compute_confidence(
    min_prior_games: float,
    p_model: float,
    p_sharp_open: float,
    regime: str,
) -> float:
    """L2 match-level confidence score in [0, 1] from sample depth, divergence, and regime."""
    sample_factor = min(1.0, max(0.0, float(min_prior_games)) / 15.0)
    if math.isfinite(p_sharp_open):
        div_penalty = max(0.0, 1.0 - 2.5 * abs(float(p_model) - float(p_sharp_open)))
    else:
        div_penalty = 0.75
    regime_factor = {"MID_SEASON": 1.0, "LATE_SEASON": 0.85, "EARLY_SEASON": 0.72}.get(regime, 0.80)
    return 0.45 * sample_factor + 0.35 * div_penalty + 0.20 * regime_factor


def evaluate_probabilistic_metrics(
    df: pd.DataFrame,
    preds_map: Dict[str, pd.DataFrame],
) -> Dict[str, Any]:
    """
    Evaluate Model Zoo proper scoring rules (Brier, Log-Loss, ECE, BSS vs SharpClose)
    across all 4 markets: ML (1X2), AH, OU 2.5, and BTTS.
    """
    y_ml = df["outcome_1x2"].map({"H": 0, "D": 1, "A": 2}).to_numpy(dtype=float)
    y_ou = df["over_25"].astype(float).to_numpy()
    y_btts = df["btts_yes"].astype(float).to_numpy()

    open_ah_lines = (
        pd.to_numeric(df["sharp_open_ah_line"], errors="coerce")
        .fillna(pd.to_numeric(df["ah_line_open"], errors="coerce"))
        .to_numpy(dtype=np.float64)
    )
    close_ah_lines = (
        pd.to_numeric(df["sharp_close_ah_line"], errors="coerce")
        .fillna(pd.to_numeric(df["ah_line_close"], errors="coerce"))
        .to_numpy(dtype=np.float64)
    )
    # Apples-to-apples AH scoring: evaluate all models strictly on same-line matches
    # (where open_ah_line == close_ah_line) so Market_SharpClose is never scored on a mismatched line!
    same_ah_line = (
        np.isfinite(open_ah_lines)
        & np.isfinite(close_ah_lines)
        & (np.abs(open_ah_lines - close_ah_lines) < 1e-6)
    )
    adj_ah = df["goal_diff"].to_numpy(dtype=np.float64) + open_ah_lines
    y_ah = np.where(
        (~same_ah_line) | (np.abs(adj_ah) < 1e-6),
        np.nan,
        (adj_ah > 0).astype(float),
    )

    # Reference SharpClose metrics
    ref_df = preds_map["Market_SharpClose"]
    ref_ml_bs = brier_multiclass_3way(y_ml, ref_df[["p_h", "p_d", "p_a"]].to_numpy())
    ref_ou_bs = brier_binary(y_ou, ref_df["p_over25"].to_numpy())
    ref_bt_bs = brier_binary(y_btts, ref_df["p_btts_yes"].to_numpy())
    ref_ah_bs = brier_binary(y_ah, ref_df["p_ah_home"].to_numpy())

    results: Dict[str, Any] = {}
    for model_name, pdf in preds_map.items():
        # ML
        p_ml = pdf[["p_h", "p_d", "p_a"]].to_numpy(dtype=np.float64)
        ml_bs = brier_multiclass_3way(y_ml, p_ml)
        ml_ll = log_loss_multiclass_3way(y_ml, p_ml)
        ml_ece = expected_calibration_error_3way(y_ml, p_ml)

        # OU 2.5
        p_ou = pdf["p_over25"].to_numpy(dtype=np.float64)
        ou_bs = brier_binary(y_ou, p_ou)
        ou_ll = log_loss_binary(y_ou, p_ou)
        ou_ece = expected_calibration_error(y_ou, p_ou)

        # BTTS
        p_bt = pdf["p_btts_yes"].to_numpy(dtype=np.float64)
        bt_bs = brier_binary(y_btts, p_bt)
        bt_ll = log_loss_binary(y_btts, p_bt)
        bt_ece = expected_calibration_error(y_btts, p_bt)

        # AH
        p_ah = pdf["p_ah_home"].to_numpy(dtype=np.float64)
        ah_bs = brier_binary(y_ah, p_ah)
        ah_ll = log_loss_binary(y_ah, p_ah)
        ah_ece = expected_calibration_error(y_ah, p_ah)

        entry: Dict[str, Any] = {
            "ML": {
                "brier": round(ml_bs, 5),
                "log_loss": round(ml_ll, 5),
                "ece": round(ml_ece, 5),
                "bss_vs_sharp_close": round(brier_skill_score(ml_bs, ref_ml_bs), 5),
            },
            "AH": {
                "brier": round(ah_bs, 5),
                "log_loss": round(ah_ll, 5),
                "ece": round(ah_ece, 5),
                "bss_vs_sharp_close": round(brier_skill_score(ah_bs, ref_ah_bs), 5),
            },
            "OU25": {
                "brier": round(ou_bs, 5),
                "log_loss": round(ou_ll, 5),
                "ece": round(ou_ece, 5),
                "bss_vs_sharp_close": round(brier_skill_score(ou_bs, ref_ou_bs), 5),
            },
            "BTTS": {
                "brier": round(bt_bs, 5),
                "log_loss": round(bt_ll, 5),
                "ece": round(bt_ece, 5),
                "bss_vs_sharp_close": round(brier_skill_score(bt_bs, ref_bt_bs), 5),
            },
            "distribution_sanity": check_distribution_sanity(pdf),
        }

        # Explicit Score-Matrix vs Dedicated BTTS Decomposition diagnostic when available
        if "p_btts_matrix_yes" in pdf.columns and "p_btts_decomp_yes" in pdf.columns:
            p_bm = pdf["p_btts_matrix_yes"].to_numpy(dtype=np.float64)
            p_bd = pdf["p_btts_decomp_yes"].to_numpy(dtype=np.float64)
            entry["BTTS_ablation"] = {
                "matrix_raw_brier": round(brier_binary(y_btts, p_bm), 5),
                "matrix_raw_ece": round(expected_calibration_error(y_btts, p_bm), 5),
                "decomp_raw_brier": round(brier_binary(y_btts, p_bd), 5),
                "decomp_raw_ece": round(expected_calibration_error(y_btts, p_bd), 5),
                "calibrated_brier": round(bt_bs, 5),
                "calibrated_ece": round(bt_ece, 5),
            }

        results[model_name] = entry

    return results


def _safe_float(v: Any) -> float:
    if v is None:
        return float("nan")
    try:
        fv = float(v)
        return fv if math.isfinite(fv) else float("nan")
    except (TypeError, ValueError):
        return float("nan")


def _resolve_execution_odds(row: Dict[str, Any], market: str, venue: str) -> Dict[str, Any]:
    """
    Resolve executable decimal odds for a given `(market, venue)`:
      - `sharp_close`: Pinnacle close -> Betfair Exchange close -> Market Avg close
      - `bet365_open`: Bet365 opening odds (soft retail single bookie)
      - `bet365_close`: Bet365 closing odds
      - `market_max_open`: Market Max opening odds (soft multi-book line-shopping proxy)
      - `market_max_close`: Market Max closing odds
    """
    def first_valid(*cols: str) -> Optional[float]:
        for c in cols:
            v = row.get(c)
            if v is not None:
                try:
                    fv = float(v)
                except (TypeError, ValueError):
                    continue
                if fv == fv and math.isfinite(fv) and fv > 1.0:
                    return fv
        return None

    if market == "ML":
        if venue == "sharp_close":
            return {
                "H": first_valid("pin_close_h", "bfech", "avg_ch"),
                "D": first_valid("pin_close_d", "bfecd", "avg_cd"),
                "A": first_valid("pin_close_a", "bfeca", "avg_ca"),
            }
        if venue == "bet365_open":
            return {"H": first_valid("b365_h"), "D": first_valid("b365_d"), "A": first_valid("b365_a")}
        if venue == "bet365_close":
            return {"H": first_valid("b365_ch", "b365_h"), "D": first_valid("b365_cd", "b365_d"), "A": first_valid("b365_ca", "b365_a")}
        if venue == "market_max_open":
            return {"H": first_valid("max_h"), "D": first_valid("max_d"), "A": first_valid("max_a")}
        if venue == "market_max_close":
            return {"H": first_valid("max_ch", "max_h"), "D": first_valid("max_cd", "max_d"), "A": first_valid("max_ca", "max_a")}

    if market == "OU25":
        if venue == "sharp_close":
            return {
                "OVER": first_valid("pin_close_over25", "bfec_over_25", "avg_c_over_25"),
                "UNDER": first_valid("pin_close_under25", "bfec_under_25", "avg_c_under_25"),
            }
        if venue == "bet365_open":
            return {"OVER": first_valid("b365_over_25"), "UNDER": first_valid("b365_under_25")}
        if venue == "bet365_close":
            return {"OVER": first_valid("b365c_over_25", "b365_over_25"), "UNDER": first_valid("b365c_under_25", "b365_under_25")}
        if venue == "market_max_open":
            return {"OVER": first_valid("max_over_25"), "UNDER": first_valid("max_under_25")}
        if venue == "market_max_close":
            return {"OVER": first_valid("max_c_over_25", "max_over_25"), "UNDER": first_valid("max_c_under_25", "max_under_25")}

    if market == "AH":
        is_close = venue in {"sharp_close", "bet365_close", "market_max_close"}
        line_val = row.get("sharp_close_ah_line" if is_close else "ah_line_open")
        ah_line_f = _safe_float(line_val)
        if not math.isfinite(ah_line_f):
            ah_line_f = _safe_float(row.get("sharp_open_ah_line" if not is_close else "ah_line_close"))
        ah_line = ah_line_f if math.isfinite(ah_line_f) else None

        if venue == "sharp_close":
            return {
                "line": ah_line,
                "HOME": first_valid("pin_close_ah_home", "bfecahh", "avg_cahh"),
                "AWAY": first_valid("pin_close_ah_away", "bfecaha", "avg_caha"),
            }
        if venue == "bet365_open":
            return {"line": ah_line, "HOME": first_valid("b365_ahh"), "AWAY": first_valid("b365_aha")}
        if venue == "bet365_close":
            return {"line": ah_line, "HOME": first_valid("b365cahh", "b365_ahh"), "AWAY": first_valid("b365caha", "b365_aha")}
        if venue == "market_max_open":
            return {"line": ah_line, "HOME": first_valid("max_ahh"), "AWAY": first_valid("max_aha")}
        if venue == "market_max_close":
            return {"line": ah_line, "HOME": first_valid("max_cahh", "max_ahh"), "AWAY": first_valid("max_caha", "max_aha")}

    return {}


def simulate_bets(
    df: pd.DataFrame,
    preds_df: pd.DataFrame,
    *,
    strategy_name: str,
    venue: str,
    markets: Sequence[str] = ("ML", "AH", "OU25"),
    ev_threshold: float = 0.02,
    max_ev: float = MAX_EXECUTABLE_EV,
    use_confidence_gate: bool = True,
    confidence_cutoff: float = 0.65,
    use_regime_surcharge: bool = True,
    odds_min: float = ODDS_MIN,
    odds_max: float = ODDS_MAX,
    _df_records: Optional[List[Dict[str, Any]]] = None,
    _pred_records: Optional[List[Dict[str, Any]]] = None,
) -> pd.DataFrame:
    """
    Simulate 6-layer filtered bets across `(df, preds_df)` for a given execution venue.
    Enforces strictly at most ONE bet per `(match_uid, market)` (highest-EV eligible side).
    Uses exact 5-outcome quarter-line AH EV and exact quarter-line settlement.
    """
    bets: List[Dict[str, Any]] = []
    has_ah5 = "ah_home_p_fw" in preds_df.columns
    rows = _df_records if _df_records is not None else df.to_dict("records")
    prows = _pred_records if _pred_records is not None else preds_df.to_dict("records")

    for row, prow in zip(rows, prows):
        regime = str(row["regime"])
        surcharge = REGIME_EV_SURCHARGE.get(regime, 0.0) if use_regime_surcharge else 0.0
        eff_tau = ev_threshold + surcharge
        min_games = float(row["min_prior_games"])
        hg = int(row["home_goals"])
        ag = int(row["away_goals"])
        outcome_1x2 = str(row["outcome_1x2"])
        over_25 = bool(row["over_25"])

        for market in markets:
            odds_dict = _resolve_execution_odds(row, market, venue)
            if not odds_dict:
                continue

            best_bet: Optional[Dict[str, Any]] = None

            if market == "ML":
                sides = (
                    ("H", "p_h", "sharp_open_prob_h", "sharp_close_prob_h"),
                    ("D", "p_d", "sharp_open_prob_d", "sharp_close_prob_d"),
                    ("A", "p_a", "sharp_open_prob_a", "sharp_close_prob_a"),
                )
                for side, p_col, op_col, cl_col in sides:
                    od = odds_dict.get(side)
                    if od is None or not (odds_min <= od <= odds_max):
                        continue
                    pm = _safe_float(prow.get(p_col))
                    if not math.isfinite(pm):
                        continue
                    ev = pm * od - 1.0
                    if ev <= eff_tau or ev > max_ev:
                        continue
                    p_op = _safe_float(row.get(op_col))
                    conf = _compute_confidence(min_games, pm, p_op, regime)
                    if use_confidence_gate and conf < confidence_cutoff:
                        continue
                    p_cl = _safe_float(row.get(cl_col))
                    clv = (p_cl * od - 1.0) if math.isfinite(p_cl) else float("nan")
                    pnl = (od - 1.0) if (outcome_1x2 == side) else -1.0
                    cand = {
                        "match_uid": row["match_uid"],
                        "match_date": row["match_date"],
                        "season_code": row["season_code"],
                        "league_code": row["league_code"],
                        "tier": int(row["tier"]),
                        "regime": regime,
                        "regime_surcharge": surcharge,
                        "strategy": strategy_name,
                        "venue": venue,
                        "market": "ML",
                        "side": side,
                        "line": np.nan,
                        "model_prob": pm,
                        "odds_exec": od,
                        "ev": ev,
                        "confidence": conf,
                        "clv": clv,
                        "pnl_unit": pnl,
                        "won": 1.0 if pnl > 0 else 0.0,
                    }
                    if best_bet is None or cand["ev"] > best_bet["ev"]:
                        best_bet = cand

            elif market == "OU25":
                sides = (
                    ("OVER", "p_over25", "sharp_open_prob_over25", "sharp_close_prob_over25", over_25),
                    ("UNDER", "p_under25", "sharp_open_prob_under25", "sharp_close_prob_under25", not over_25),
                )
                for side, p_col, op_col, cl_col, hit in sides:
                    od = odds_dict.get(side)
                    if od is None or not (odds_min <= od <= odds_max):
                        continue
                    pm = _safe_float(prow.get(p_col))
                    if not math.isfinite(pm):
                        continue
                    ev = pm * od - 1.0
                    if ev <= eff_tau or ev > max_ev:
                        continue
                    p_op = _safe_float(row.get(op_col))
                    conf = _compute_confidence(min_games, pm, p_op, regime)
                    if use_confidence_gate and conf < confidence_cutoff:
                        continue
                    p_cl = _safe_float(row.get(cl_col))
                    clv = (p_cl * od - 1.0) if math.isfinite(p_cl) else float("nan")
                    pnl = (od - 1.0) if hit else -1.0
                    cand = {
                        "match_uid": row["match_uid"],
                        "match_date": row["match_date"],
                        "season_code": row["season_code"],
                        "league_code": row["league_code"],
                        "tier": int(row["tier"]),
                        "regime": regime,
                        "regime_surcharge": surcharge,
                        "strategy": strategy_name,
                        "venue": venue,
                        "market": "OU25",
                        "side": side,
                        "line": 2.5,
                        "model_prob": pm,
                        "odds_exec": od,
                        "ev": ev,
                        "confidence": conf,
                        "clv": clv,
                        "pnl_unit": pnl,
                        "won": 1.0 if pnl > 0 else 0.0,
                    }
                    if best_bet is None or cand["ev"] > best_bet["ev"]:
                        best_bet = cand

            elif market == "AH":
                ah_line = odds_dict.get("line")
                if ah_line is None or not math.isfinite(ah_line):
                    continue
                if abs(ah_line * 4.0 - round(ah_line * 4.0)) > 1e-4:
                    continue

                close_line = _safe_float(row.get("sharp_close_ah_line"))
                same_close_line = math.isfinite(close_line) and abs(close_line - ah_line) < 1e-6

                for side, side_l, side_line, p_col, op_col, cl_col, prefix5 in (
                    ("HOME", "home", ah_line, "p_ah_home", "sharp_open_prob_ah_home", "sharp_close_prob_ah_home", "ah_home"),
                    ("AWAY", "away", -ah_line, "p_ah_away", "sharp_open_prob_ah_away", "sharp_close_prob_ah_away", "ah_away"),
                ):
                    od = odds_dict.get(side)
                    if od is None or not (odds_min <= od <= odds_max):
                        continue
                    pm = _safe_float(prow.get(p_col))
                    if not math.isfinite(pm):
                        continue

                    if has_ah5:
                        p_fw = _safe_float(prow.get(f"{prefix5}_p_fw"))
                        if math.isfinite(p_fw):
                            p_hw = _safe_float(prow.get(f"{prefix5}_p_hw"))
                            p_fl = _safe_float(prow.get(f"{prefix5}_p_fl"))
                            p_hl = _safe_float(prow.get(f"{prefix5}_p_hl"))
                            p_eff = p_fw + 0.5 * p_hw
                            q_eff = p_fl + 0.5 * p_hl
                            ev = p_eff * od - (p_eff + q_eff)
                        else:
                            ev = pm * od - 1.0
                    else:
                        ev = pm * od - 1.0

                    if ev <= eff_tau or ev > max_ev:
                        continue
                    p_op = _safe_float(row.get(op_col))
                    conf = _compute_confidence(min_games, pm, p_op, regime)
                    if use_confidence_gate and conf < confidence_cutoff:
                        continue

                    p_cl = _safe_float(row.get(cl_col)) if same_close_line else float("nan")
                    clv = (p_cl * od - 1.0) if math.isfinite(p_cl) else float("nan")

                    settled = settle_asian_handicap(hg, ag, side_line, side_l)  # type: ignore[arg-type]
                    pnl = compute_ah_profit(settled.outcome, od, stake=1.0)
                    cand = {
                        "match_uid": row["match_uid"],
                        "match_date": row["match_date"],
                        "season_code": row["season_code"],
                        "league_code": row["league_code"],
                        "tier": int(row["tier"]),
                        "regime": regime,
                        "regime_surcharge": surcharge,
                        "strategy": strategy_name,
                        "venue": venue,
                        "market": "AH",
                        "side": side,
                        "line": side_line,
                        "model_prob": pm,
                        "odds_exec": od,
                        "ev": ev,
                        "confidence": conf,
                        "clv": clv,
                        "pnl_unit": pnl,
                        "won": 1.0 if pnl > 0 else (0.5 if pnl == 0 else 0.0),
                    }
                    if best_bet is None or cand["ev"] > best_bet["ev"]:
                        best_bet = cand

            if best_bet is not None:
                bets.append(best_bet)

    return pd.DataFrame(bets)


def summarize_bets(
    bets_df: pd.DataFrame,
    *,
    n_boot: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """Compute flat ROI, Fractional Kelly, Mean CLV, and 1,000x Block-Bootstrap CIs + p-values."""
    n = len(bets_df)
    if n == 0:
        return {
            "bets": 0,
            "sample_flag": "NO_BETS",
            "hit_rate_pct": 0.0,
            "avg_odds": 0.0,
            "mean_ev_pct": 0.0,
            "mean_clv_pct": None,
            "clv_ci_95": [None, None],
            "clv_p_value": 1.0,
            "flat_yield_pct": 0.0,
            "yield_ci_95": [0.0, 0.0],
            "yield_p_value": 1.0,
            "flat_total_units": 0.0,
            "flat_max_dd_units": 0.0,
            "kelly_growth_pct": 0.0,
            "kelly_max_dd_pct": 0.0,
            "sharpe_weekly": 0.0,
            "sortino_weekly": 0.0,
        }

    ordered = bets_df.sort_values(by=["match_date", "match_uid"]).reset_index(drop=True)
    blocks = _iso_week_blocks(ordered["match_date"].tolist())
    pnls = ordered["pnl_unit"].to_numpy(dtype=np.float64)
    odds = ordered["odds_exec"].to_numpy(dtype=np.float64)
    evs = ordered["ev"].to_numpy(dtype=np.float64)
    clvs = ordered["clv"].to_numpy(dtype=np.float64)

    boot_y = block_bootstrap_mean(pnls, blocks, n_boot=n_boot, seed=seed)
    boot_clv = block_bootstrap_mean(clvs, blocks, n_boot=n_boot, seed=seed + 1)
    bank = simulate_bankroll(pnls, odds, evs, blocks)

    return {
        "bets": int(n),
        "sample_flag": "POWERED" if n >= MIN_POWERED_SAMPLE else "UNDERPOWERED",
        "hit_rate_pct": round(float(ordered["won"].mean()) * 100.0, 2),
        "avg_odds": round(float(np.mean(odds)), 3),
        "mean_ev_pct": round(float(np.mean(evs)) * 100.0, 2),
        "mean_clv_pct": round(boot_clv.mean * 100.0, 3) if math.isfinite(boot_clv.mean) else None,
        "clv_ci_95": [
            round(boot_clv.ci_low * 100.0, 3) if math.isfinite(boot_clv.ci_low) else None,
            round(boot_clv.ci_high * 100.0, 3) if math.isfinite(boot_clv.ci_high) else None,
        ],
        "clv_p_value": round(boot_clv.p_value_gt_zero, 4),
        "flat_yield_pct": bank["flat_yield_pct"],
        "yield_ci_95": [round(boot_y.ci_low * 100.0, 3), round(boot_y.ci_high * 100.0, 3)],
        "yield_p_value": round(boot_y.p_value_gt_zero, 4),
        "flat_total_units": bank["flat_total_units"],
        "flat_max_dd_units": bank["flat_max_dd_units"],
        "kelly_growth_pct": bank["kelly_growth_pct"],
        "kelly_max_dd_pct": bank["kelly_max_dd_pct"],
        "sharpe_weekly": bank["sharpe_weekly"],
        "sortino_weekly": bank["sortino_weekly"],
    }


def run_single_fold(
    raw_df: pd.DataFrame,
    train_seasons: Sequence[str],
    val_seasons: Sequence[str],
    test_seasons: Sequence[str],
) -> Tuple[pd.DataFrame, Dict[str, pd.DataFrame], Dict[str, Any]]:
    """
    Execute one strictly causal walk-forward fold:
      1. Fit ShotProxyXGModel strictly on `train_seasons`.
      2. Compute strictly causal point-in-time features up through `test_seasons`
         (excluding any seasons strictly after max(test_seasons)).
      3. Fit M1, M2 (base on train, calibrators on val), and M3 (blend weights on val).
      4. Predict on untouched `test_seasons`.
    """
    allowed_seasons = set(train_seasons) | set(val_seasons) | set(test_seasons)
    sub_raw = raw_df[raw_df["season_code"].isin(allowed_seasons)].copy().reset_index(drop=True)

    # 1. Fit ShotProxyXGModel strictly on train_seasons ONLY
    proxy_xg = ShotProxyXGModel(alpha=50.0).fit(sub_raw[sub_raw["season_code"].isin(train_seasons)])

    # 2. Build strictly causal batch-by-date features
    feat_df = build_causal_features(sub_raw, proxy_xg)

    train_df = feat_df[feat_df["season_code"].isin(train_seasons)].copy()
    val_df = feat_df[feat_df["season_code"].isin(val_seasons)].copy()
    test_df = feat_df[feat_df["season_code"].isin(test_seasons)].copy()

    # 3. Fit Model Zoo
    m0_open = MarketBaselineModel(mode="open").fit(train_df, val_df)
    m0_close = MarketBaselineModel(mode="close").fit(train_df, val_df)
    m1_dc = BaselineDixonColesModel(alpha=0.05).fit(train_df, val_df)
    m2_enh = EnhancedQuantModel(alpha=0.08).fit(train_df, val_df)
    m3_hyb = HybridMarketBlendModel(m2_enh, max_w=0.85).fit(train_df, val_df)

    # 4. Predict on untouched OOS test_df
    preds_map = {
        "Market_SharpOpen": m0_open.predict(test_df),
        "Market_SharpClose": m0_close.predict(test_df),
        "M1_Baseline_DixonColes": m1_dc.predict(test_df),
        "M2_Enhanced_DC_Elo_ProxyXG": m2_enh.predict(test_df),
        "M3_Hybrid_MarketBlend": m3_hyb.predict(test_df),
    }

    fold_meta = {
        "train_seasons": list(train_seasons),
        "val_seasons": list(val_seasons),
        "test_seasons": list(test_seasons),
        "train_n": len(train_df),
        "val_n": len(val_df),
        "test_n": len(test_df),
        "m2_use_btts_decomp": bool(m2_enh._use_btts_decomp),
        "m3_blend_weights": {
            f"tier{t}_{m}_{r}": w for (t, m, r), w in sorted(m3_hyb.weights.items())
        },
        "m3_global_weights": {
            f"tier{t}_{m}": w for (t, m), w in sorted(m3_hyb.global_weights.items())
        },
    }
    return test_df, preds_map, fold_meta


def classify_pocket_verdict(
    summary: Dict[str, Any],
    market_ece: Optional[float],
) -> str:
    """
    Empirical Go / Pilot / No-Go classification:
      - GO: bets >= 200 AND Mean CLV > +1.5% AND ECE < 0.05 AND p < 0.05 AND Yield CI low > 0
      - PILOT: (bets >= 50) AND Mean CLV > +1.0% AND Flat Yield > 0% (needs live forward validation)
      - NO-GO / DISABLE: Everything else (brutal mathematical honesty)
    """
    bets = int(summary.get("bets") or 0)
    clv = summary.get("mean_clv_pct")
    yld = float(summary.get("flat_yield_pct") or 0.0)
    ci_low = summary.get("yield_ci_95", [None, None])[0]
    p_val = float(summary.get("yield_p_value") or 1.0)
    ece_ok = (market_ece is None) or (market_ece < 0.05)

    if (
        bets >= MIN_POWERED_SAMPLE
        and clv is not None
        and clv > 1.5
        and ece_ok
        and p_val < 0.05
        and ci_low is not None
        and ci_low > 0.0
    ):
        return "GO"

    if bets >= 50 and clv is not None and clv > 1.0 and yld > 0.0 and ece_ok:
        return "PILOT_WATCHLIST"

    return "NO-GO / DISABLE"


def run_full_walkforward_audit(
    raw_df: pd.DataFrame,
    *,
    n_boot: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Execute BOTH Split 1 (Primary Holdout 2526-2627) and Split 2 (Expanding Walk-Forward 2324-2627),
    sweeping strategies, execution venues, EV thresholds, regimes, and League x Market pockets.
    """
    # =========================================================================
    # SPLIT 1: Primary Chronological Holdout (Train 2122-2324 -> Cal 2425 -> OOS 2526-2627)
    # =========================================================================
    logger.info("Running Split 1: Primary Holdout (Train 2122-2324 -> Cal 2425 -> Test 2526-2627)...")
    s1_test, s1_preds, s1_meta = run_single_fold(
        raw_df,
        train_seasons=["2122", "2223", "2324"],
        val_seasons=["2425"],
        test_seasons=["2526", "2627"],
    )
    s1_prob_metrics = evaluate_probabilistic_metrics(s1_test, s1_preds)

    # =========================================================================
    # SPLIT 2: Expanding-Window Walk-Forward (OOS 2324, 2425, 2526, 2627)
    # =========================================================================
    logger.info("Running Split 2: Expanding-Window Walk-Forward (OOS 2324..2627)...")
    wf_folds = [
        (["2122"], ["2223"], ["2324"]),
        (["2122", "2223"], ["2324"], ["2425"]),
        (["2122", "2223", "2324"], ["2425"], ["2526"]),
        (["2122", "2223", "2324", "2425"], ["2526"], ["2627"]),
    ]

    wf_test_parts: List[pd.DataFrame] = []
    wf_pred_parts: Dict[str, List[pd.DataFrame]] = {}
    wf_fold_metas: List[Dict[str, Any]] = []

    for tr_s, va_s, te_s in wf_folds:
        t_df, p_map, f_meta = run_single_fold(raw_df, tr_s, va_s, te_s)
        wf_test_parts.append(t_df)
        for mname, pdf in p_map.items():
            wf_pred_parts.setdefault(mname, []).append(pdf)
        wf_fold_metas.append(f_meta)

    wf_test_df = pd.concat(wf_test_parts, axis=0).reset_index(drop=True)
    wf_preds_map = {
        mname: pd.concat(parts, axis=0).reset_index(drop=True)
        for mname, parts in wf_pred_parts.items()
    }
    wf_prob_metrics = evaluate_probabilistic_metrics(wf_test_df, wf_preds_map)

    # =========================================================================
    # EXECUTION VENUE & STRATEGY BENCHMARKS (on full Expanding Walk-Forward OOS!)
    # =========================================================================
    logger.info("Running Multi-Venue Execution Benchmarks & 6-Layer Threshold Sweeps...")
    strategy_configs = [
        # Bottom-Up M1 & M2 vs Sharp Close, Bet365 Open, Market Max Open
        ("M1_Baseline_DixonColes", "M1_Baseline_DixonColes", "sharp_close", True, True),
        ("M1_Baseline_DixonColes", "M1_Baseline_DixonColes", "bet365_open", True, True),
        ("M1_Baseline_DixonColes", "M1_Baseline_DixonColes", "market_max_open", True, True),
        ("M2_Enhanced_DC_Elo_ProxyXG", "M2_Enhanced_DC_Elo_ProxyXG", "sharp_close", True, True),
        ("M2_Enhanced_DC_Elo_ProxyXG", "M2_Enhanced_DC_Elo_ProxyXG", "bet365_open", True, True),
        ("M2_Enhanced_DC_Elo_ProxyXG", "M2_Enhanced_DC_Elo_ProxyXG", "market_max_open", True, True),
        # Hybrid Market-Blended M3 vs Sharp Close, Bet365 Open, Market Max Open
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "sharp_close", True, True),
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "bet365_open", True, True),
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "market_max_open", True, True),
        # Model 4: Pure Top-Down Sharp-vs-Soft (Pre-match Open & Closing Oracle Ceiling)
        ("M4_TopDown_SharpOpen", "Market_SharpOpen", "bet365_open", False, False),
        ("M4_TopDown_SharpOpen", "Market_SharpOpen", "market_max_open", False, False),
        ("M4_TopDown_SharpClose", "Market_SharpClose", "bet365_close", False, False),
        ("M4_TopDown_SharpClose", "Market_SharpClose", "market_max_close", False, False),
    ]

    venue_comparison: List[Dict[str, Any]] = []
    ev_sweeps: Dict[str, List[Dict[str, Any]]] = {}
    cached_bets: Dict[Tuple[str, str, float], pd.DataFrame] = {}

    wf_records = wf_test_df.to_dict("records")
    wf_pred_records = {k: v.to_dict("records") for k, v in wf_preds_map.items()}
    s1_records = s1_test.to_dict("records")
    s1_pred_records = {k: v.to_dict("records") for k, v in s1_preds.items()}
    min_tau = min(EV_THRESHOLDS)

    for strat_label, pred_key, venue, use_conf, use_reg in strategy_configs:
        pdf = wf_preds_map[pred_key]
        base_bdf = simulate_bets(
            wf_test_df,
            pdf,
            strategy_name=strat_label,
            venue=venue,
            ev_threshold=min_tau,
            use_confidence_gate=use_conf,
            use_regime_surcharge=use_reg,
            _df_records=wf_records,
            _pred_records=wf_pred_records[pred_key],
        )
        sweep_rows: List[Dict[str, Any]] = []
        for tau in EV_THRESHOLDS:
            if base_bdf.empty:
                bdf = base_bdf
            elif abs(tau - min_tau) < 1e-12:
                bdf = base_bdf
            else:
                bdf = base_bdf[base_bdf["ev"] > (tau + base_bdf["regime_surcharge"])].reset_index(drop=True)
            cached_bets[(strat_label, venue, tau)] = bdf
            summ = summarize_bets(bdf, n_boot=n_boot, seed=seed)
            sweep_rows.append({"ev_threshold_pct": round(tau * 100.0, 1), **summ})

            if abs(tau - 0.02) < 1e-6:
                venue_comparison.append(
                    {
                        "strategy": strat_label,
                        "venue": venue,
                        "ev_threshold_pct": 2.0,
                        **summ,
                    }
                )
        ev_sweeps[f"{strat_label}@{venue}"] = sweep_rows

    # Also evaluate Primary Holdout (2526-2627 untouched OOS) at tau=2% for key strategies
    holdout_execution: List[Dict[str, Any]] = []
    for strat_label, pred_key, venue, use_conf, use_reg in [
        ("M2_Enhanced_DC_Elo_ProxyXG", "M2_Enhanced_DC_Elo_ProxyXG", "bet365_open", True, True),
        ("M2_Enhanced_DC_Elo_ProxyXG", "M2_Enhanced_DC_Elo_ProxyXG", "market_max_open", True, True),
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "bet365_open", True, True),
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "market_max_open", True, True),
        ("M4_TopDown_SharpOpen", "Market_SharpOpen", "bet365_open", False, False),
        ("M4_TopDown_SharpOpen", "Market_SharpOpen", "market_max_open", False, False),
        ("M4_TopDown_SharpClose", "Market_SharpClose", "market_max_close", False, False),
    ]:
        bdf = simulate_bets(
            s1_test,
            s1_preds[pred_key],
            strategy_name=strat_label,
            venue=venue,
            ev_threshold=0.02,
            use_confidence_gate=use_conf,
            use_regime_surcharge=use_reg,
            _df_records=s1_records,
            _pred_records=s1_pred_records[pred_key],
        )
        holdout_execution.append(
            {
                "strategy": strat_label,
                "venue": venue,
                "ev_threshold_pct": 2.0,
                **summarize_bets(bdf, n_boot=n_boot, seed=seed),
            }
        )

    # =========================================================================
    # MARKET REGIME BREAKDOWN (EARLY vs MID vs LATE at fixed tau=2%, no surcharge)
    # =========================================================================
    regime_breakdown: Dict[str, Dict[str, Any]] = {}
    for strat_label, pred_key, venue, use_conf in [
        ("M2_Enhanced@market_max_open", "M2_Enhanced_DC_Elo_ProxyXG", "market_max_open", True),
        ("M3_Hybrid@market_max_open", "M3_Hybrid_MarketBlend", "market_max_open", True),
        ("M4_TopDown_Open@market_max_open", "Market_SharpOpen", "market_max_open", False),
    ]:
        bdf_raw = simulate_bets(
            wf_test_df,
            wf_preds_map[pred_key],
            strategy_name=strat_label,
            venue=venue,
            ev_threshold=0.02,
            use_confidence_gate=use_conf,
            use_regime_surcharge=False,
            _df_records=wf_records,
            _pred_records=wf_pred_records[pred_key],
        )
        reg_dict: Dict[str, Any] = {}
        for reg in ("EARLY_SEASON", "MID_SEASON", "LATE_SEASON"):
            sub = bdf_raw[bdf_raw["regime"] == reg] if not bdf_raw.empty else bdf_raw
            reg_dict[reg] = summarize_bets(sub, n_boot=n_boot, seed=seed)
        regime_breakdown[strat_label] = reg_dict

    # =========================================================================
    # LEAGUE x MARKET HEATMAP & GO/NO-GO MATRIX (Market Max Open + Bet365 Open)
    # =========================================================================
    logger.info("Building League x Market Go/No-Go Matrix...")
    pocket_rows: List[Dict[str, Any]] = []
    pocket_strategies = [
        ("M2_Enhanced_DC_Elo_ProxyXG", "M2_Enhanced_DC_Elo_ProxyXG", "market_max_open", 0.02),
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "market_max_open", 0.02),
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "bet365_open", 0.02),
        ("M4_TopDown_SharpOpen", "Market_SharpOpen", "market_max_open", 0.02),
        ("M4_TopDown_SharpOpen", "Market_SharpOpen", "bet365_open", 0.02),
        ("M4_TopDown_SharpClose", "Market_SharpClose", "market_max_close", 0.02),
    ]

    for strat_label, pred_key, venue, tau in pocket_strategies:
        bdf = cached_bets[(strat_label, venue, tau)]
        if bdf.empty:
            continue
        # Market-level summary across all leagues
        for mkt in ("ML", "AH", "OU25"):
            sub_m = bdf[bdf["market"] == mkt]
            summ_m = summarize_bets(sub_m, n_boot=n_boot, seed=seed)
            mkt_ece = wf_prob_metrics[pred_key][mkt]["ece"]
            pocket_rows.append(
                {
                    "scope": "ALL_LEAGUES",
                    "league_code": "ALL",
                    "market": mkt,
                    "strategy": strat_label,
                    "venue": venue,
                    "ev_threshold_pct": round(tau * 100.0, 1),
                    "model_ece": mkt_ece,
                    "verdict": classify_pocket_verdict(summ_m, mkt_ece),
                    **summ_m,
                }
            )
            # Per-league pockets
            for lg in sorted(wf_test_df["league_code"].unique()):
                sub_lm = sub_m[sub_m["league_code"] == lg]
                if len(sub_lm) == 0:
                    continue
                summ_lm = summarize_bets(sub_lm, n_boot=n_boot, seed=seed)
                pocket_rows.append(
                    {
                        "scope": "LEAGUE_MARKET",
                        "league_code": str(lg),
                        "market": mkt,
                        "strategy": strat_label,
                        "venue": venue,
                        "ev_threshold_pct": round(tau * 100.0, 1),
                        "model_ece": mkt_ece,
                        "verdict": classify_pocket_verdict(summ_lm, mkt_ece),
                        **summ_lm,
                    }
                )

    # Sort pockets by verdict priority then Mean CLV descending
    verdict_rank = {"GO": 0, "PILOT_WATCHLIST": 1, "NO-GO / DISABLE": 2}
    pocket_rows.sort(
        key=lambda r: (
            verdict_rank.get(r["verdict"], 3),
            -(r["mean_clv_pct"] if r["mean_clv_pct"] is not None else -999.0),
            -(r["flat_yield_pct"] or -999.0),
        )
    )

    # Seasonal stability check across all 4 OOS seasons (2324..2627)
    seasonal_stability: Dict[str, List[Dict[str, Any]]] = {}
    for s_key, strat_label, venue, mkt_filter in [
        ("M4_TopDown_SharpOpen@market_max_open (ALL)", "M4_TopDown_SharpOpen", "market_max_open", None),
        ("M4_TopDown_SharpOpen@market_max_open (ML)", "M4_TopDown_SharpOpen", "market_max_open", "ML"),
        ("M3_Hybrid_MarketBlend@market_max_open (ALL)", "M3_Hybrid_MarketBlend", "market_max_open", None),
        ("M3_Hybrid_MarketBlend@market_max_open (ML)", "M3_Hybrid_MarketBlend", "market_max_open", "ML"),
    ]:
        bdf = cached_bets.get((strat_label, venue, 0.02), pd.DataFrame())
        if not bdf.empty and mkt_filter is not None:
            bdf = bdf[bdf["market"] == mkt_filter]
        s_rows: List[Dict[str, Any]] = []
        for season_code in sorted(wf_test_df["season_code"].unique()):
            sub_s = bdf[bdf["season_code"] == season_code] if not bdf.empty else bdf
            s_rows.append({"season_code": str(season_code), **summarize_bets(sub_s, n_boot=n_boot, seed=seed)})
        seasonal_stability[s_key] = s_rows

    return {
        "split1_primary_holdout": {
            "meta": s1_meta,
            "probabilistic_metrics": s1_prob_metrics,
            "execution_summary": holdout_execution,
        },
        "split2_expanding_walkforward": {
            "folds": wf_fold_metas,
            "total_oos_matches": len(wf_test_df),
            "oos_seasons": sorted(wf_test_df["season_code"].unique().tolist()),
            "probabilistic_metrics": wf_prob_metrics,
            "venue_comparison_tau_2pct": venue_comparison,
            "seasonal_stability": seasonal_stability,
            "ev_threshold_sweeps": ev_sweeps,
            "regime_breakdown": regime_breakdown,
            "league_market_pockets": pocket_rows,
        },
    }
