"""
SALMO / HandicapLab — Coherent 11x11 Score-Matrix Kernel & 4-Market Translator.

Derives coherent probabilities for Moneyline (1X2), Asian Handicap (full, half,
and exact 5-outcome quarter lines), Over/Under 2.5, and BTTS from a single
11x11 (0..10 x 0..10) joint goal score matrix, ensuring exact mathematical
parity with Salmo's ProbabilityEngine and quarter-line settlement.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import gammaln

MAX_GOALS = 10
GRID_N = MAX_GOALS + 1
_G = np.arange(GRID_N, dtype=np.float64)
_LOG_FACT = gammaln(_G + 1.0)
_H_GRID, _A_GRID = np.meshgrid(_G, _G, indexing="ij")
_GOAL_DIFF_GRID = _H_GRID - _A_GRID
_TOTAL_GOALS_GRID = _H_GRID + _A_GRID
_HOME_WIN_MASK = _H_GRID > _A_GRID
_DRAW_MASK = _H_GRID == _A_GRID
_AWAY_WIN_MASK = _H_GRID < _A_GRID
_OVER25_MASK = _TOTAL_GOALS_GRID > 2.5
_BTTS_MASK = (_H_GRID > 0) & (_A_GRID > 0)


@dataclass(frozen=True)
class AH5OutcomeProbs:
    """Exact 5-outcome probability distribution for an Asian Handicap line."""

    p_full_win: float
    p_half_win: float
    p_push: float
    p_half_loss: float
    p_full_loss: float

    @property
    def p_eff(self) -> float:
        """Effective win weight: P(Full Win) + 0.5 * P(Half Win)."""
        return self.p_full_win + 0.5 * self.p_half_win

    @property
    def q_eff(self) -> float:
        """Effective loss weight: P(Full Loss) + 0.5 * P(Half Loss)."""
        return self.p_full_loss + 0.5 * self.p_half_loss

    @property
    def stake_at_risk(self) -> float:
        """Effective capital at risk = P_eff + Q_eff."""
        return self.p_eff + self.q_eff

    @property
    def fair_cover_prob(self) -> float:
        """Normalized cover probability = P_eff / (P_eff + Q_eff), matching 1 / O_fair."""
        denom = self.stake_at_risk
        return self.p_eff / denom if denom > 1e-12 else 0.5

    @property
    def fair_odds(self) -> float:
        """Zero-EV decimal fair odds = (P_eff + Q_eff) / P_eff."""
        return self.stake_at_risk / max(self.p_eff, 1e-12)

    def expected_value(self, decimal_odds: float) -> float:
        """
        Exact expected net return per 1 unit staked on an Asian Handicap line:
          EV = P(FW)*(O-1) + P(HW)*0.5*(O-1) + P(Push)*0 - P(HL)*0.5 - P(FL)*1
             = P_eff * O - (P_eff + Q_eff)
        """
        return self.p_eff * decimal_odds - self.stake_at_risk


def poisson_pmf_vec(lam: float) -> np.ndarray:
    """Vectorized Poisson PMF on 0..MAX_GOALS."""
    lam_c = max(float(lam), 1e-6)
    return np.exp(_G * math.log(lam_c) - lam_c - _LOG_FACT)


def dixon_coles_matrix(
    lam_h: float,
    lam_a: float,
    rho: float = -0.05,
    lam_3: float = 0.0,
) -> np.ndarray:
    """
    Build normalized 11x11 joint goal score matrix combining:
    - Optional Bivariate Poisson shared component `lam_3 >= 0` (when > 0)
    - Dixon-Coles low-score correlation `rho` on (0,0), (1,0), (0,1), (1,1)
    """
    lh = max(float(lam_h), 0.05)
    la = max(float(lam_a), 0.05)
    l3 = max(0.0, min(float(lam_3), 0.45 * min(lh, la)))

    if l3 > 1e-6:
        p1 = poisson_pmf_vec(lh - l3)
        p2 = poisson_pmf_vec(la - l3)
        p3 = poisson_pmf_vec(l3)
        mat = np.zeros((GRID_N, GRID_N), dtype=np.float64)
        for k in range(GRID_N):
            if p3[k] < 1e-12:
                break
            mat[k:, k:] += p3[k] * np.outer(p1[: GRID_N - k], p2[: GRID_N - k])
    else:
        mat = np.outer(poisson_pmf_vec(lh), poisson_pmf_vec(la))

    # Dixon-Coles tau adjustments
    if abs(rho) > 1e-9:
        rho_c = max(-0.25, min(0.25, float(rho)))
        mat[0, 0] *= max(0.0, 1.0 - lh * la * rho_c)
        mat[1, 0] *= max(0.0, 1.0 + la * rho_c)
        mat[0, 1] *= max(0.0, 1.0 + lh * rho_c)
        mat[1, 1] *= max(0.0, 1.0 - rho_c)

    total = float(mat.sum())
    if total <= 0.0:
        mat = np.outer(poisson_pmf_vec(1.35), poisson_pmf_vec(1.15))
        total = float(mat.sum())
    return mat / total


def derive_ah_5outcome_from_matrix(
    mat: np.ndarray,
    line: float,
    side: str = "home",
) -> AH5OutcomeProbs:
    """
    Exact 5-outcome AH probability distribution from an 11x11 score matrix.
    `line` is the selected `side`'s handicap line (e.g. home -0.25 -> side='home', line=-0.25;
    away +0.25 -> side='away', line=+0.25).
    """
    diff = _GOAL_DIFF_GRID if side == "home" else -_GOAL_DIFF_GRID
    scaled = line * 4.0
    quarter_units = abs(int(round(scaled)))

    if quarter_units % 2 == 1:
        # Quarter line splits 50/50 onto (line - 0.25) and (line + 0.25)
        adj1 = diff + (line - 0.25)
        adj2 = diff + (line + 0.25)
        r1 = np.where(adj1 > 1e-9, 1, np.where(adj1 < -1e-9, -1, 0))
        r2 = np.where(adj2 > 1e-9, 1, np.where(adj2 < -1e-9, -1, 0))
        s = r1 + r2
        return AH5OutcomeProbs(
            p_full_win=float(mat[s == 2].sum()),
            p_half_win=float(mat[s == 1].sum()),
            p_push=float(mat[s == 0].sum()),
            p_half_loss=float(mat[s == -1].sum()),
            p_full_loss=float(mat[s == -2].sum()),
        )

    adj = diff + line
    return AH5OutcomeProbs(
        p_full_win=float(mat[adj > 1e-9].sum()),
        p_half_win=0.0,
        p_push=float(mat[np.abs(adj) <= 1e-9].sum()),
        p_half_loss=0.0,
        p_full_loss=float(mat[adj < -1e-9].sum()),
    )


def derive_4_markets_from_matrix(
    mat: np.ndarray,
    ah_home_line: Optional[float] = None,
) -> Dict[str, float]:
    """Derive coherent ML (1X2), O/U 2.5, BTTS, and AH probabilities from a single score matrix."""
    p_h = float(mat[_HOME_WIN_MASK].sum())
    p_d = float(mat[_DRAW_MASK].sum())
    p_a = float(mat[_AWAY_WIN_MASK].sum())
    # Exact simplex normalization
    s_1x2 = p_h + p_d + p_a
    p_h, p_d, p_a = p_h / s_1x2, p_d / s_1x2, p_a / s_1x2

    p_over25 = float(mat[_OVER25_MASK].sum())
    p_under25 = 1.0 - p_over25

    p_btts_yes = float(mat[_BTTS_MASK].sum())
    p_btts_no = 1.0 - p_btts_yes

    out: Dict[str, float] = {
        "p_h": p_h,
        "p_d": p_d,
        "p_a": p_a,
        "p_over25": p_over25,
        "p_under25": p_under25,
        "p_btts_yes": p_btts_yes,
        "p_btts_no": p_btts_no,
    }

    if ah_home_line is not None and math.isfinite(ah_home_line):
        ah_h = derive_ah_5outcome_from_matrix(mat, ah_home_line, "home")
        ah_a = derive_ah_5outcome_from_matrix(mat, -ah_home_line, "away")
        out["p_ah_home"] = ah_h.fair_cover_prob
        out["p_ah_away"] = ah_a.fair_cover_prob
        out["ah_home_p_fw"] = ah_h.p_full_win
        out["ah_home_p_hw"] = ah_h.p_half_win
        out["ah_home_p_push"] = ah_h.p_push
        out["ah_home_p_hl"] = ah_h.p_half_loss
        out["ah_home_p_fl"] = ah_h.p_full_loss
        out["ah_away_p_fw"] = ah_a.p_full_win
        out["ah_away_p_hw"] = ah_a.p_half_win
        out["ah_away_p_push"] = ah_a.p_push
        out["ah_away_p_hl"] = ah_a.p_half_loss
        out["ah_away_p_fl"] = ah_a.p_full_loss
    else:
        out["p_ah_home"] = float("nan")
        out["p_ah_away"] = float("nan")

    return out


def invert_market_prior_to_btts(
    p_h: float,
    p_d: float,
    p_a: float,
    p_over25: Optional[float] = None,
    rho: float = -0.05,
) -> float:
    """
    Fast analytical inversion of pre-match opening market (1X2 + optional O/U 2.5)
    into a Dixon-Coles score matrix to obtain a zero-leakage market-implied BTTS benchmark.
    """
    if not (math.isfinite(p_h) and math.isfinite(p_d) and math.isfinite(p_a)):
        return 0.5
    p_h_c = max(0.02, min(0.95, p_h))
    p_a_c = max(0.02, min(0.95, p_a))

    # Estimate total expected goals mu from O/U 2.5 if available, else from draw prob
    if p_over25 is not None and math.isfinite(p_over25) and 0.05 < p_over25 < 0.95:
        def ou_err(mu: float) -> float:
            # P(X+Y <= 2) for Poisson(mu) = exp(-mu)*(1 + mu + mu^2/2)
            p_u = math.exp(-mu) * (1.0 + mu + 0.5 * mu * mu)
            return ((1.0 - p_u) - p_over25) ** 2

        mu = float(minimize_scalar(ou_err, bounds=(1.0, 5.5), method="bounded").x)
    else:
        # Higher draw probability implies lower total goals
        mu = max(1.6, min(3.8, 3.6 - 3.5 * max(0.10, min(0.42, p_d))))

    # Solve home goal share s in (0.12, 0.88) matching P(H) - P(A)
    target_diff = p_h_c - p_a_c

    def share_err(s: float) -> float:
        m = dixon_coles_matrix(mu * s, mu * (1.0 - s), rho=rho)
        return ((float(m[_HOME_WIN_MASK].sum()) - float(m[_AWAY_WIN_MASK].sum())) - target_diff) ** 2

    s_star = float(minimize_scalar(share_err, bounds=(0.12, 0.88), method="bounded").x)
    mat = dixon_coles_matrix(mu * s_star, mu * (1.0 - s_star), rho=rho)
    return float(mat[_BTTS_MASK].sum())
