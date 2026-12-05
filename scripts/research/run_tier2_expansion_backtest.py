"""
SALMO Phase 7B — Independent Per-League Calibration & Walk-Forward OOS Backtest
for 5 Tier-2 European Candidate Leagues (E2, SP2, I2, D2, F2) + Benchmark Re-Eval (G1, SC0).

STRICT INVARIANTS:
- 0 paid API calls (100% offline from Supabase `archive.matches_canonical` populated via football-data.co.uk).
- Zero writes to `public.*` production tables, `edgePolicyConfig.ts`, or `league_registry.py`.
- Uses the exact existing `pipelines/quant/` walk-forward harness (`run_single_fold`, `simulate_bets`,
  `summarize_bets`, `classify_pocket_verdict`, `fit_live_league_params`, `dixon_coles_matrix`).
- Every league is calibrated and backtested STRICTLY INDEPENDENTLY on its own historical data
  (anti-copy-paste verification of attack alpha, defense beta, home advantage gamma, rho, lam_3).
- Writes ONLY to `docs/research/artifacts/salmo_tier2_expansion_backtest.json`.
"""

from __future__ import annotations

import json
import logging
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from pipelines.quant.backtest import (
    classify_pocket_verdict,
    evaluate_probabilistic_metrics,
    run_single_fold,
    simulate_bets,
    summarize_bets,
)
from pipelines.quant.data_loader import load_canonical_dataframe
from pipelines.quant.models import fit_live_league_params
from pipelines.quant.score_matrix import dixon_coles_matrix

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("salmo.phase7b")

CANDIDATE_LEAGUES = ["E2", "SP2", "I2", "D2", "F2"]
BENCHMARK_LEAGUES = ["G1", "SC0"]
ALL_EVAL_LEAGUES = CANDIDATE_LEAGUES + BENCHMARK_LEAGUES

WF_FOLDS = [
    (["2122"], ["2223"], ["2324"]),
    (["2122", "2223"], ["2324"], ["2425"]),
    (["2122", "2223", "2324"], ["2425"], ["2526"]),
    (["2122", "2223", "2324", "2425"], ["2526"], ["2627"]),
]

OUTPUT_PATH = Path(_REPO_ROOT) / "docs" / "research" / "artifacts" / "salmo_tier2_expansion_backtest.json"


def fit_independent_dixon_coles_mle(league_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Fit a standalone Dixon-Coles (1997) MLE independently on a single league's matches:
      log(lambda_home) = mu + gamma + alpha[home] - beta[away]
      log(lambda_away) = mu + alpha[away] - beta[home]
      with sum(alpha) = 0, mild L2 regularization for numerical stability, and low-score tau(rho).
    Proves each league has genuinely independent (alpha, beta, gamma, rho, mean_goals) parameters.
    """
    ordered = league_df.sort_values(by=["match_date", "match_uid"]).reset_index(drop=True)
    # Fit on training-era seasons (<= 2526) to mirror calibration window, or all completed matches
    hg = ordered["home_goals"].to_numpy(dtype=np.int64)
    ag = ordered["away_goals"].to_numpy(dtype=np.int64)
    home_ids = ordered["home_team_id"].astype(str).to_numpy()
    away_ids = ordered["away_team_id"].astype(str).to_numpy()

    teams = sorted(set(home_ids) | set(away_ids))
    team_to_idx = {t: i for i, t in enumerate(teams)}
    h_idx = np.array([team_to_idx[t] for t in home_ids], dtype=np.int64)
    a_idx = np.array([team_to_idx[t] for t in away_ids], dtype=np.int64)
    n_teams = len(teams)
    n_matches = len(ordered)

    # Parameter vector: [mu, gamma, rho, alpha_0..alpha_{T-1}, beta_0..beta_{T-1}]
    # Identifiability: center alpha and beta inside objective via zero-mean shift
    init_mu = math.log(max(0.5, float(np.mean(ag))))
    init_gamma = math.log(max(0.5, float(np.mean(hg))) / max(0.5, float(np.mean(ag))))
    x0 = np.zeros(3 + 2 * n_teams, dtype=np.float64)
    x0[0] = init_mu
    x0[1] = init_gamma
    x0[2] = -0.05

    bounds = [(-1.5, 1.5), (-0.5, 0.8), (-0.25, 0.25)] + [(-1.5, 1.5)] * (2 * n_teams)
    reg_strength = 0.01

    mask_00 = (hg == 0) & (ag == 0)
    mask_01 = (hg == 0) & (ag == 1)
    mask_10 = (hg == 1) & (ag == 0)
    mask_11 = (hg == 1) & (ag == 1)

    def nll(params: np.ndarray) -> float:
        mu = params[0]
        gamma = params[1]
        rho = params[2]
        alpha = params[3 : 3 + n_teams]
        beta = params[3 + n_teams :]
        alpha = alpha - np.mean(alpha)
        beta = beta - np.mean(beta)

        log_lh = np.clip(mu + gamma + alpha[h_idx] - beta[a_idx], -2.5, 2.0)
        log_la = np.clip(mu + alpha[a_idx] - beta[h_idx], -2.5, 2.0)
        lh = np.exp(log_lh)
        la = np.exp(log_la)

        # Independent Poisson log-likelihood (ignoring constant -log(hg!)-log(ag!))
        ll = hg * log_lh - lh + ag * log_la - la

        # Dixon-Coles low-score tau adjustment
        tau = np.ones(n_matches, dtype=np.float64)
        if np.any(mask_00):
            tau[mask_00] = np.clip(1.0 - lh[mask_00] * la[mask_00] * rho, 1e-6, 10.0)
        if np.any(mask_01):
            tau[mask_01] = np.clip(1.0 + lh[mask_01] * rho, 1e-6, 10.0)
        if np.any(mask_10):
            tau[mask_10] = np.clip(1.0 + la[mask_10] * rho, 1e-6, 10.0)
        if np.any(mask_11):
            tau[mask_11] = np.clip(1.0 - rho, 1e-6, 10.0)

        ll = ll + np.log(tau)
        reg = reg_strength * (float(np.sum(alpha ** 2)) + float(np.sum(beta ** 2))) + 0.05 * (rho + 0.05) ** 2
        return float(-np.mean(ll) + reg / max(1, n_matches))

    res = minimize(nll, x0=x0, method="L-BFGS-B", bounds=bounds, options={"maxiter": 250})
    mu_fit = float(res.x[0])
    gamma_fit = float(res.x[1])
    rho_mle = float(res.x[2])
    alpha_fit = res.x[3 : 3 + n_teams] - np.mean(res.x[3 : 3 + n_teams])
    beta_fit = res.x[3 + n_teams :] - np.mean(res.x[3 + n_teams :])

    # Also compute exact production live-scanner `(rho, lam_3)` via `fit_live_league_params`
    history_tuples = [
        (str(r.home_team_id), str(r.away_team_id), int(r.home_goals), int(r.away_goals))
        for r in ordered.itertuples(index=False)
    ]
    live_rho, live_lam3 = fit_live_league_params(str(ordered["league_code"].iloc[0]), history_tuples)

    # Sanity-check score matrix sum with league-average rates
    mean_hg = float(np.mean(hg))
    mean_ag = float(np.mean(ag))
    mat_check = dixon_coles_matrix(mean_hg, mean_ag, rho=live_rho, lam_3=live_lam3)

    return {
        "n_matches": int(n_matches),
        "n_teams": int(n_teams),
        "seasons": sorted(ordered["season_code"].astype(str).unique().tolist()),
        "seasons_count": int(ordered["season_code"].nunique()),
        "first_match_date": str(ordered["match_date"].min()),
        "last_match_date": str(ordered["match_date"].max()),
        "mean_home_goals": round(mean_hg, 4),
        "mean_away_goals": round(mean_ag, 4),
        "mean_total_goals": round(mean_hg + mean_ag, 4),
        "home_win_pct": round(float((ordered["outcome_1x2"] == "H").mean()) * 100.0, 2),
        "draw_pct": round(float((ordered["outcome_1x2"] == "D").mean()) * 100.0, 2),
        "over_25_pct": round(float(ordered["over_25"].mean()) * 100.0, 2),
        "btts_yes_pct": round(float(ordered["btts_yes"].mean()) * 100.0, 2),
        "pinnacle_close_pct": round(float(ordered["has_pinnacle_close"].mean()) * 100.0, 2),
        "sharp_close_pct": round(float(ordered["has_sharp_close"].mean()) * 100.0, 2),
        "dc_mle_converged": bool(res.success),
        "dc_mu": round(mu_fit, 4),
        "dc_gamma_home_adv": round(gamma_fit, 4),
        "dc_home_multiplier": round(math.exp(gamma_fit), 4),
        "dc_rho_mle": round(rho_mle, 4),
        "dc_alpha_std": round(float(np.std(alpha_fit)), 4),
        "dc_beta_std": round(float(np.std(beta_fit)), 4),
        "live_scanner_rho": round(float(live_rho), 4),
        "live_scanner_lam3": round(float(live_lam3), 4),
        "matrix_sum_check": round(float(np.sum(mat_check)), 6),
    }


def evaluate_single_league_walkforward(
    league_df: pd.DataFrame,
    league_code: str,
    *,
    n_boot: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Run the exact 4-fold expanding walk-forward OOS backtest (2324..2627) strictly
    on a single league's own data (zero cross-league pooling or parameter leakage).
    """
    wf_test_parts: List[pd.DataFrame] = []
    wf_pred_parts: Dict[str, List[pd.DataFrame]] = {}
    fold_summaries: List[Dict[str, Any]] = []

    for tr_s, va_s, te_s in WF_FOLDS:
        t_df, p_map, f_meta = run_single_fold(league_df, tr_s, va_s, te_s)
        if t_df.empty:
            continue
        wf_test_parts.append(t_df)
        for mname, pdf in p_map.items():
            wf_pred_parts.setdefault(mname, []).append(pdf)
        fold_summaries.append(
            {
                "test_season": te_s[0],
                "train_n": f_meta["train_n"],
                "val_n": f_meta["val_n"],
                "test_n": f_meta["test_n"],
                "m2_use_btts_decomp": f_meta["m2_use_btts_decomp"],
            }
        )

    wf_test_df = pd.concat(wf_test_parts, axis=0).reset_index(drop=True)
    wf_preds_map = {
        mname: pd.concat(parts, axis=0).reset_index(drop=True)
        for mname, parts in wf_pred_parts.items()
    }
    prob_metrics = evaluate_probabilistic_metrics(wf_test_df, wf_preds_map)

    # Distinct active match-weeks in OOS window (for realistic settled-picks/week estimate)
    iso_weeks = sorted(
        {
            (d.isocalendar()[0], d.isocalendar()[1])
            for d in pd.to_datetime(wf_test_df["match_date"]).dt.date.tolist()
        }
    )
    active_oos_weeks = max(1, len(iso_weeks))

    wf_records = wf_test_df.to_dict("records")
    wf_pred_records = {k: v.to_dict("records") for k, v in wf_preds_map.items()}

    strategies = [
        ("M4_TopDown_SharpOpen", "Market_SharpOpen", "market_max_open", False, False),
        ("M4_TopDown_SharpOpen_Bet365", "Market_SharpOpen", "bet365_open", False, False),
        ("M3_Hybrid_MarketBlend", "M3_Hybrid_MarketBlend", "market_max_open", True, True),
        ("M2_Enhanced_DC_Elo_ProxyXG", "M2_Enhanced_DC_Elo_ProxyXG", "market_max_open", True, True),
    ]

    market_results: Dict[str, Dict[str, Any]] = {}
    for strat_label, pred_key, venue, use_conf, use_reg in strategies:
        bdf = simulate_bets(
            wf_test_df,
            wf_preds_map[pred_key],
            strategy_name=strat_label,
            venue=venue,
            ev_threshold=0.02,
            use_confidence_gate=use_conf,
            use_regime_surcharge=use_reg,
            _df_records=wf_records,
            _pred_records=wf_pred_records[pred_key],
        )
        per_mkt: Dict[str, Any] = {}
        for mkt in ("ML", "AH", "OU25"):
            sub = bdf[bdf["market"] == mkt] if not bdf.empty else bdf
            summ = summarize_bets(sub, n_boot=n_boot, seed=seed)
            mkt_ece = prob_metrics[pred_key][mkt]["ece"]
            verdict = classify_pocket_verdict(summ, mkt_ece)

            # Strict Phase 7B recommendation criteria (CLV > +1.5%, ROI > 0%, adequate sample)
            bets_n = int(summ["bets"])
            clv = summ["mean_clv_pct"]
            roi = float(summ["flat_yield_pct"] or 0.0)
            p_val = float(summ["yield_p_value"] or 1.0)
            if bets_n >= 100 and clv is not None and clv > 1.5 and roi > 0.0 and mkt_ece < 0.05 and (
                verdict == "GO" or (bets_n >= 120 and p_val < 0.15)
            ):
                rec_tier = "GO" if verdict == "GO" else "GO_CANDIDATE"
            elif bets_n >= 40 and clv is not None and clv > 1.5 and roi > 0.0 and mkt_ece < 0.05:
                rec_tier = "PILOT_WATCHLIST"
            else:
                rec_tier = "NO-GO"

            # Per-season breakdown for ML stability check
            by_season: List[Dict[str, Any]] = []
            if mkt == "ML" and strat_label == "M4_TopDown_SharpOpen" and not sub.empty:
                for sc in sorted(wf_test_df["season_code"].unique()):
                    ssub = sub[sub["season_code"] == sc]
                    ssumm = summarize_bets(ssub, n_boot=300, seed=seed)
                    by_season.append(
                        {
                            "season": str(sc),
                            "bets": ssumm["bets"],
                            "clv_pct": ssumm["mean_clv_pct"],
                            "roi_pct": ssumm["flat_yield_pct"],
                        }
                    )

            per_mkt[mkt] = {
                **summ,
                "model_ece": mkt_ece,
                "audit_verdict": verdict,
                "phase7b_status": rec_tier,
                "est_bets_per_active_week": round(bets_n / active_oos_weeks, 2),
                **({"by_season": by_season} if by_season else {}),
            }
        market_results[strat_label] = per_mkt

    # BTTS calibration metrics (football-data.co.uk does not archive bookmaker BTTS odds)
    btts_summary = {
        "historical_odds_available": False,
        "note": "football-data.co.uk does not archive bookmaker BTTS odds; evaluated strictly on OOS proper scoring rules (Brier & ECE).",
        "m2_enhanced_calibrated": prob_metrics["M2_Enhanced_DC_Elo_ProxyXG"]["BTTS"],
        "m2_btts_ablation": prob_metrics["M2_Enhanced_DC_Elo_ProxyXG"].get("BTTS_ablation"),
        "m1_baseline_dc": prob_metrics["M1_Baseline_DixonColes"]["BTTS"],
        "market_sharp_open_implied": prob_metrics["Market_SharpOpen"]["BTTS"],
    }

    return {
        "league_code": league_code,
        "oos_matches": int(len(wf_test_df)),
        "oos_seasons": sorted(wf_test_df["season_code"].astype(str).unique().tolist()),
        "active_oos_weeks": active_oos_weeks,
        "folds": fold_summaries,
        "probabilistic_metrics": {
            k: {m: prob_metrics[k][m] for m in ("ML", "AH", "OU25", "BTTS")}
            for k in ("Market_SharpOpen", "Market_SharpClose", "M1_Baseline_DixonColes", "M2_Enhanced_DC_Elo_ProxyXG", "M3_Hybrid_MarketBlend")
        },
        "execution": market_results,
        "btts": btts_summary,
    }


def main() -> int:
    logger.info("Loading canonical historical archive from Supabase (read-only)...")
    full_df = load_canonical_dataframe(var_era_only=True)
    eval_df = full_df[full_df["league_code"].isin(ALL_EVAL_LEAGUES)].copy().reset_index(drop=True)
    logger.info(
        "Loaded %d total canonical matches for 7 Phase 7B leagues (%s).",
        len(eval_df),
        ", ".join(ALL_EVAL_LEAGUES),
    )

    calibration_by_league: Dict[str, Any] = {}
    walkforward_by_league: Dict[str, Any] = {}

    for lg in ALL_EVAL_LEAGUES:
        ldf = eval_df[eval_df["league_code"] == lg].copy().reset_index(drop=True)
        if ldf.empty:
            logger.warning("No canonical matches found for %s!", lg)
            continue
        logger.info("=== [%s] Fitting independent Dixon-Coles MLE (%d matches) ===", lg, len(ldf))
        calibration_by_league[lg] = fit_independent_dixon_coles_mle(ldf)
        logger.info(
            "  [%s] gamma=%.4f (x%.3f), rho_mle=%.4f, live_rho=%.4f, lam3=%.4f, mean_goals=%.3f",
            lg,
            calibration_by_league[lg]["dc_gamma_home_adv"],
            calibration_by_league[lg]["dc_home_multiplier"],
            calibration_by_league[lg]["dc_rho_mle"],
            calibration_by_league[lg]["live_scanner_rho"],
            calibration_by_league[lg]["live_scanner_lam3"],
            calibration_by_league[lg]["mean_total_goals"],
        )

        logger.info("=== [%s] Running strictly independent 4-fold walk-forward OOS (2324..2627) ===", lg)
        walkforward_by_league[lg] = evaluate_single_league_walkforward(ldf, lg, n_boot=1000, seed=42)
        m4_ml = walkforward_by_league[lg]["execution"]["M4_TopDown_SharpOpen"]["ML"]
        m4_ah = walkforward_by_league[lg]["execution"]["M4_TopDown_SharpOpen"]["AH"]
        m4_ou = walkforward_by_league[lg]["execution"]["M4_TopDown_SharpOpen"]["OU25"]
        bt = walkforward_by_league[lg]["btts"]["m2_enhanced_calibrated"]
        logger.info(
            "  [%s] OOS ML: n=%d CLV=%s%% ROI=%+.2f%% p=%.4f MaxDD=%.2fu | AH: n=%d ROI=%+.2f%% | OU25: n=%d ROI=%+.2f%% | BTTS ECE=%.5f",
            lg,
            m4_ml["bets"],
            m4_ml["mean_clv_pct"],
            m4_ml["flat_yield_pct"],
            m4_ml["yield_p_value"],
            m4_ml["flat_max_dd_units"],
            m4_ah["bets"],
            m4_ah["flat_yield_pct"],
            m4_ou["bets"],
            m4_ou["flat_yield_pct"],
            bt["ece"],
        )

    artifact = {
        "phase": "7B",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "source": "football-data.co.uk CSVs via pipelines/archive/ (0 paid API calls)",
            "walkforward_folds": [
                {"train": tr, "val": va, "test": te} for tr, va, te in WF_FOLDS
            ],
            "primary_strategy": "M4_TopDown_SharpOpen @ market_max_open",
            "odds_band": [1.45, 4.50],
            "ev_band_pct": [2.0, 15.0],
            "bootstrap_iterations": 1000,
            "independent_per_league_fit": True,
        },
        "candidate_leagues": CANDIDATE_LEAGUES,
        "benchmark_leagues": BENCHMARK_LEAGUES,
        "independent_calibration": calibration_by_league,
        "walkforward_oos": walkforward_by_league,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    logger.info("Saved Phase 7B artifact to %s", OUTPUT_PATH)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
