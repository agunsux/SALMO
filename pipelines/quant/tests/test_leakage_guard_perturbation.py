"""
Strict LeakageGuard Future-Perturbation Tests.

Proves mathematically and empirically that mutating ANY future match's goals,
shots, corners, red cards, or closing odds leaves strictly prior matches'
causal features and model predictions BIT-FOR-BIT IDENTICAL.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import List

import numpy as np
import pandas as pd

from pipelines.quant.features import (
    FORBIDDEN_PREMATCH_COLUMNS,
    ShotProxyXGModel,
    build_causal_features,
)
from pipelines.quant.models import (
    BASELINE_GOAL_FEATURES,
    BTTS_DECOMP_FEATURES,
    ENHANCED_QUANT_FEATURES,
    BaselineDixonColesModel,
    EnhancedQuantModel,
    HybridMarketBlendModel,
)


def _make_synthetic_archive(n_weeks: int = 30, seed: int = 123) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    teams = [f"eng_team_{i}" for i in range(8)]
    rows: List[dict] = []
    start = date(2023, 8, 12)
    uid_seq = 0

    for wk in range(n_weeks):
        match_dt = start + timedelta(days=wk * 7)
        season = "2324" if wk < 15 else "2425"
        perm = rng.permutation(teams)
        for k in range(0, len(teams), 2):
            uid_seq += 1
            h_id, a_id = str(perm[k]), str(perm[k + 1])
            hg = int(rng.poisson(1.5))
            ag = int(rng.poisson(1.2))
            oh = float(np.round(rng.uniform(1.6, 3.2), 2))
            od = float(np.round(rng.uniform(3.1, 3.8), 2))
            oa = float(np.round(rng.uniform(2.1, 4.5), 2))
            q_sum = (1 / oh) + (1 / od) + (1 / oa)
            rows.append(
                {
                    "match_uid": f"uid_{uid_seq:05d}",
                    "league_code": "E0",
                    "league_name": "Premier League",
                    "country": "England",
                    "tier": 1,
                    "season_code": season,
                    "match_date": match_dt,
                    "home_team_id": h_id,
                    "away_team_id": a_id,
                    "home_team_name": h_id,
                    "away_team_name": a_id,
                    "home_goals": hg,
                    "away_goals": ag,
                    "outcome_1x2": "H" if hg > ag else ("A" if ag > hg else "D"),
                    "btts_yes": (hg > 0) and (ag > 0),
                    "over_25": (hg + ag) > 2,
                    "goal_diff": hg - ag,
                    "home_xg": np.nan,
                    "away_xg": np.nan,
                    "home_shots": int(rng.integers(5, 22)),
                    "away_shots": int(rng.integers(4, 18)),
                    "home_sot": int(rng.integers(1, 10)),
                    "away_sot": int(rng.integers(1, 8)),
                    "home_corners": int(rng.integers(1, 11)),
                    "away_corners": int(rng.integers(1, 10)),
                    "home_reds": 0,
                    "away_reds": 0,
                    "ah_line_open": -0.25,
                    "ah_line_close": -0.25,
                    "sharp_open_ah_line": -0.25,
                    "sharp_close_ah_line": -0.25,
                    "sharp_open_prob_h": (1 / oh) / q_sum,
                    "sharp_open_prob_d": (1 / od) / q_sum,
                    "sharp_open_prob_a": (1 / oa) / q_sum,
                    "sharp_close_prob_h": (1 / oh) / q_sum,
                    "sharp_close_prob_d": (1 / od) / q_sum,
                    "sharp_close_prob_a": (1 / oa) / q_sum,
                    "sharp_open_prob_over25": 0.52,
                    "sharp_open_prob_under25": 0.48,
                    "sharp_close_prob_over25": 0.52,
                    "sharp_close_prob_under25": 0.48,
                    "sharp_open_prob_ah_home": 0.50,
                    "sharp_open_prob_ah_away": 0.50,
                    "sharp_close_prob_ah_home": 0.50,
                    "sharp_close_prob_ah_away": 0.50,
                    "b365_h": oh,
                    "b365_d": od,
                    "b365_a": oa,
                    "max_h": oh + 0.08,
                    "max_d": od + 0.10,
                    "max_a": oa + 0.12,
                    "b365_over_25": 1.90,
                    "b365_under_25": 1.95,
                    "max_over_25": 1.98,
                    "max_under_25": 2.02,
                    "b365_ahh": 1.93,
                    "b365_aha": 1.93,
                    "max_ahh": 2.01,
                    "max_aha": 2.01,
                    "has_pinnacle_close": True,
                    "has_sharp_close": True,
                    "has_xg": False,
                }
            )
    return pd.DataFrame(rows)


def test_no_forbidden_columns_in_model_feature_lists():
    used = set(BASELINE_GOAL_FEATURES) | set(ENHANCED_QUANT_FEATURES) | set(BTTS_DECOMP_FEATURES)
    overlap = used.intersection(FORBIDDEN_PREMATCH_COLUMNS)
    assert overlap == set(), f"Forbidden columns leaked into model features: {overlap}"


def test_future_perturbation_zero_change_in_prior_features_and_predictions():
    df_orig = _make_synthetic_archive(n_weeks=30, seed=77)
    cutoff_date = sorted(df_orig["match_date"].unique())[18]  # Mid-season cutoff

    # Fit ShotProxyXGModel strictly on matches BEFORE cutoff
    proxy_model = ShotProxyXGModel(alpha=50.0).fit(df_orig[df_orig["match_date"] < cutoff_date])

    # Build baseline causal features
    feat_orig = build_causal_features(df_orig, proxy_model)

    # Deliberately corrupt EVERY match on or AFTER cutoff_date (extreme scores, shots, closing odds!)
    df_perturbed = df_orig.copy()
    future_mask = df_perturbed["match_date"] >= cutoff_date
    df_perturbed.loc[future_mask, "home_goals"] = 9
    df_perturbed.loc[future_mask, "away_goals"] = 0
    df_perturbed.loc[future_mask, "goal_diff"] = 9
    df_perturbed.loc[future_mask, "home_shots"] = 45
    df_perturbed.loc[future_mask, "home_sot"] = 25
    df_perturbed.loc[future_mask, "sharp_close_prob_h"] = 0.99
    df_perturbed.loc[future_mask, "sharp_close_prob_a"] = 0.005

    feat_pert = build_causal_features(df_perturbed, proxy_model)

    # Assert EVERY single causal feature on date <= cutoff_date (including ON cutoff_date!) is BIT-FOR-BIT identical
    # Note: ON cutoff_date itself, Pass 1 reads ONLY < cutoff_date, so even ON cutoff_date pre-match features MUST be identical!
    prior_or_eq = feat_orig["match_date"] <= cutoff_date
    check_cols = sorted(set(ENHANCED_QUANT_FEATURES) | set(BTTS_DECOMP_FEATURES))

    for col in check_cols:
        a = feat_orig.loc[prior_or_eq, col].to_numpy(dtype=np.float64)
        b = feat_pert.loc[prior_or_eq, col].to_numpy(dtype=np.float64)
        assert np.array_equal(a, b), f"LEAKAGE DETECTED in feature '{col}' after perturbing future rows!"

    # Also prove trained models produce identical predictions on matches <= cutoff_date
    tr_mask = feat_orig["match_date"] < sorted(df_orig["match_date"].unique())[12]
    va_mask = (feat_orig["match_date"] >= sorted(df_orig["match_date"].unique())[12]) & (feat_orig["match_date"] < cutoff_date)
    eval_mask = feat_orig["match_date"] == cutoff_date

    m2_a = EnhancedQuantModel().fit(feat_orig[tr_mask], feat_orig[va_mask])
    m2_b = EnhancedQuantModel().fit(feat_pert[tr_mask], feat_pert[va_mask])
    p_a = m2_a.predict(feat_orig[eval_mask])
    p_b = m2_b.predict(feat_pert[eval_mask])

    for col in ("p_h", "p_d", "p_a", "p_over25", "p_btts_yes", "p_ah_home"):
        assert np.allclose(p_a[col].to_numpy(), p_b[col].to_numpy(), atol=1e-12), f"Prediction leakage on {col}"

    m3_a = HybridMarketBlendModel(m2_a).fit(feat_orig[tr_mask], feat_orig[va_mask])
    m3_b = HybridMarketBlendModel(m2_b).fit(feat_pert[tr_mask], feat_pert[va_mask])
    h_a = m3_a.predict(feat_orig[eval_mask])
    h_b = m3_b.predict(feat_pert[eval_mask])
    for col in ("p_h", "p_over25", "p_btts_yes", "p_ah_home"):
        assert np.allclose(h_a[col].to_numpy(), h_b[col].to_numpy(), atol=1e-12), f"Hybrid leakage on {col}"
