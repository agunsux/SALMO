"""
SALMO / HandicapLab — Phase 3 Model Zoo (4-Market Score-Matrix & Hybrid Blending).

Models implemented on identical canonical 4-market probability interface:
  - Model 0: MarketBaselineModel (`SharpOpen` & `SharpClose`)
  - Model 1: BaselineDixonColesModel (Salmo v0.8 mirror: actual-goals Poisson + DC rho)
  - Model 2: EnhancedQuantModel (`DC-Elo-ProxyXG-Biv` + Dedicated BTTS Decomposition
             + Per-Market Independent Beta/Temperature Calibration fit strictly on val_df)
  - Model 3: HybridMarketBlendModel (Log-Linear Opinion Pool blending Model 2 + SharpOpen,
             with weights w_{tier, market, regime} optimized strictly on val_df)

All feature matrices are guarded against FORBIDDEN_PREMATCH_COLUMNS.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from sklearn.linear_model import LogisticRegression, PoissonRegressor
from sklearn.preprocessing import StandardScaler

from pipelines.quant.features import FORBIDDEN_PREMATCH_COLUMNS
from pipelines.quant.score_matrix import (
    AH5OutcomeProbs,
    derive_4_markets_from_matrix,
    dixon_coles_matrix,
    invert_market_prior_to_btts,
)

# Feature sets — strictly pre-match causal columns only!
BASELINE_GOAL_FEATURES: List[str] = [
    "home_att_exp",
    "home_def_exp",
    "away_att_exp",
    "away_def_exp",
    "league_prior_home_goals",
    "league_prior_away_goals",
]

ENHANCED_QUANT_FEATURES: List[str] = [
    "elo_diff",
    "home_elo",
    "away_elo",
    "home_att_exp",
    "home_def_exp",
    "away_att_exp",
    "away_def_exp",
    "home_xg_att_exp",
    "home_xg_def_exp",
    "away_xg_att_exp",
    "away_xg_def_exp",
    "home_venue_gf10",
    "home_venue_ga10",
    "away_venue_gf10",
    "away_venue_ga10",
    "home_venue_xg_for10",
    "home_venue_xg_ag10",
    "away_venue_xg_for10",
    "away_venue_xg_ag10",
    "home_xg_for5",
    "home_xg_ag5",
    "away_xg_for5",
    "away_xg_ag5",
    "home_xg_for20",
    "away_xg_for20",
    "home_sot_for10",
    "home_sot_ag10",
    "away_sot_for10",
    "away_sot_ag10",
    "home_ppg10",
    "away_ppg10",
    "rest_diff",
    "home_fatigue",
    "away_fatigue",
    "league_prior_home_goals",
    "league_prior_away_goals",
    "tier",
]

BTTS_DECOMP_FEATURES: List[str] = [
    "home_scoring_rate10",
    "home_conceding_rate10",
    "away_scoring_rate10",
    "away_conceding_rate10",
    "home_cs_rate10",
    "away_cs_rate10",
    "elo_abs_diff",
    "home_xg_att_exp",
    "away_xg_att_exp",
    "home_xg_def_exp",
    "away_xg_def_exp",
    "home_venue_xg_for10",
    "away_venue_xg_for10",
    "league_prior_btts_rate",
    "tier",
]

# Static LeakageGuard assertion at import time
for _col in set(BASELINE_GOAL_FEATURES) | set(ENHANCED_QUANT_FEATURES) | set(BTTS_DECOMP_FEATURES):
    assert _col not in FORBIDDEN_PREMATCH_COLUMNS, f"LeakageGuard violation: {_col} is forbidden!"


def _extract_feature_matrix(df: pd.DataFrame, cols: Sequence[str]) -> np.ndarray:
    for c in cols:
        if c in FORBIDDEN_PREMATCH_COLUMNS:
            raise ValueError(f"LeakageGuard blocked forbidden feature column: {c}")
    X = df[list(cols)].apply(pd.to_numeric, errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)
    return X


def _clip_prob(p: np.ndarray, eps: float = 1e-4) -> np.ndarray:
    return np.clip(p, eps, 1.0 - eps)


def _logit(p: np.ndarray) -> np.ndarray:
    pc = _clip_prob(p, 1e-5)
    return np.log(pc / (1.0 - pc))


def _rescale_ah5_to_target_prob(
    p_fw: float,
    p_hw: float,
    p_push: float,
    p_hl: float,
    p_fl: float,
    target_fair_prob: float,
) -> Tuple[float, float, float, float, float]:
    """
    Preserve exact push mass while smoothly rescaling (fw, hw) vs (hl, fl)
    so the 5-outcome distribution has exact fair_cover_prob == target_fair_prob.
    """
    p_target = max(0.02, min(0.98, float(target_fair_prob)))
    non_push = max(1e-6, 1.0 - p_push)
    # Split half-win / half-loss mass proportionally to original matrix structure
    old_win_mass = p_fw + p_hw
    old_loss_mass = p_hl + p_fl
    hw_share = (p_hw / old_win_mass) if old_win_mass > 1e-9 else 0.0
    hl_share = (p_hl / old_loss_mass) if old_loss_mass > 1e-9 else 0.0

    # We want (new_fw + 0.5*new_hw) / ((new_fw + 0.5*new_hw) + (new_fl + 0.5*new_hl)) = p_target
    # Let W = new_fw + new_hw, L = non_push - W.
    # p_eff = W * (1 - 0.5 * hw_share) = W * c_w
    # q_eff = (non_push - W) * (1 - 0.5 * hl_share) = (non_push - W) * c_l
    c_w = 1.0 - 0.5 * hw_share
    c_l = 1.0 - 0.5 * hl_share
    denom = p_target * c_l + (1.0 - p_target) * c_w
    w_new = (p_target * c_l * non_push) / max(denom, 1e-9)
    l_new = max(0.0, non_push - w_new)
    return (
        w_new * (1.0 - hw_share),
        w_new * hw_share,
        p_push,
        l_new * hl_share,
        l_new * (1.0 - hl_share),
    )


class BetaBinaryCalibrator:
    """
    Smooth Beta Calibration (Kull et al., 2017): fits logistic regression on [log(p), -log(1-p)].
    Strictly avoids staircase overfitting of Isotonic Regression while fixing both slope and intercept bias.
    """

    def __init__(self, c_reg: float = 2.0):
        self._lr = LogisticRegression(C=c_reg, max_iter=500)
        self._fitted = False

    def fit(self, probs: np.ndarray, y_true: np.ndarray) -> "BetaBinaryCalibrator":
        mask = np.isfinite(probs) & np.isfinite(y_true)
        if np.sum(mask) < 60 or len(np.unique(y_true[mask])) < 2:
            self._fitted = False
            return self
        p = _clip_prob(probs[mask], 1e-4)
        X = np.column_stack([np.log(p), -np.log(1.0 - p)])
        self._lr.fit(X, y_true[mask].astype(int))
        # Ensure positive monotonicity (reject inverted slope on tiny/degenerate samples)
        if float(self._lr.coef_[0, 0] + self._lr.coef_[0, 1]) <= 0.0:
            self._fitted = False
            return self
        self._fitted = True
        return self

    def transform(self, probs: np.ndarray) -> np.ndarray:
        if not self._fitted:
            return np.clip(probs, 1e-4, 1.0 - 1e-4)
        out = np.full(len(probs), np.nan, dtype=np.float64)
        mask = np.isfinite(probs)
        if np.any(mask):
            p = _clip_prob(probs[mask], 1e-4)
            X = np.column_stack([np.log(p), -np.log(1.0 - p)])
            out[mask] = np.clip(self._lr.predict_proba(X)[:, 1], 1e-4, 1.0 - 1e-4)
        return out


class MultinomialTempCalibrator:
    """Temperature + Intercept calibration for 3-way 1X2 probabilities minimizing multiclass Log-Loss."""

    def __init__(self) -> None:
        self.temp = 1.0
        self.bias = np.zeros(3, dtype=np.float64)
        self._fitted = False

    @staticmethod
    def _apply(probs: np.ndarray, temp: float, bias: np.ndarray) -> np.ndarray:
        lp = np.log(np.clip(probs, 1e-6, 1.0))
        logits = temp * lp + bias[None, :]
        logits = logits - np.max(logits, axis=1, keepdims=True)
        ex = np.exp(logits)
        return ex / np.sum(ex, axis=1, keepdims=True)

    def fit(self, probs: np.ndarray, y_idx: np.ndarray) -> "MultinomialTempCalibrator":
        mask = np.isfinite(y_idx) & np.all(np.isfinite(probs), axis=1)
        if np.sum(mask) < 80:
            self._fitted = False
            return self
        p = probs[mask]
        y = y_idx[mask].astype(int)

        def nll(theta: np.ndarray) -> float:
            t = float(theta[0])
            b = np.array([theta[1], theta[2], 0.0], dtype=np.float64)
            cal = self._apply(p, t, b)
            ll = -np.mean(np.log(np.clip(cal[np.arange(len(y)), y], 1e-7, 1.0)))
            # Mild L2 regularization toward identity (T=1, b=0)
            reg = 0.002 * ((t - 1.0) ** 2 + theta[1] ** 2 + theta[2] ** 2)
            return float(ll + reg)

        res = minimize(nll, x0=np.array([1.0, 0.0, 0.0]), bounds=[(0.3, 2.5), (-0.6, 0.6), (-0.6, 0.6)])
        if res.success:
            self.temp = float(res.x[0])
            self.bias = np.array([res.x[1], res.x[2], 0.0], dtype=np.float64)
            self._fitted = True
        return self

    def transform(self, probs: np.ndarray) -> np.ndarray:
        if not self._fitted:
            return probs
        return self._apply(probs, self.temp, self.bias)


def _predict_from_lambdas(
    df: pd.DataFrame,
    lam_h: np.ndarray,
    lam_a: np.ndarray,
    league_params: Dict[str, Tuple[float, float]],
    default_params: Tuple[float, float] = (-0.05, 0.0),
) -> pd.DataFrame:
    """Vectorized wrapper converting (lam_h, lam_a, rho, lam_3) into coherent 4-market dataframe."""
    n = len(df)
    leagues = df["league_code"].astype(str).to_numpy()
    ah_lines = (
        pd.to_numeric(df["sharp_open_ah_line"], errors="coerce")
        .fillna(pd.to_numeric(df["ah_line_open"], errors="coerce"))
        .fillna(pd.to_numeric(df["sharp_close_ah_line"], errors="coerce"))
        .to_numpy(dtype=np.float64)
    )

    records: List[Dict[str, float]] = []
    for i in range(n):
        rho, lam_3 = league_params.get(leagues[i], default_params)
        mat = dixon_coles_matrix(float(lam_h[i]), float(lam_a[i]), rho=rho, lam_3=lam_3)
        ah_l = float(ah_lines[i]) if math.isfinite(ah_lines[i]) else None
        rec = derive_4_markets_from_matrix(mat, ah_home_line=ah_l)
        rec["lam_h"] = float(lam_h[i])
        rec["lam_a"] = float(lam_a[i])
        records.append(rec)

    return pd.DataFrame(records, index=df.index)


def _fit_league_dc_biv_params(
    df: pd.DataFrame,
    lam_h: np.ndarray,
    lam_a: np.ndarray,
    fit_bivariate: bool = False,
) -> Dict[str, Tuple[float, float]]:
    """Estimate (rho, lam_3) per league strictly on training set via score-matrix NLL."""
    hg = df["home_goals"].to_numpy(dtype=int)
    ag = df["away_goals"].to_numpy(dtype=int)
    leagues = df["league_code"].astype(str).to_numpy()
    out: Dict[str, Tuple[float, float]] = {}

    for lg in np.unique(leagues):
        idx = np.where(leagues == lg)[0]
        if len(idx) < 80:
            out[str(lg)] = (-0.05, 0.0)
            continue
        # Subsample deterministically if huge for fast MLE
        if len(idx) > 800:
            idx = idx[-800:]

        lh_s, la_s, hg_s, ag_s = lam_h[idx], lam_a[idx], np.minimum(hg[idx], 10), np.minimum(ag[idx], 10)

        if not fit_bivariate:
            def nll_rho(rho_val: float) -> float:
                tot = 0.0
                for j in range(len(idx)):
                    m = dixon_coles_matrix(lh_s[j], la_s[j], rho=rho_val, lam_3=0.0)
                    tot -= math.log(max(float(m[hg_s[j], ag_s[j]]), 1e-9))
                return tot / len(idx) + 0.05 * (rho_val + 0.05) ** 2

            res = minimize_scalar(nll_rho, bounds=(-0.18, 0.12), method="bounded")
            out[str(lg)] = (round(float(res.x), 4), 0.0)
        else:
            def nll_both(params: np.ndarray) -> float:
                rho_val, l3_val = float(params[0]), float(params[1])
                tot = 0.0
                for j in range(len(idx)):
                    m = dixon_coles_matrix(lh_s[j], la_s[j], rho=rho_val, lam_3=l3_val)
                    tot -= math.log(max(float(m[hg_s[j], ag_s[j]]), 1e-9))
                return tot / len(idx) + 0.05 * ((rho_val + 0.05) ** 2 + l3_val ** 2)

            res = minimize(
                nll_both,
                x0=np.array([-0.05, 0.03]),
                bounds=[(-0.18, 0.12), (0.0, 0.22)],
                method="L-BFGS-B",
            )
            out[str(lg)] = (round(float(res.x[0]), 4), round(float(res.x[1]), 4))

    return out


def fit_live_league_params(code: str, history) -> Tuple[float, float]:
    """Fit live correlation on completed matches with strictly pre-match Elo/goal means."""
    from collections import defaultdict, deque

    elo = defaultdict(lambda: 1500.0)
    goals = deque(maxlen=400)
    targets, home_rates, away_rates = [], [], []
    for home, away, hg, ag, *_ in history:
        if len(goals) >= 60:
            mu = sum(goals) / len(goals)
            share = min(0.75, max(0.25, 1 / (1 + 10 ** ((elo[away] - elo[home] - 65) / 700))))
            targets.append((code, hg, ag))
            home_rates.append(mu * share)
            away_rates.append(mu * (1 - share))
        expect = 1 / (1 + 10 ** ((elo[away] - elo[home] - 65) / 400))
        change = 20 * ((1 if hg > ag else 0.5 if hg == ag else 0) - expect)
        elo[home] += change
        elo[away] -= change
        goals.append(hg + ag)
    if not targets:
        return -0.05, 0.0  # quant model's sparse-history prior, not a fitted estimate
    return _fit_league_dc_biv_params(
        pd.DataFrame(targets, columns=["league_code", "home_goals", "away_goals"]),
        np.asarray(home_rates), np.asarray(away_rates), fit_bivariate=True,
    )[code]


class MarketBaselineModel:
    """Model 0: De-vigged Unified Sharp Opening (`open`) or Closing (`close`) Market Baseline."""

    def __init__(self, mode: str = "open"):
        assert mode in {"open", "close"}
        self.mode = mode
        self.name = f"Market_{'SharpOpen' if mode == 'open' else 'SharpClose'}"

    def fit(self, train_df: pd.DataFrame, val_df: Optional[pd.DataFrame] = None) -> "MarketBaselineModel":
        return self

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        prefix = "sharp_open" if self.mode == "open" else "sharp_close"
        ph = pd.to_numeric(df[f"{prefix}_prob_h"], errors="coerce").to_numpy(dtype=np.float64)
        pd_ = pd.to_numeric(df[f"{prefix}_prob_d"], errors="coerce").to_numpy(dtype=np.float64)
        pa = pd.to_numeric(df[f"{prefix}_prob_a"], errors="coerce").to_numpy(dtype=np.float64)
        p_o25 = pd.to_numeric(df[f"{prefix}_prob_over25"], errors="coerce").to_numpy(dtype=np.float64)
        p_u25 = pd.to_numeric(df[f"{prefix}_prob_under25"], errors="coerce").to_numpy(dtype=np.float64)
        p_ahh = pd.to_numeric(df[f"{prefix}_prob_ah_home"], errors="coerce").to_numpy(dtype=np.float64)
        p_aha = pd.to_numeric(df[f"{prefix}_prob_ah_away"], errors="coerce").to_numpy(dtype=np.float64)

        btts = np.array(
            [
                invert_market_prior_to_btts(ph[i], pd_[i], pa[i], p_o25[i] if math.isfinite(p_o25[i]) else None)
                if math.isfinite(ph[i])
                else np.nan
                for i in range(len(df))
            ],
            dtype=np.float64,
        )

        return pd.DataFrame(
            {
                "p_h": ph,
                "p_d": pd_,
                "p_a": pa,
                "p_over25": p_o25,
                "p_under25": p_u25,
                "p_btts_yes": btts,
                "p_btts_no": 1.0 - btts,
                "p_ah_home": p_ahh,
                "p_ah_away": p_aha,
            },
            index=df.index,
        )


class BaselineDixonColesModel:
    """Model 1: Salmo v0.8 Mirror (actual-goals time-decayed Poisson + Dixon-Coles rho)."""

    name = "M1_Baseline_DixonColes"

    def __init__(self, alpha: float = 0.05):
        self.alpha = alpha
        self._scaler = StandardScaler()
        self._reg_h = PoissonRegressor(alpha=alpha, max_iter=500)
        self._reg_a = PoissonRegressor(alpha=alpha, max_iter=500)
        self._league_params: Dict[str, Tuple[float, float]] = {}

    def fit(self, train_df: pd.DataFrame, val_df: Optional[pd.DataFrame] = None) -> "BaselineDixonColesModel":
        X = self._scaler.fit_transform(_extract_feature_matrix(train_df, BASELINE_GOAL_FEATURES))
        yh = train_df["home_goals"].to_numpy(dtype=np.float64)
        ya = train_df["away_goals"].to_numpy(dtype=np.float64)
        self._reg_h.fit(X, yh)
        self._reg_a.fit(X, ya)
        lh = np.clip(self._reg_h.predict(X), 0.15, 4.5)
        la = np.clip(self._reg_a.predict(X), 0.15, 4.5)
        self._league_params = _fit_league_dc_biv_params(train_df, lh, la, fit_bivariate=False)
        return self

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        X = self._scaler.transform(_extract_feature_matrix(df, BASELINE_GOAL_FEATURES))
        lh = np.clip(self._reg_h.predict(X), 0.15, 4.5)
        la = np.clip(self._reg_a.predict(X), 0.15, 4.5)
        return _predict_from_lambdas(df, lh, la, self._league_params)


class EnhancedQuantModel:
    """
    Model 2: DC-Elo-ProxyXG-Biv + Dedicated BTTS Decomposition + Per-Market Post-Hoc Calibration.
    - Goal intensities driven by Dynamic Elo, Proxy-xG, venue form, SOT, rest/fatigue.
    - Joint score matrix fits per-league Dixon-Coles rho + Bivariate Poisson covariance lam_3.
    - Dedicated BTTS meta-model decomposes scoring & clean-sheet rates vs score-matrix BTTS.
    - Independent post-hoc calibration (Temperature-Softmax for ML; Beta Calibration for OU, BTTS, AH)
      fit strictly on `val_df` to eliminate miscalibration with zero look-ahead.
    """

    name = "M2_Enhanced_DC_Elo_ProxyXG"

    def __init__(self, alpha: float = 0.08):
        self.alpha = alpha
        self._scaler = StandardScaler()
        self._reg_h = PoissonRegressor(alpha=alpha, max_iter=600)
        self._reg_a = PoissonRegressor(alpha=alpha, max_iter=600)
        self._league_params: Dict[str, Tuple[float, float]] = {}

        # Dedicated BTTS meta-model
        self._btts_scaler = StandardScaler()
        self._btts_clf = LogisticRegression(C=0.5, max_iter=500)
        self._use_btts_decomp = True

        # Per-market independent calibrators (fit strictly on val_df!)
        self._cal_ml = MultinomialTempCalibrator()
        self._cal_ou = BetaBinaryCalibrator(c_reg=2.0)
        self._cal_btts = BetaBinaryCalibrator(c_reg=2.0)
        self._cal_ah = BetaBinaryCalibrator(c_reg=2.0)

    def _predict_raw_matrix(self, df: pd.DataFrame) -> pd.DataFrame:
        X = self._scaler.transform(_extract_feature_matrix(df, ENHANCED_QUANT_FEATURES))
        lh = np.clip(self._reg_h.predict(X), 0.15, 4.5)
        la = np.clip(self._reg_a.predict(X), 0.15, 4.5)
        return _predict_from_lambdas(df, lh, la, self._league_params)

    def _btts_design(self, df: pd.DataFrame, matrix_btts: np.ndarray) -> np.ndarray:
        base_x = _extract_feature_matrix(df, BTTS_DECOMP_FEATURES)
        return np.column_stack([_logit(matrix_btts), base_x])

    def fit(self, train_df: pd.DataFrame, val_df: Optional[pd.DataFrame] = None) -> "EnhancedQuantModel":
        X_tr = self._scaler.fit_transform(_extract_feature_matrix(train_df, ENHANCED_QUANT_FEATURES))
        yh = train_df["home_goals"].to_numpy(dtype=np.float64)
        ya = train_df["away_goals"].to_numpy(dtype=np.float64)
        self._reg_h.fit(X_tr, yh)
        self._reg_a.fit(X_tr, ya)

        lh_tr = np.clip(self._reg_h.predict(X_tr), 0.15, 4.5)
        la_tr = np.clip(self._reg_a.predict(X_tr), 0.15, 4.5)
        self._league_params = _fit_league_dc_biv_params(train_df, lh_tr, la_tr, fit_bivariate=True)

        # Fit dedicated BTTS decomposition classifier strictly on train_df
        raw_tr = _predict_from_lambdas(train_df, lh_tr, la_tr, self._league_params)
        X_btts_tr = self._btts_scaler.fit_transform(
            self._btts_design(train_df, raw_tr["p_btts_yes"].to_numpy(dtype=np.float64))
        )
        y_btts_tr = train_df["btts_yes"].astype(int).to_numpy()
        self._btts_clf.fit(X_btts_tr, y_btts_tr)

        # Fit independent per-market calibrators strictly on val_df (never train_df or test_df!)
        if val_df is not None and len(val_df) >= 100:
            raw_val = self._predict_raw_matrix(val_df)

            # 1. ML 3-way calibration
            y_ml_val = val_df["outcome_1x2"].map({"H": 0, "D": 1, "A": 2}).to_numpy(dtype=float)
            p_ml_val = raw_val[["p_h", "p_d", "p_a"]].to_numpy(dtype=np.float64)
            self._cal_ml.fit(p_ml_val, y_ml_val)

            # 2. OU 2.5 calibration
            y_ou_val = val_df["over_25"].astype(float).to_numpy()
            self._cal_ou.fit(raw_val["p_over25"].to_numpy(dtype=np.float64), y_ou_val)

            # 3. Compare Score-Matrix BTTS vs Dedicated BTTS Decomp on val_df, then calibrate winner
            X_btts_val = self._btts_scaler.transform(
                self._btts_design(val_df, raw_val["p_btts_yes"].to_numpy(dtype=np.float64))
            )
            p_btts_decomp = self._btts_clf.predict_proba(X_btts_val)[:, 1]
            p_btts_mat = raw_val["p_btts_yes"].to_numpy(dtype=np.float64)
            y_btts_val = val_df["btts_yes"].astype(float).to_numpy()

            bs_mat = float(np.mean((p_btts_mat - y_btts_val) ** 2))
            bs_dec = float(np.mean((p_btts_decomp - y_btts_val) ** 2))
            self._use_btts_decomp = bs_dec <= bs_mat
            chosen_btts = p_btts_decomp if self._use_btts_decomp else p_btts_mat
            self._cal_btts.fit(chosen_btts, y_btts_val)

            # 4. AH calibration using non-push settled binary labels on val_df
            ah_lines = (
                pd.to_numeric(val_df["sharp_open_ah_line"], errors="coerce")
                .fillna(pd.to_numeric(val_df["ah_line_open"], errors="coerce"))
                .to_numpy(dtype=np.float64)
            )
            gd_val = val_df["goal_diff"].to_numpy(dtype=np.float64)
            # Effective binary label: 1 if home covers full/half, 0 if home loses full/half, NaN on exact push
            adj = gd_val + ah_lines
            y_ah_val = np.where(np.abs(adj) < 1e-6, np.nan, (adj > 0).astype(float))
            self._cal_ah.fit(raw_val["p_ah_home"].to_numpy(dtype=np.float64), y_ah_val)

        return self

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        out = self._predict_raw_matrix(df).copy()

        # Store raw matrix BTTS and dedicated decomposition BTTS for explicit comparison
        p_btts_mat = out["p_btts_yes"].to_numpy(dtype=np.float64)
        X_btts = self._btts_scaler.transform(self._btts_design(df, p_btts_mat))
        p_btts_decomp = self._btts_clf.predict_proba(X_btts)[:, 1]
        out["p_btts_matrix_yes"] = p_btts_mat
        out["p_btts_decomp_yes"] = p_btts_decomp

        # Apply independent per-market calibrators
        p_ml_cal = self._cal_ml.transform(out[["p_h", "p_d", "p_a"]].to_numpy(dtype=np.float64))
        out["p_h"] = p_ml_cal[:, 0]
        out["p_d"] = p_ml_cal[:, 1]
        out["p_a"] = p_ml_cal[:, 2]

        p_ou_cal = self._cal_ou.transform(out["p_over25"].to_numpy(dtype=np.float64))
        out["p_over25"] = p_ou_cal
        out["p_under25"] = 1.0 - p_ou_cal

        btts_base = p_btts_decomp if self._use_btts_decomp else p_btts_mat
        p_btts_cal = self._cal_btts.transform(btts_base)
        out["p_btts_yes"] = p_btts_cal
        out["p_btts_no"] = 1.0 - p_btts_cal

        p_ah_cal = self._cal_ah.transform(out["p_ah_home"].to_numpy(dtype=np.float64))
        out["p_ah_home"] = p_ah_cal
        out["p_ah_away"] = 1.0 - p_ah_cal

        # Rescale 5-outcome AH distributions coherently to match calibrated p_ah_home
        if "ah_home_p_fw" in out.columns:
            fw_h, hw_h, pu_h, hl_h, fl_h = [], [], [], [], []
            fw_a, hw_a, pu_a, hl_a, fl_a = [], [], [], [], []
            for i in range(len(out)):
                p_tgt = float(p_ah_cal[i])
                if math.isfinite(p_tgt) and math.isfinite(out["ah_home_p_fw"].iloc[i]):
                    r_h = _rescale_ah5_to_target_prob(
                        float(out["ah_home_p_fw"].iloc[i]),
                        float(out["ah_home_p_hw"].iloc[i]),
                        float(out["ah_home_p_push"].iloc[i]),
                        float(out["ah_home_p_hl"].iloc[i]),
                        float(out["ah_home_p_fl"].iloc[i]),
                        p_tgt,
                    )
                    r_a = _rescale_ah5_to_target_prob(
                        float(out["ah_away_p_fw"].iloc[i]),
                        float(out["ah_away_p_hw"].iloc[i]),
                        float(out["ah_away_p_push"].iloc[i]),
                        float(out["ah_away_p_hl"].iloc[i]),
                        float(out["ah_away_p_fl"].iloc[i]),
                        1.0 - p_tgt,
                    )
                else:
                    r_h = (np.nan, np.nan, np.nan, np.nan, np.nan)
                    r_a = (np.nan, np.nan, np.nan, np.nan, np.nan)
                fw_h.append(r_h[0]); hw_h.append(r_h[1]); pu_h.append(r_h[2]); hl_h.append(r_h[3]); fl_h.append(r_h[4])
                fw_a.append(r_a[0]); hw_a.append(r_a[1]); pu_a.append(r_a[2]); hl_a.append(r_a[3]); fl_a.append(r_a[4])

            out["ah_home_p_fw"] = fw_h; out["ah_home_p_hw"] = hw_h; out["ah_home_p_push"] = pu_h; out["ah_home_p_hl"] = hl_h; out["ah_home_p_fl"] = fl_h
            out["ah_away_p_fw"] = fw_a; out["ah_away_p_hw"] = hw_a; out["ah_away_p_push"] = pu_a; out["ah_away_p_hl"] = hl_a; out["ah_away_p_fl"] = fl_a

        return out


def log_linear_pool_binary(p_model: np.ndarray, p_market: np.ndarray, w: float) -> np.ndarray:
    """Log-linear opinion pool: P_blend(1) proportional to p_m^w * p_mkt^(1-w)."""
    pm = _clip_prob(p_model, 1e-5)
    pk = _clip_prob(p_market, 1e-5)
    a = (pm ** w) * (pk ** (1.0 - w))
    b = ((1.0 - pm) ** w) * ((1.0 - pk) ** (1.0 - w))
    return a / (a + b)


def log_linear_pool_3way(p_model: np.ndarray, p_market: np.ndarray, w: float) -> np.ndarray:
    pm = np.clip(p_model, 1e-5, 1.0)
    pk = np.clip(p_market, 1e-5, 1.0)
    raw = (pm ** w) * (pk ** (1.0 - w))
    return raw / np.sum(raw, axis=1, keepdims=True)


class HybridMarketBlendModel:
    """
    Model 3: Log-Linear Opinion Pool blending Model 2 (`EnhancedQuantModel`) with `SharpOpen`:
        P_blend(y) propto P_model(y)^{w_{tier, market, regime}} * P_sharp_open(y)^{1 - w_{tier, market, regime}}
    Weights w are optimized strictly on `val_df` per `(tier, market, regime)` with fallback shrinkage.
    """

    name = "M3_Hybrid_MarketBlend"

    def __init__(self, base_model: EnhancedQuantModel, max_w: float = 0.85):
        self.base_model = base_model
        self.max_w = max_w
        self.market_open = MarketBaselineModel(mode="open")
        self.weights: Dict[Tuple[int, str, str], float] = {}
        self.global_weights: Dict[Tuple[int, str], float] = {}

    def _opt_binary_weight(self, pm: np.ndarray, pk: np.ndarray, y: np.ndarray) -> float:
        mask = np.isfinite(pm) & np.isfinite(pk) & np.isfinite(y)
        if np.sum(mask) < 40:
            return 0.25
        pm_v, pk_v, y_v = pm[mask], pk[mask], y[mask]

        def loss(w: float) -> float:
            pb = log_linear_pool_binary(pm_v, pk_v, w)
            ll = -np.mean(y_v * np.log(_clip_prob(pb, 1e-6)) + (1.0 - y_v) * np.log(_clip_prob(1.0 - pb, 1e-6)))
            return float(ll)

        res = minimize_scalar(loss, bounds=(0.0, self.max_w), method="bounded")
        return round(float(res.x), 4)

    def _opt_3way_weight(self, pm: np.ndarray, pk: np.ndarray, y_idx: np.ndarray) -> float:
        mask = np.isfinite(y_idx) & np.all(np.isfinite(pm), axis=1) & np.all(np.isfinite(pk), axis=1)
        if np.sum(mask) < 50:
            return 0.20
        pm_v, pk_v, y_v = pm[mask], pk[mask], y_idx[mask].astype(int)

        def loss(w: float) -> float:
            pb = log_linear_pool_3way(pm_v, pk_v, w)
            return float(-np.mean(np.log(np.clip(pb[np.arange(len(y_v)), y_v], 1e-6, 1.0))))

        res = minimize_scalar(loss, bounds=(0.0, self.max_w), method="bounded")
        return round(float(res.x), 4)

    def fit(self, train_df: pd.DataFrame, val_df: Optional[pd.DataFrame] = None) -> "HybridMarketBlendModel":
        if val_df is None or len(val_df) < 100:
            return self

        p_mod = self.base_model.predict(val_df)
        p_mkt = self.market_open.predict(val_df)

        y_ml = val_df["outcome_1x2"].map({"H": 0, "D": 1, "A": 2}).to_numpy(dtype=float)
        y_ou = val_df["over_25"].astype(float).to_numpy()
        y_btts = val_df["btts_yes"].astype(float).to_numpy()

        ah_lines = (
            pd.to_numeric(val_df["sharp_open_ah_line"], errors="coerce")
            .fillna(pd.to_numeric(val_df["ah_line_open"], errors="coerce"))
            .to_numpy(dtype=np.float64)
        )
        adj = val_df["goal_diff"].to_numpy(dtype=np.float64) + ah_lines
        y_ah = np.where(np.abs(adj) < 1e-6, np.nan, (adj > 0).astype(float))

        tiers = val_df["tier"].to_numpy(dtype=int)
        regimes = val_df["regime"].astype(str).to_numpy()

        for tier in sorted(set(tiers)):
            t_mask = tiers == tier
            # Tier-level baseline weights per market
            w_ml_g = self._opt_3way_weight(
                p_mod.loc[t_mask, ["p_h", "p_d", "p_a"]].to_numpy(),
                p_mkt.loc[t_mask, ["p_h", "p_d", "p_a"]].to_numpy(),
                y_ml[t_mask],
            )
            w_ou_g = self._opt_binary_weight(
                p_mod.loc[t_mask, "p_over25"].to_numpy(),
                p_mkt.loc[t_mask, "p_over25"].to_numpy(),
                y_ou[t_mask],
            )
            w_btts_g = self._opt_binary_weight(
                p_mod.loc[t_mask, "p_btts_yes"].to_numpy(),
                p_mkt.loc[t_mask, "p_btts_yes"].to_numpy(),
                y_btts[t_mask],
            )
            w_ah_g = self._opt_binary_weight(
                p_mod.loc[t_mask, "p_ah_home"].to_numpy(),
                p_mkt.loc[t_mask, "p_ah_home"].to_numpy(),
                y_ah[t_mask],
            )
            self.global_weights[(tier, "ML")] = w_ml_g
            self.global_weights[(tier, "OU25")] = w_ou_g
            self.global_weights[(tier, "BTTS")] = w_btts_g
            self.global_weights[(tier, "AH")] = w_ah_g

            for reg in ("EARLY_SEASON", "MID_SEASON", "LATE_SEASON"):
                rm = t_mask & (regimes == reg)
                cnt = int(np.sum(rm))
                # Shrinkage toward tier-level global weight when regime sample is small
                shrink = min(1.0, cnt / 200.0)
                if cnt >= 60:
                    w_ml_r = self._opt_3way_weight(
                        p_mod.loc[rm, ["p_h", "p_d", "p_a"]].to_numpy(),
                        p_mkt.loc[rm, ["p_h", "p_d", "p_a"]].to_numpy(),
                        y_ml[rm],
                    )
                    w_ou_r = self._opt_binary_weight(p_mod.loc[rm, "p_over25"].to_numpy(), p_mkt.loc[rm, "p_over25"].to_numpy(), y_ou[rm])
                    w_bt_r = self._opt_binary_weight(p_mod.loc[rm, "p_btts_yes"].to_numpy(), p_mkt.loc[rm, "p_btts_yes"].to_numpy(), y_btts[rm])
                    w_ah_r = self._opt_binary_weight(p_mod.loc[rm, "p_ah_home"].to_numpy(), p_mkt.loc[rm, "p_ah_home"].to_numpy(), y_ah[rm])
                else:
                    w_ml_r, w_ou_r, w_bt_r, w_ah_r = w_ml_g, w_ou_g, w_btts_g, w_ah_g

                self.weights[(tier, "ML", reg)] = round(shrink * w_ml_r + (1.0 - shrink) * w_ml_g, 4)
                self.weights[(tier, "OU25", reg)] = round(shrink * w_ou_r + (1.0 - shrink) * w_ou_g, 4)
                self.weights[(tier, "BTTS", reg)] = round(shrink * w_bt_r + (1.0 - shrink) * w_btts_g, 4)
                self.weights[(tier, "AH", reg)] = round(shrink * w_ah_r + (1.0 - shrink) * w_ah_g, 4)

        return self

    def predict(self, df: pd.DataFrame) -> pd.DataFrame:
        p_mod = self.base_model.predict(df).copy()
        p_mkt = self.market_open.predict(df)

        tiers = df["tier"].to_numpy(dtype=int)
        regimes = df["regime"].astype(str).to_numpy()

        out = p_mod.copy()
        for tier in sorted(set(tiers)):
            for reg in ("EARLY_SEASON", "MID_SEASON", "LATE_SEASON"):
                mask = (tiers == tier) & (regimes == reg)
                if not np.any(mask):
                    continue

                w_ml = self.weights.get((tier, "ML", reg), self.global_weights.get((tier, "ML"), 0.20))
                w_ou = self.weights.get((tier, "OU25", reg), self.global_weights.get((tier, "OU25"), 0.25))
                w_bt = self.weights.get((tier, "BTTS", reg), self.global_weights.get((tier, "BTTS"), 0.35))
                w_ah = self.weights.get((tier, "AH", reg), self.global_weights.get((tier, "AH"), 0.20))

                # ML blend where opening sharp exists
                ml_ok = mask & np.all(np.isfinite(p_mkt[["p_h", "p_d", "p_a"]].to_numpy()), axis=1)
                if np.any(ml_ok):
                    bl_ml = log_linear_pool_3way(
                        p_mod.loc[ml_ok, ["p_h", "p_d", "p_a"]].to_numpy(),
                        p_mkt.loc[ml_ok, ["p_h", "p_d", "p_a"]].to_numpy(),
                        w_ml,
                    )
                    out.loc[ml_ok, "p_h"] = bl_ml[:, 0]
                    out.loc[ml_ok, "p_d"] = bl_ml[:, 1]
                    out.loc[ml_ok, "p_a"] = bl_ml[:, 2]

                # OU 2.5 blend
                ou_ok = mask & np.isfinite(p_mkt["p_over25"].to_numpy())
                if np.any(ou_ok):
                    bl_ou = log_linear_pool_binary(
                        p_mod.loc[ou_ok, "p_over25"].to_numpy(),
                        p_mkt.loc[ou_ok, "p_over25"].to_numpy(),
                        w_ou,
                    )
                    out.loc[ou_ok, "p_over25"] = bl_ou
                    out.loc[ou_ok, "p_under25"] = 1.0 - bl_ou

                # BTTS blend
                bt_ok = mask & np.isfinite(p_mkt["p_btts_yes"].to_numpy())
                if np.any(bt_ok):
                    bl_bt = log_linear_pool_binary(
                        p_mod.loc[bt_ok, "p_btts_yes"].to_numpy(),
                        p_mkt.loc[bt_ok, "p_btts_yes"].to_numpy(),
                        w_bt,
                    )
                    out.loc[bt_ok, "p_btts_yes"] = bl_bt
                    out.loc[bt_ok, "p_btts_no"] = 1.0 - bl_bt

                # AH blend + 5-outcome rescaling
                ah_ok = mask & np.isfinite(p_mkt["p_ah_home"].to_numpy()) & np.isfinite(p_mod["p_ah_home"].to_numpy())
                if np.any(ah_ok):
                    bl_ah = log_linear_pool_binary(
                        p_mod.loc[ah_ok, "p_ah_home"].to_numpy(),
                        p_mkt.loc[ah_ok, "p_ah_home"].to_numpy(),
                        w_ah,
                    )
                    out.loc[ah_ok, "p_ah_home"] = bl_ah
                    out.loc[ah_ok, "p_ah_away"] = 1.0 - bl_ah

                    idxs = np.where(ah_ok)[0]
                    for pos_k, row_i in enumerate(idxs):
                        if math.isfinite(out["ah_home_p_fw"].iloc[row_i]):
                            r_h = _rescale_ah5_to_target_prob(
                                float(out["ah_home_p_fw"].iloc[row_i]),
                                float(out["ah_home_p_hw"].iloc[row_i]),
                                float(out["ah_home_p_push"].iloc[row_i]),
                                float(out["ah_home_p_hl"].iloc[row_i]),
                                float(out["ah_home_p_fl"].iloc[row_i]),
                                float(bl_ah[pos_k]),
                            )
                            r_a = _rescale_ah5_to_target_prob(
                                float(out["ah_away_p_fw"].iloc[row_i]),
                                float(out["ah_away_p_hw"].iloc[row_i]),
                                float(out["ah_away_p_push"].iloc[row_i]),
                                float(out["ah_away_p_hl"].iloc[row_i]),
                                float(out["ah_away_p_fl"].iloc[row_i]),
                                float(1.0 - bl_ah[pos_k]),
                            )
                            out.iloc[row_i, out.columns.get_loc("ah_home_p_fw")] = r_h[0]
                            out.iloc[row_i, out.columns.get_loc("ah_home_p_hw")] = r_h[1]
                            out.iloc[row_i, out.columns.get_loc("ah_home_p_push")] = r_h[2]
                            out.iloc[row_i, out.columns.get_loc("ah_home_p_hl")] = r_h[3]
                            out.iloc[row_i, out.columns.get_loc("ah_home_p_fl")] = r_h[4]
                            out.iloc[row_i, out.columns.get_loc("ah_away_p_fw")] = r_a[0]
                            out.iloc[row_i, out.columns.get_loc("ah_away_p_hw")] = r_a[1]
                            out.iloc[row_i, out.columns.get_loc("ah_away_p_push")] = r_a[2]
                            out.iloc[row_i, out.columns.get_loc("ah_away_p_hl")] = r_a[3]
                            out.iloc[row_i, out.columns.get_loc("ah_away_p_fl")] = r_a[4]

        return out
