"""
SALMO Phase 11J — Sharp-Implied Clamped Dixon-Coles Score Matrix v2 (SHADOW-Only).

Zero-transport, pure mathematical pricing engine providing:
  1. Multi-method de-vigging with worst-case EV selection:
     - 3-way 1X2: Shin + Power
     - 2-way AH/OU/BTTS/DNB/DC: Power + Multiplicative
  2. Clamped Dixon-Coles 13x13 score matrix (MAX_GOALS = 12) with strict
     non-negative tau clamping on (0,0), (1,0), (0,1), (1,1) and renormalization.
  3. League-specific calibrated Dixon-Coles rho priors (fallback -0.05).
  4. Multi-line Pinnacle sharp fit (scipy.optimize.least_squares) using all
     synchronized (<= 300s) 1X2 + OU + AH lines while strictly excluding BTTS
     so BTTS is validated and priced independently.
  5. Exact 5-outcome Push-Adjusted True EV (R) and 5-outcome Quarter Kelly.
  6. Exact 0.00%-model-error Equivalence Shopping:
     - AH -0.5 <-> ML (Home/Away)
     - AH +0.5 <-> Double Chance (1X/X2)
     - AH 0.0  <-> Draw No Bet (Home/Away)
     - Synthetic Draw from Pinnacle AH -0.5 & AH +0.5
  7. Strict execution realism filters:
     - Pinnacle-only strict mode (rejects pinnacle+30)
     - Full exchange blocklist (matchbook, betfair*, smarkets, betdaq, orbitx)
     - Stale soft outlier rejection (soft_book_count >= 3 and best > median * 1.05)
     - Two-tier EV / RMSE gates + hard >15% feed-error rejection.

No HTTP clients, credentials, notifications, or public ledger writes live here.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
import math
from math import isfinite
from statistics import median
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import brentq, least_squares
from scipy.special import gammaln

from pipelines.scanner.bookmaker_offers import EXCHANGES, SHARP_BOOKS, is_exchange
from pipelines.scanner.pricing import SIDES, power, shin_devig_3way

MAX_GOALS = 12
GRID_N = MAX_GOALS + 1
_G = np.arange(GRID_N, dtype=np.float64)
_LOG_FACT = gammaln(_G + 1.0)
_H_GRID, _A_GRID = np.meshgrid(_G, _G, indexing="ij")
_GOAL_DIFF = _H_GRID - _A_GRID
_TOTAL_GOALS = _H_GRID + _A_GRID
_HOME_WIN_MASK = _H_GRID > _A_GRID
_DRAW_MASK = _H_GRID == _A_GRID
_AWAY_WIN_MASK = _H_GRID < _A_GRID
_BTTS_YES_MASK = (_H_GRID > 0) & (_A_GRID > 0)

# Calibrated SALMO per-league Dixon-Coles low-score correlation priors.
LEAGUE_RHO_PRIORS: Dict[str, float] = {
    "E0": -0.0687,
    "E1": -0.0465,
    "I1": -0.0142,
    "I2": -0.0823,
    "SC0": 0.0011,
}
DEFAULT_RHO = -0.05

MAX_SYNC_DELTA_SECONDS = 300.0
STALE_OUTLIER_MULTIPLIER = 1.05
STALE_OUTLIER_MIN_BOOKS = 3

TIER_EQUIVALENCE = "EQUIVALENCE"
TIER_DIRECT_SHARP = "DIRECT_SHARP"
TIER_MATRIX_DERIVED = "MATRIX_DERIVED"

EQUIV_DIRECT_MIN_EV_PCT = 2.0
EQUIV_DIRECT_MAX_RMSE = 0.015
MATRIX_DERIVED_MIN_EV_PCT = 3.5
MATRIX_DERIVED_MAX_RMSE = 0.008
MAX_FEED_EV_PCT = 15.0

# Phase 11K locked forward-experiment constants (DO NOT mutate mid-experiment)
EXPERIMENT_RULE_VERSION = "phase11k_v1"
PHASE11K_MIN_SAMPLE_PER_GROUP = 100
PRICING_TYPE_DIRECT_SHARP = "DIRECT_SHARP"
PRICING_TYPE_MATRIX_DERIVED = "MATRIX_DERIVED"
PHASE11K_DIRECT_MIN_EV_PCT = 2.0
PHASE11K_MATRIX_OU_ALT_MIN_EV_PCT = 3.0
PHASE11K_MATRIX_BTTS_YES_MIN_EV_PCT = 3.0
PHASE11K_MATRIX_BTTS_NO_MIN_EV_PCT = 5.0
PHASE11K_MAX_EV_PCT = 15.0
PHASE11K_MATRIX_MAX_RMSE = 0.015

_BLOCKED_EXCHANGE_PREFIXES: Tuple[str, ...] = (
    "matchbook",
    "betfair_ex",
    "betfair-ex",
    "betfair_exchange",
    "betfair-exchange",
    "smarkets",
    "betdaq",
    "orbitx",
)
_SHARP_BOOK_KEYS = frozenset(k.strip().lower() for k in SHARP_BOOKS)


@dataclass(frozen=True)
class FiveOutcomeDist:
    """Exact 5-outcome probability mass summing to 1.0."""

    p_fw: float
    p_hw: float
    p_push: float
    p_hl: float
    p_fl: float

    @property
    def win_weight(self) -> float:
        """Effective win weight W = P(FW) + 0.5 * P(HW)."""
        return self.p_fw + 0.5 * self.p_hw

    @property
    def loss_weight(self) -> float:
        """Effective loss weight L = P(FL) + 0.5 * P(HL)."""
        return self.p_fl + 0.5 * self.p_hl

    @property
    def active_stake_r(self) -> float:
        """Active capital at risk R = W + L = 1 - P(PUSH) - 0.5*(P(HW) + P(HL))."""
        return self.win_weight + self.loss_weight

    @property
    def fair_cover_prob(self) -> float:
        """Effective fair probability p = W / (W + L) = W / R."""
        r = self.active_stake_r
        return self.win_weight / r if r > 1e-12 else 0.5

    @property
    def fair_odds(self) -> float:
        """Zero-EV decimal fair odds = R / W = 1 / fair_cover_prob."""
        return self.active_stake_r / max(self.win_weight, 1e-12)

    def true_ev(self, decimal_odds: float) -> float:
        """
        Exact push-adjusted expected value per 1 unit staked:
          EV = W * (odds - 1) - L
             == R * (odds / fair_odds - 1)
        """
        return self.win_weight * (decimal_odds - 1.0) - self.loss_weight

    def naive_ev(self, decimal_odds: float) -> float:
        """Unadjusted EV ignoring push/half-push = odds / fair_odds - 1."""
        return decimal_odds / self.fair_odds - 1.0


@dataclass(frozen=True)
class SharpFitResult:
    """Output of multi-line Pinnacle Dixon-Coles calibration for one fixture."""

    lam_home: float
    lam_away: float
    rho: float
    fit_rmse: float
    n_equations: int
    n_markets: int
    market_families: Tuple[str, ...]
    matrix: np.ndarray
    converged: bool


@dataclass(frozen=True)
class FitTarget:
    """Single synchronized Pinnacle probability observation used in least-squares fit."""

    market: str  # 'ML', 'OU', 'AH'
    selection: str  # 'HOME'/'DRAW'/'AWAY' for ML, 'OVER' for OU, 'HOME' for AH
    line: Optional[float]  # None for ML, total line for OU, signed HOME line for AH
    prob: float
    weight: float = 1.0


def league_rho(league_code: Optional[str]) -> float:
    """Return calibrated Dixon-Coles rho prior for a SALMO league code."""
    if not league_code:
        return DEFAULT_RHO
    return LEAGUE_RHO_PRIORS.get(str(league_code).strip().upper(), DEFAULT_RHO)


def is_blocked_exchange(book: Optional[str]) -> bool:
    """Return True for any canonical exchange via `bookmaker_offers.is_exchange()` plus defensive exchange-only prefixes (never blocks retail `betfair_sb_uk`/`betfair_sb`)."""
    if not book:
        return False
    if is_exchange(book):
        return True
    key = str(book).strip().lower()
    return any(key.startswith(prefix) for prefix in _BLOCKED_EXCHANGE_PREFIXES)


def is_valid_odds(value: Any) -> bool:
    return (
        not isinstance(value, bool)
        and isinstance(value, (int, float))
        and isfinite(float(value))
        and float(value) > 1.0
    )


def is_stale_soft_outlier(
    best_soft_odds: float,
    soft_median_odds: Optional[float],
    soft_book_count: int,
) -> bool:
    """Reject stale soft outlier: soft_book_count >= 3 and best > median * 1.05."""
    if soft_book_count < STALE_OUTLIER_MIN_BOOKS or soft_median_odds is None:
        return False
    if not (is_valid_odds(best_soft_odds) and is_valid_odds(soft_median_odds)):
        return True
    return float(best_soft_odds) > float(soft_median_odds) * STALE_OUTLIER_MULTIPLIER


def is_allowed_sharp_source(
    sharp_source: Optional[str],
    *,
    strict_pinnacle: bool = True,
    allow_legacy_null: bool = False,
) -> bool:
    """Enforce strict pinnacle-only reference (rejecting pinnacle+30 in strict mode)."""
    if sharp_source is None:
        return allow_legacy_null
    key = str(sharp_source).strip().lower()
    if strict_pinnacle:
        return key == "pinnacle"
    return key in ("pinnacle", "pinnacle+30")


# ---------------------------------------------------------------------------
# Multi-Method De-Vig & Worst-Case EV
# ---------------------------------------------------------------------------

def multiplicative_devig(odds: Sequence[float]) -> List[float]:
    """Proportional/multiplicative de-vig: p_i = (1/o_i) / sum(1/o_j)."""
    if len(odds) < 2 or any(not is_valid_odds(o) for o in odds):
        raise ValueError("Invalid decimal odds for multiplicative de-vig")
    inv = [1.0 / float(o) for o in odds]
    total = sum(inv)
    if not isfinite(total) or total <= 0.0:
        raise ValueError("Degenerate implied probability sum")
    return [v / total for v in inv]


def devig_all_methods(market: str, odds: Sequence[float]) -> Dict[str, List[float]]:
    """
    Compute all conservative de-vig methods for a market:
      - 3-way 1X2 (ML): Shin + Power
      - 2-way (AH, OU, BTTS, DNB, DC): Power + Multiplicative
    """
    mkt = str(market).strip().upper()
    if mkt == "ML" and len(odds) == 3:
        return {
            "shin": shin_devig_3way(odds),
            "power": power(odds),
        }
    if len(odds) == 2:
        return {
            "power": power(odds),
            "multiplicative": multiplicative_devig(odds),
        }
    return {
        "power": power(odds),
        "multiplicative": multiplicative_devig(odds),
    }


def worst_case_devig_prob(
    market: str,
    sharp_odds: Sequence[float],
    index: int,
) -> Tuple[float, Dict[str, float]]:
    """
    Return the conservative (minimum) fair probability across de-vig methods
    for outcome `index`, minimizing EV to guard against de-vig model risk.
    """
    methods = devig_all_methods(market, sharp_odds)
    per_method = {name: float(probs[index]) for name, probs in methods.items()}
    return min(per_method.values()), per_method


def worst_case_ev(
    market: str,
    sharp_odds: Sequence[float],
    index: int,
    soft_odds: float,
    active_stake_r: float = 1.0,
) -> Tuple[float, float, Dict[str, float]]:
    """
    Evaluate worst-case push-adjusted true EV across all de-vig methods:
      returns (worst_true_ev, worst_fair_prob, per_method_true_ev).
    """
    if not is_valid_odds(soft_odds):
        raise ValueError("Invalid soft decimal odds")
    if not (isfinite(active_stake_r) and 0.0 < active_stake_r <= 1.0 + 1e-12):
        raise ValueError("active_stake_r must be in (0, 1]")
    worst_prob, per_method_prob = worst_case_devig_prob(market, sharp_odds, index)
    per_method_ev = {
        name: float(active_stake_r) * (p * float(soft_odds) - 1.0)
        for name, p in per_method_prob.items()
    }
    return min(per_method_ev.values()), worst_prob, per_method_ev


# ---------------------------------------------------------------------------
# Clamped Dixon-Coles Score Matrix (MAX_GOALS = 12)
# ---------------------------------------------------------------------------

def _poisson_pmf_vec(lam: float) -> np.ndarray:
    lam_c = max(float(lam), 1e-6)
    return np.exp(_G * math.log(lam_c) - lam_c - _LOG_FACT)


def clamped_dixon_coles_matrix(
    lam_h: float,
    lam_a: float,
    rho: float = DEFAULT_RHO,
) -> np.ndarray:
    """
    Build normalized 13x13 (MAX_GOALS = 12) Dixon-Coles joint score matrix.
    Strictly clamps all 4 tau factors with max(0.0, ...) so no probability is
    ever negative even at extreme lambdas or rho, then renormalizes to sum == 1.0.
    """
    lh = max(float(lam_h), 1e-4)
    la = max(float(lam_a), 1e-4)
    r = float(rho)

    mat = np.outer(_poisson_pmf_vec(lh), _poisson_pmf_vec(la))
    if abs(r) > 1e-12:
        mat[0, 0] *= max(0.0, 1.0 - lh * la * r)
        mat[1, 0] *= max(0.0, 1.0 + la * r)
        mat[0, 1] *= max(0.0, 1.0 + lh * r)
        mat[1, 1] *= max(0.0, 1.0 - r)

    # Defensive non-negative clamp across full grid before normalization.
    np.maximum(mat, 0.0, out=mat)
    total = float(mat.sum())
    if not isfinite(total) or total <= 0.0:
        mat = np.outer(_poisson_pmf_vec(1.35), _poisson_pmf_vec(1.15))
        total = float(mat.sum())
    return mat / total


# ---------------------------------------------------------------------------
# Exact 5-Outcome Distribution, Anchoring & 5-Outcome Quarter Kelly
# ---------------------------------------------------------------------------

def five_outcome_distribution(
    mat: np.ndarray,
    market: str,
    line: Optional[float],
    selection: str,
) -> FiveOutcomeDist:
    """Compute exact 5-outcome probability mass from a score matrix of any size."""
    n = mat.shape[0]
    if n == GRID_N and mat.shape[1] == GRID_N:
        diff_grid = _GOAL_DIFF
        total_grid = _TOTAL_GOALS
        home_win = _HOME_WIN_MASK
        draw = _DRAW_MASK
        away_win = _AWAY_WIN_MASK
        btts_yes = _BTTS_YES_MASK
    else:
        g = np.arange(n, dtype=np.float64)
        hg, ag = np.meshgrid(g, g, indexing="ij")
        diff_grid = hg - ag
        total_grid = hg + ag
        home_win = hg > ag
        draw = hg == ag
        away_win = hg < ag
        btts_yes = (hg > 0) & (ag > 0)

    mkt = str(market).strip().upper()
    sel = str(selection).strip().upper()

    if mkt == "ML":
        if sel == "HOME":
            p_w = float(mat[home_win].sum())
        elif sel == "DRAW":
            p_w = float(mat[draw].sum())
        elif sel == "AWAY":
            p_w = float(mat[away_win].sum())
        else:
            raise ValueError(f"Unsupported ML selection: {selection}")
        return FiveOutcomeDist(p_w, 0.0, 0.0, 0.0, max(0.0, 1.0 - p_w))

    if mkt == "BTTS":
        p_yes = float(mat[btts_yes].sum())
        p_w = p_yes if sel == "YES" else (1.0 - p_yes) if sel == "NO" else None
        if p_w is None:
            raise ValueError(f"Unsupported BTTS selection: {selection}")
        return FiveOutcomeDist(p_w, 0.0, 0.0, 0.0, max(0.0, 1.0 - p_w))

    if mkt == "DNB":
        p_h = float(mat[home_win].sum())
        p_d = float(mat[draw].sum())
        p_a = float(mat[away_win].sum())
        if sel == "HOME":
            return FiveOutcomeDist(p_h, 0.0, p_d, 0.0, p_a)
        if sel == "AWAY":
            return FiveOutcomeDist(p_a, 0.0, p_d, 0.0, p_h)
        raise ValueError(f"Unsupported DNB selection: {selection}")

    if mkt == "DC":
        if sel in ("1X", "HOME_DRAW"):
            p_w = float(mat[home_win | draw].sum())
        elif sel in ("X2", "AWAY_DRAW"):
            p_w = float(mat[away_win | draw].sum())
        elif sel in ("12", "HOME_AWAY"):
            p_w = float(mat[home_win | away_win].sum())
        else:
            raise ValueError(f"Unsupported DC selection: {selection}")
        return FiveOutcomeDist(p_w, 0.0, 0.0, 0.0, max(0.0, 1.0 - p_w))

    if mkt in ("AH", "OU"):
        if line is None or not isfinite(float(line)):
            raise ValueError(f"{mkt} requires finite line")
        lv = float(line)
        q = lv * 4.0
        if abs(q - round(q)) > 1e-6:
            raise ValueError(f"Invalid Asian quarter-step line: {line}")
        quarter_units = abs(int(round(q)))

        if mkt == "AH":
            if sel == "HOME":
                metric = diff_grid
                sign = 1.0
            elif sel == "AWAY":
                metric = -diff_grid
                sign = 1.0
            else:
                raise ValueError(f"Unsupported AH selection: {selection}")
            if quarter_units % 2 == 1:
                a1 = metric + (lv - 0.25)
                a2 = metric + (lv + 0.25)
                r1 = np.where(a1 > 1e-9, 1, np.where(a1 < -1e-9, -1, 0))
                r2 = np.where(a2 > 1e-9, 1, np.where(a2 < -1e-9, -1, 0))
                s = r1 + r2
                return FiveOutcomeDist(
                    float(mat[s == 2].sum()),
                    float(mat[s == 1].sum()),
                    float(mat[s == 0].sum()),
                    float(mat[s == -1].sum()),
                    float(mat[s == -2].sum()),
                )
            adj = metric + lv
            return FiveOutcomeDist(
                float(mat[adj > 1e-9].sum()),
                0.0,
                float(mat[np.abs(adj) <= 1e-9].sum()),
                0.0,
                float(mat[adj < -1e-9].sum()),
            )
        else:
            if sel == "OVER":
                sign = 1.0
            elif sel == "UNDER":
                sign = -1.0
            else:
                raise ValueError(f"Unsupported OU selection: {selection}")
            if quarter_units % 2 == 1:
                a1 = sign * (total_grid - (lv - 0.25))
                a2 = sign * (total_grid - (lv + 0.25))
                r1 = np.where(a1 > 1e-9, 1, np.where(a1 < -1e-9, -1, 0))
                r2 = np.where(a2 > 1e-9, 1, np.where(a2 < -1e-9, -1, 0))
                s = r1 + r2
                return FiveOutcomeDist(
                    float(mat[s == 2].sum()),
                    float(mat[s == 1].sum()),
                    float(mat[s == 0].sum()),
                    float(mat[s == -1].sum()),
                    float(mat[s == -2].sum()),
                )
            adj = sign * (total_grid - lv)
            return FiveOutcomeDist(
                float(mat[adj > 1e-9].sum()),
                0.0,
                float(mat[np.abs(adj) <= 1e-9].sum()),
                0.0,
                float(mat[adj < -1e-9].sum()),
            )

    raise ValueError(f"Unsupported market: {market}")


def anchor_five_outcome_dist(dist: FiveOutcomeDist, fair_prob: float) -> FiveOutcomeDist:
    """
    Anchor a 5-outcome risk structure to an external sharp fair probability p
    while preserving push / half-win / half-loss structure and exact simplex sum.
    Guarantees anchored.fair_cover_prob == fair_prob.
    """
    p = float(fair_prob)
    if not (0.0 < p < 1.0):
        raise ValueError(f"fair_prob must be in (0, 1), got {fair_prob}")
    r = dist.active_stake_r
    if r <= 1e-9:
        return FiveOutcomeDist(p, 0.0, 0.0, 0.0, 1.0 - p)

    p_fw = p * r - 0.5 * dist.p_hw
    p_fl = (1.0 - p) * r - 0.5 * dist.p_hl
    if p_fw >= -1e-12 and p_fl >= -1e-12:
        return FiveOutcomeDist(
            p_fw=max(0.0, p_fw),
            p_hw=dist.p_hw,
            p_push=dist.p_push,
            p_hl=dist.p_hl,
            p_fl=max(0.0, p_fl),
        )

    # Graceful fallback for extreme skew: keep exact push mass, preserve HW/HL shares.
    non_push = max(1e-9, 1.0 - dist.p_push)
    old_w = dist.p_fw + dist.p_hw
    old_l = dist.p_fl + dist.p_hl
    hw_share = (dist.p_hw / old_w) if old_w > 1e-12 else 0.0
    hl_share = (dist.p_hl / old_l) if old_l > 1e-12 else 0.0
    c_w = 1.0 - 0.5 * hw_share
    c_l = 1.0 - 0.5 * hl_share
    denom = p * c_l + (1.0 - p) * c_w
    w_new = (p * c_l * non_push) / max(denom, 1e-12)
    l_new = max(0.0, non_push - w_new)
    return FiveOutcomeDist(
        p_fw=w_new * (1.0 - hw_share),
        p_hw=w_new * hw_share,
        p_push=dist.p_push,
        p_hl=l_new * hl_share,
        p_fl=l_new * (1.0 - hl_share),
    )


def five_outcome_kelly_fraction(
    dist: FiveOutcomeDist,
    decimal_odds: float,
    *,
    kelly_scale: float = 0.25,
    max_fraction: float = 0.25,
) -> float:
    """
    Exact numerical 5-outcome Kelly stake fraction (default Quarter Kelly = 0.25x).

    Maximizes expected log wealth:
      g(f) = p_fw*ln(1+b*f) + p_hw*ln(1+0.5*b*f) + p_hl*ln(1-0.5*f) + p_fl*ln(1-f)
    where b = decimal_odds - 1.
    Returns fraction in [0, max_fraction] (multiply by 100 for percentage).
    """
    if not is_valid_odds(decimal_odds):
        return 0.0
    b = float(decimal_odds) - 1.0
    ev0 = dist.true_ev(decimal_odds)
    if not isfinite(ev0) or ev0 <= 0.0:
        return 0.0

    # Binary fast path (no push/half-push mass)
    if dist.p_hw <= 1e-12 and dist.p_hl <= 1e-12 and dist.p_push <= 1e-12:
        full_k = ev0 / b
        return float(min(max_fraction, max(0.0, kelly_scale * full_k)))

    def dg(f: float) -> float:
        val = 0.0
        if dist.p_fw > 0.0:
            val += dist.p_fw * b / (1.0 + b * f)
        if dist.p_hw > 0.0:
            val += dist.p_hw * (0.5 * b) / (1.0 + 0.5 * b * f)
        if dist.p_hl > 0.0:
            val -= dist.p_hl * 0.5 / (1.0 - 0.5 * f)
        if dist.p_fl > 0.0:
            val -= dist.p_fl / (1.0 - f)
        return val

    # Upper feasible bound so log arguments stay strictly positive
    upper = 1.0 - 1e-9 if dist.p_fl > 1e-12 else (2.0 - 1e-9 if dist.p_hl > 1e-12 else 1.0)
    if dg(upper) >= 0.0:
        full_k = upper
    else:
        full_k = float(brentq(dg, 0.0, upper, xtol=1e-12, rtol=1e-12, maxiter=100))
    return float(min(max_fraction, max(0.0, kelly_scale * full_k)))


# ---------------------------------------------------------------------------
# Multi-Line Sharp Fit (Synchronized <= 300s, Excluding BTTS)
# ---------------------------------------------------------------------------

def filter_synchronized_market_keys(
    market_keys: Iterable[Tuple[str, Optional[float]]],
    quote_times: Optional[Mapping[Tuple[str, Optional[float]], Mapping[str, Sequence[Optional[datetime]]]]],
    sharp_book: str,
    *,
    max_sync_delta_seconds: float = MAX_SYNC_DELTA_SECONDS,
) -> set[Tuple[str, Optional[float]]]:
    """
    Return subset of `(market, line)` keys whose sharp quotes are mutually
    synchronized within `max_sync_delta_seconds` (default 300s) of the anchor.
    When `quote_times` is None, all supplied keys are treated as synchronized.
    """
    keys = list(market_keys)
    if not quote_times:
        return set(keys)

    board_ts: Dict[Tuple[str, Optional[float]], datetime] = {}
    for key in keys:
        ts_list = (quote_times.get(key) or {}).get(sharp_book)
        if not ts_list:
            continue
        valid_ts = [t for t in ts_list if isinstance(t, datetime)]
        if len(valid_ts) != len(ts_list):
            continue
        if (max(valid_ts) - min(valid_ts)).total_seconds() > max_sync_delta_seconds:
            continue
        board_ts[key] = max(valid_ts)

    if not board_ts:
        return set()

    if ("ML", None) in board_ts:
        anchor_ts = board_ts[("ML", None)]
    else:
        ordered = sorted(board_ts.values())
        anchor_ts = ordered[len(ordered) // 2]

    return {
        key
        for key, ts in board_ts.items()
        if abs((ts - anchor_ts).total_seconds()) <= max_sync_delta_seconds
    }


def _target_prob_from_matrix(mat: np.ndarray, target: FitTarget) -> float:
    dist = five_outcome_distribution(mat, target.market, target.line, target.selection)
    return dist.fair_cover_prob


def fit_sharp_matrix(
    targets: Sequence[FitTarget],
    *,
    league_code: Optional[str] = None,
    rho: Optional[float] = None,
    initial_lambdas: Tuple[float, float] = (1.35, 1.15),
) -> Optional[SharpFitResult]:
    """
    Solve for Pinnacle-implied (lam_home, lam_away) via bounded nonlinear least
    squares across all synchronized 1X2, OU, and AH lines.
    BTTS targets (if accidentally passed) are ALWAYS excluded so BTTS stays independent.
    """
    clean_targets = [
        t
        for t in targets
        if str(t.market).strip().upper() in ("ML", "OU", "AH")
        and isfinite(t.prob)
        and 0.005 < float(t.prob) < 0.995
    ]
    if len(clean_targets) < 2:
        return None

    rho_val = league_rho(league_code) if rho is None else float(rho)
    families = tuple(sorted({str(t.market).strip().upper() for t in clean_targets}))
    unique_markets = len({(t.market, t.line) for t in clean_targets})

    # Smart initial guess from ML + OU 2.5 if present
    lh0, la0 = initial_lambdas
    ou_25 = next((t.prob for t in clean_targets if t.market == "OU" and t.line is not None and abs(t.line - 2.5) < 1e-6), None)
    ml_map = {t.selection: t.prob for t in clean_targets if t.market == "ML"}
    if ou_25 is not None:
        mu0 = max(1.2, min(4.5, 1.4 + 2.4 * ou_25))
    elif "DRAW" in ml_map:
        mu0 = max(1.5, min(3.8, 3.6 - 3.5 * ml_map["DRAW"]))
    else:
        mu0 = lh0 + la0
    if "HOME" in ml_map and "AWAY" in ml_map:
        share0 = max(0.20, min(0.80, 0.5 + 0.45 * (ml_map["HOME"] - ml_map["AWAY"])))
    else:
        share0 = lh0 / max(lh0 + la0, 1e-6)
    x0 = np.array([max(0.15, min(5.0, mu0 * share0)), max(0.15, min(5.0, mu0 * (1.0 - share0)))], dtype=np.float64)

    def residuals(x: np.ndarray) -> np.ndarray:
        mat = clamped_dixon_coles_matrix(float(x[0]), float(x[1]), rho=rho_val)
        return np.array(
            [t.weight * (_target_prob_from_matrix(mat, t) - t.prob) for t in clean_targets],
            dtype=np.float64,
        )

    res = least_squares(
        residuals,
        x0,
        bounds=([0.08, 0.08], [6.0, 6.0]),
        method="trf",
        xtol=1e-10,
        ftol=1e-10,
        gtol=1e-10,
        max_nfev=200,
    )
    lh_hat = float(res.x[0])
    la_hat = float(res.x[1])
    mat_hat = clamped_dixon_coles_matrix(lh_hat, la_hat, rho=rho_val)
    raw_errs = np.array(
        [_target_prob_from_matrix(mat_hat, t) - t.prob for t in clean_targets],
        dtype=np.float64,
    )
    rmse = float(np.sqrt(np.mean(raw_errs ** 2)))
    return SharpFitResult(
        lam_home=lh_hat,
        lam_away=la_hat,
        rho=rho_val,
        fit_rmse=rmse,
        n_equations=len(clean_targets),
        n_markets=unique_markets,
        market_families=families,
        matrix=mat_hat,
        converged=bool(res.success),
    )


# ---------------------------------------------------------------------------
# Equivalence Shopping (0.00% Model Error)
# ---------------------------------------------------------------------------

def derive_equivalence_benchmarks(
    ml_probs: Optional[Mapping[str, float]] = None,
    ah_home_probs: Optional[Mapping[float, float]] = None,
) -> Dict[Tuple[str, str, Optional[float]], Tuple[float, float, str]]:
    """
    Derive exact 0.00%-model-error cross-market fair benchmarks from Pinnacle quotes:
      Returns dict mapping `(target_market, target_selection, target_signed_line)` ->
        `(fair_prob, active_stake_r, pricing_source)`.

    Identities implemented:
      1. AH -0.5 <-> ML (Home/Away), R = 1.0
      2. AH +0.5 <-> Double Chance (1X/X2) & ML complement, R = 1.0
      3. AH  0.0 <-> Draw No Bet (Home/Away) & ML conditional ratio, R = 1 - P(DRAW)
      4. Synthetic Draw = P(AH HOME +0.5) - P(AH HOME -0.5), R = 1.0
    """
    out: Dict[Tuple[str, str, Optional[float]], Tuple[float, float, str]] = {}

    if ml_probs:
        ph = ml_probs.get("HOME")
        pd = ml_probs.get("DRAW")
        pa = ml_probs.get("AWAY")
        if all(p is not None and isfinite(p) and 0.0 < p < 1.0 for p in (ph, pd, pa)):
            ph_f, pd_f, pa_f = float(ph), float(pd), float(pa)
            # 1. ML -> AH -0.5
            out[("AH", "HOME", -0.5)] = (ph_f, 1.0, "equiv_ml_to_ah_m05")
            out[("AH", "AWAY", -0.5)] = (pa_f, 1.0, "equiv_ml_to_ah_m05")
            # 2. ML -> AH +0.5 and DC
            p_1x = ph_f + pd_f
            p_x2 = pa_f + pd_f
            if 0.0 < p_1x < 1.0:
                out[("AH", "HOME", 0.5)] = (p_1x, 1.0, "equiv_ml_to_ah_p05")
                out[("DC", "1X", None)] = (p_1x, 1.0, "equiv_ml_to_dc")
            if 0.0 < p_x2 < 1.0:
                out[("AH", "AWAY", 0.5)] = (p_x2, 1.0, "equiv_ml_to_ah_p05")
                out[("DC", "X2", None)] = (p_x2, 1.0, "equiv_ml_to_dc")
            # 3. ML -> AH 0.0 & DNB (exact push-adjusted R = 1 - P(DRAW))
            r_dnb = ph_f + pa_f
            if r_dnb > 1e-6:
                p_dnb_h = ph_f / r_dnb
                p_dnb_a = pa_f / r_dnb
                if 0.0 < p_dnb_h < 1.0:
                    out[("AH", "HOME", 0.0)] = (p_dnb_h, r_dnb, "equiv_ml_to_ah_0")
                    out[("DNB", "HOME", None)] = (p_dnb_h, r_dnb, "equiv_ml_to_dnb")
                if 0.0 < p_dnb_a < 1.0:
                    out[("AH", "AWAY", 0.0)] = (p_dnb_a, r_dnb, "equiv_ml_to_ah_0")
                    out[("DNB", "AWAY", None)] = (p_dnb_a, r_dnb, "equiv_ml_to_dnb")

    if ah_home_probs:
        # Canonicalize keys to 2 decimals for exact lookup
        ah = {round(float(k), 2): float(v) for k, v in ah_home_probs.items() if isfinite(v) and 0.0 < v < 1.0}
        # 1. AH -0.5 -> ML HOME / ML AWAY
        if -0.5 in ah:
            p_h = ah[-0.5]
            out[("ML", "HOME", None)] = (p_h, 1.0, "equiv_ah_m05_to_ml")
            # AH AWAY +0.5 == 1 - AH HOME -0.5 == DC X2
            if 0.0 < 1.0 - p_h < 1.0:
                out[("DC", "X2", None)] = (1.0 - p_h, 1.0, "equiv_ah_p05_to_dc")
        if 0.5 in ah:
            p_1x = ah[0.5]
            p_a = 1.0 - p_1x
            if 0.0 < p_a < 1.0:
                out[("ML", "AWAY", None)] = (p_a, 1.0, "equiv_ah_m05_to_ml")
            # 2. AH +0.5 -> DC 1X
            out[("DC", "1X", None)] = (p_1x, 1.0, "equiv_ah_p05_to_dc")
        # 3. AH 0.0 -> DNB
        if 0.0 in ah:
            r_est = 1.0 - float(ml_probs["DRAW"]) if (ml_probs and "DRAW" in ml_probs) else (
                1.0 - (ah[0.5] - ah[-0.5]) if (0.5 in ah and -0.5 in ah and 0.0 < ah[0.5] - ah[-0.5] < 1.0) else None
            )
            if r_est is not None and 0.0 < r_est < 1.0:
                out[("DNB", "HOME", None)] = (ah[0.0], r_est, "equiv_ah_0_to_dnb")
                out[("DNB", "AWAY", None)] = (1.0 - ah[0.0], r_est, "equiv_ah_0_to_dnb")
        # 4. Synthetic Draw = P(AH HOME +0.5) - P(AH HOME -0.5)
        if 0.5 in ah and -0.5 in ah:
            p_draw_synth = ah[0.5] - ah[-0.5]
            if 0.01 < p_draw_synth < 0.99:
                out[("ML", "DRAW", None)] = (p_draw_synth, 1.0, "equiv_synthetic_draw")

    return out


# ---------------------------------------------------------------------------
# End-to-End Fixture Evaluator (Live Raw Boards → Shadow Signals)
# ---------------------------------------------------------------------------

def _extract_soft_quotes(
    books: Mapping[str, Sequence[Optional[float]]],
    index: int,
) -> Tuple[Optional[str], Optional[float], Optional[float], int]:
    """Extract (best_bookmaker, best_soft_odds, soft_median_odds, soft_book_count) excluding sharps & exchanges."""
    soft_quotes: List[Tuple[str, float]] = []
    for book, prices in books.items():
        book_key = str(book).strip().lower()
        if book_key in _SHARP_BOOK_KEYS or is_blocked_exchange(book_key):
            continue
        if len(prices) <= index or not is_valid_odds(prices[index]):
            continue
        soft_quotes.append((str(book), float(prices[index])))
    if not soft_quotes:
        return None, None, None, 0
    best_book, best_odds = min(soft_quotes, key=lambda item: (-item[1], item[0]))
    vals = [p for _, p in soft_quotes]
    med = float(median(vals)) if len(vals) >= STALE_OUTLIER_MIN_BOOKS else None
    return best_book, best_odds, med, len(vals)


def _passes_tier_gate(
    pricing_tier: str,
    true_ev_pct: float,
    naive_ev_pct: float,
    fit_rmse: Optional[float],
) -> bool:
    if not (isfinite(true_ev_pct) and isfinite(naive_ev_pct)):
        return False
    # Reject feed errors (> +15% EV)
    if true_ev_pct > MAX_FEED_EV_PCT or naive_ev_pct > MAX_FEED_EV_PCT:
        return False
    if pricing_tier in (TIER_EQUIVALENCE, TIER_DIRECT_SHARP):
        if true_ev_pct < EQUIV_DIRECT_MIN_EV_PCT:
            return False
        if fit_rmse is not None and fit_rmse > EQUIV_DIRECT_MAX_RMSE:
            return False
        return True
    if pricing_tier == TIER_MATRIX_DERIVED:
        if true_ev_pct < MATRIX_DERIVED_MIN_EV_PCT:
            return False
        if fit_rmse is None or fit_rmse > MATRIX_DERIVED_MAX_RMSE:
            return False
        return True
    return False


def evaluate_fixture_boards(
    boards: Mapping[Tuple[str, Optional[float]], Mapping[str, Sequence[Optional[float]]]],
    *,
    fixture_key: str,
    league_code: str,
    home_team: str,
    away_team: str,
    kickoff_utc: datetime,
    observed_at: datetime,
    provider: str,
    quote_times: Optional[Mapping[Tuple[str, Optional[float]], Mapping[str, Sequence[Optional[datetime]]]]] = None,
    archive_lh: Optional[float] = None,
    archive_la: Optional[float] = None,
    strict_pinnacle: bool = True,
    require_multimarket: bool = True,
) -> Tuple[Optional[SharpFitResult], List[Dict[str, Any]]]:
    """
    Evaluate raw fixture odds boards with Sharp Matrix v2 (SHADOW-ONLY).

    - Uses synchronized (<= 300s) Pinnacle quotes (strict `pinnacle` only by default).
    - Excludes BTTS from the multi-line fit so BTTS is priced independently via MATRIX_DERIVED.
    - Applies worst-case EV across Shin+Power (3-way) and Power+Multiplicative (2-way).
    - Computes exact push-adjusted True EV (R) and 5-outcome Quarter Kelly.
    - Enforces exchange blocklist, stale soft outlier guard, RMSE gates, and >15% feed cap.
    """
    allowed_sharps = ("pinnacle",) if strict_pinnacle else ("pinnacle", "pinnacle+30")

    # Select sharp key per board
    sharp_by_board: Dict[Tuple[str, Optional[float]], Tuple[str, List[float]]] = {}
    for key, books in boards.items():
        market, _ = key
        sides = SIDES.get(market)
        if not sides:
            continue
        for s_key in allowed_sharps:
            if s_key in books and len(books[s_key]) == len(sides) and all(is_valid_odds(v) for v in books[s_key]):
                sharp_by_board[key] = (s_key, [float(v) for v in books[s_key]])
                break

    if not sharp_by_board:
        return None, []

    # Synchronize Pinnacle boards within <= 300s
    primary_sharp = "pinnacle" if any(sk == "pinnacle" for sk, _ in sharp_by_board.values()) else allowed_sharps[0]
    sync_keys = filter_synchronized_market_keys(
        sharp_by_board.keys(),
        quote_times,
        primary_sharp,
        max_sync_delta_seconds=MAX_SYNC_DELTA_SECONDS,
    )
    sharp_by_board = {k: v for k, v in sharp_by_board.items() if k in sync_keys}
    if not sharp_by_board:
        return None, []

    # Collect fit targets (ML + OU + AH only; BTTS strictly excluded)
    fit_targets: List[FitTarget] = []
    ml_probs_worst: Dict[str, float] = {}
    ah_home_probs_worst: Dict[float, float] = {}
    fit_families: set[str] = set()

    for (market, raw_line), (_, raw_prices) in sorted(sharp_by_board.items(), key=lambda kv: (kv[0][0], -999.0 if kv[0][1] is None else float(kv[0][1]))):
        if market == "BTTS":
            continue
        methods = devig_all_methods(market, raw_prices)
        if market == "ML":
            # Use Shin for central fit target (matches SALMO canonical 3-way de-vig)
            shin_p = methods["shin"]
            fit_families.add("ML")
            for idx, sel in enumerate(SIDES["ML"]):
                fit_targets.append(FitTarget("ML", sel, None, float(shin_p[idx])))
                ml_probs_worst[sel] = min(float(m[idx]) for m in methods.values())
        elif market == "OU" and raw_line is not None:
            power_p = methods["power"]
            fit_families.add("OU")
            fit_targets.append(FitTarget("OU", "OVER", float(raw_line), float(power_p[0])))
        elif market == "AH" and raw_line is not None:
            power_p = methods["power"]
            fit_families.add("AH")
            fit_targets.append(FitTarget("AH", "HOME", float(raw_line), float(power_p[0])))
            ah_home_probs_worst[round(float(raw_line), 2)] = min(float(m[0]) for m in methods.values())

    if require_multimarket and len(fit_families) < 2:
        return None, []

    fit = fit_sharp_matrix(fit_targets, league_code=league_code)
    if fit is None or not fit.converged:
        return fit, []

    equiv_map = derive_equivalence_benchmarks(
        ml_probs=ml_probs_worst if len(ml_probs_worst) == 3 else None,
        ah_home_probs=ah_home_probs_worst if ah_home_probs_worst else None,
    )

    signals: List[Dict[str, Any]] = []
    for (market, raw_line), books in sorted(boards.items(), key=lambda kv: (kv[0][0], -999.0 if kv[0][1] is None else float(kv[0][1]))):
        sides = SIDES.get(market)
        if not sides:
            continue

        direct_sharp = sharp_by_board.get((market, raw_line))
        for idx, selection in enumerate(sides):
            signed_line = (
                None if raw_line is None
                else (-float(raw_line) if (market == "AH" and selection == "AWAY") else float(raw_line))
            )
            if signed_line is not None and abs(signed_line) < 1e-12:
                signed_line = 0.0
            best_book, best_odds, med_odds, soft_count = _extract_soft_quotes(books, idx)
            if best_book is None or best_odds is None:
                continue
            if is_stale_soft_outlier(best_odds, med_odds, soft_count):
                continue

            mat_dist = five_outcome_distribution(fit.matrix, market, signed_line, selection)
            equiv_key = (market, selection, None if signed_line is None else round(signed_line, 2))
            equiv = equiv_map.get(equiv_key)

            # Decide tier and conservative fair probability
            pricing_tier: str
            pricing_source: str
            sharp_source_used: str
            fair_prob: float
            eval_dist: FiveOutcomeDist

            if market == "BTTS":
                # BTTS is ALWAYS MATRIX_DERIVED (independent of Pinnacle BTTS)
                pricing_tier = TIER_MATRIX_DERIVED
                pricing_source = "sharp_matrix_v2_btts"
                sharp_source_used = primary_sharp
                fair_prob = mat_dist.fair_cover_prob
                eval_dist = mat_dist
            elif equiv is not None and direct_sharp is None:
                # Pure Equivalence Shopping (0% model error, no direct Pinnacle line)
                eq_prob, eq_r, eq_src = equiv
                pricing_tier = TIER_EQUIVALENCE
                pricing_source = eq_src
                sharp_source_used = primary_sharp
                fair_prob = eq_prob
                if market == "AH" and signed_line is not None and abs(signed_line) < 1e-9:
                    # Exact DNB / AH 0.0 3-outcome distribution using exact R = 1 - P(DRAW)
                    eval_dist = FiveOutcomeDist(eq_prob * eq_r, 0.0, max(0.0, 1.0 - eq_r), 0.0, (1.0 - eq_prob) * eq_r)
                else:
                    eval_dist = FiveOutcomeDist(eq_prob, 0.0, 0.0, 0.0, 1.0 - eq_prob)
            elif direct_sharp is not None:
                s_key, s_prices = direct_sharp
                direct_worst_prob, _ = worst_case_devig_prob(market, s_prices, idx)
                sharp_source_used = s_key
                if equiv is not None and equiv[0] <= direct_worst_prob:
                    # Cross-market equivalence is tighter (more conservative) than direct
                    eq_prob, eq_r, eq_src = equiv
                    pricing_tier = TIER_EQUIVALENCE
                    pricing_source = f"{eq_src}_conservative"
                    fair_prob = eq_prob
                    eval_dist = (
                        FiveOutcomeDist(eq_prob * eq_r, 0.0, max(0.0, 1.0 - eq_r), 0.0, (1.0 - eq_prob) * eq_r)
                        if (market == "AH" and signed_line is not None and abs(signed_line) < 1e-9)
                        else FiveOutcomeDist(eq_prob, 0.0, 0.0, 0.0, 1.0 - eq_prob)
                    )
                else:
                    pricing_tier = TIER_DIRECT_SHARP
                    pricing_source = f"direct_{s_key}_worst_devig"
                    fair_prob = direct_worst_prob
                    eval_dist = anchor_five_outcome_dist(mat_dist, fair_prob)
            else:
                # Alternate line not directly quoted by Pinnacle -> MATRIX_DERIVED
                pricing_tier = TIER_MATRIX_DERIVED
                pricing_source = "sharp_matrix_v2_alt_line"
                sharp_source_used = primary_sharp
                fair_prob = mat_dist.fair_cover_prob
                eval_dist = mat_dist

            if not (0.01 < fair_prob < 0.99):
                continue

            true_ev_pct = 100.0 * eval_dist.true_ev(best_odds)
            naive_ev_pct = 100.0 * eval_dist.naive_ev(best_odds)
            if not _passes_tier_gate(pricing_tier, true_ev_pct, naive_ev_pct, fit.fit_rmse):
                continue

            q_kelly_pct = 100.0 * five_outcome_kelly_fraction(eval_dist, best_odds, kelly_scale=0.25)
            signals.append(
                {
                    "observed_at": observed_at,
                    "fixture_key": fixture_key,
                    "league_code": league_code,
                    "home_team": home_team,
                    "away_team": away_team,
                    "kickoff_utc": kickoff_utc,
                    "provider": provider,
                    "market": market,
                    "selection": selection,
                    "line": signed_line,
                    "pricing_tier": pricing_tier,
                    "pricing_source": pricing_source,
                    "sharp_source": sharp_source_used,
                    "best_bookmaker": best_book,
                    "best_soft_odds": round(float(best_odds), 6),
                    "soft_median_odds": round(float(med_odds), 6) if med_odds is not None else None,
                    "soft_book_count": int(soft_count),
                    "fair_odds": round(1.0 / fair_prob, 6),
                    "active_stake_r": round(float(eval_dist.active_stake_r), 6),
                    "true_ev_pct": round(float(true_ev_pct), 4),
                    "naive_ev_pct": round(float(naive_ev_pct), 4),
                    "quarter_kelly_pct": round(float(q_kelly_pct), 4),
                    "fit_rmse": round(float(fit.fit_rmse), 6),
                    "implied_lh": round(float(fit.lam_home), 5),
                    "implied_la": round(float(fit.lam_away), 5),
                    "archive_lh": round(float(archive_lh), 5) if archive_lh is not None else None,
                    "archive_la": round(float(archive_la), 5) if archive_la is not None else None,
                }
            )

    return fit, signals


# ---------------------------------------------------------------------------
# Phase 11K — Locked SHADOW-Only Multi-Market Signal Logger
# (DIRECT_SHARP AH/OU + MATRIX_DERIVED Alt-OU/BTTS + Outlier Flagging)
# ---------------------------------------------------------------------------

def _canonical_line_key(line: Optional[float]) -> str:
    if line is None:
        return "NONE"
    val = Decimal(str(line)).quantize(Decimal("0.001"))
    return format(abs(val) if val == 0 else val, ".3f")


def _extract_board_book_timestamp(
    quote_times: Optional[Mapping[Tuple[str, Optional[float]], Mapping[str, Sequence[Optional[datetime]]]]],
    board_key: Tuple[str, Optional[float]],
    book: str,
    side_index: Optional[int] = None,
) -> Optional[datetime]:
    """Return genuine provider timestamp for `(board_key, book[, side_index])` or None (never fabricated)."""
    if not quote_times:
        return None
    ts_list = (quote_times.get(board_key) or {}).get(book)
    if not ts_list:
        return None
    if side_index is not None and 0 <= side_index < len(ts_list):
        ts = ts_list[side_index]
        if isinstance(ts, datetime):
            return ts
    valid = [t for t in ts_list if isinstance(t, datetime)]
    return max(valid) if valid else None


def _is_half_line(line: Optional[float]) -> bool:
    if line is None:
        return False
    return abs((float(line) % 1.0) - 0.5) < 1e-6


def _resolve_quote_ts_source(
    pinnacle_quote_at: Optional[datetime],
    soft_quote_at: Optional[datetime],
) -> str:
    if pinnacle_quote_at is not None and soft_quote_at is not None:
        return "provider_bookmaker_changed_at"
    if pinnacle_quote_at is not None or soft_quote_at is not None:
        return "partial_provider_timestamp"
    return "unavailable"


def _select_main_line(probs_by_line: Mapping[float, float], *, prefer_target: Optional[float] = None) -> float:
    """Pick the most balanced line (fair prob closest to 0.50); tie-break deterministically."""
    return min(
        probs_by_line.keys(),
        key=lambda lv: (
            round(abs(probs_by_line[lv] - 0.5), 9),
            abs(lv - prefer_target) if prefer_target is not None else abs(lv),
            lv,
        ),
    )


def build_phase11k_shadow_signals(
    boards: Mapping[Tuple[str, Optional[float]], Mapping[str, Sequence[Optional[float]]]],
    *,
    fixture_key: str,
    league_code: str,
    home_team: str,
    away_team: str,
    kickoff_utc: datetime,
    observed_at: datetime,
    provider: str,
    quote_times: Optional[Mapping[Tuple[str, Optional[float]], Mapping[str, Sequence[Optional[datetime]]]]] = None,
    fallback_grid: Optional[np.ndarray] = None,
    archive_lh: Optional[float] = None,
    archive_la: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """
    Build Phase 11K locked (`experiment_rule_version = 'phase11k_v1'`) SHADOW-ONLY
    signals across two strictly separated tracks:

      Track 1 — `DIRECT_SHARP` (AH & OU, same-line Pinnacle only, no matrix pricing):
        - Requires exact `'pinnacle'` (rejects `'pinnacle+30'` and all exchanges)
          quoting the exact same `(market, line)` within `<= 300s`.
        - Covers `.0`, `.25`, `.5`, and `.75` lines with exact push-adjusted
          `EV = W * (odds - 1) - L` using worst-case 2-way de-vig (Power + Multiplicative).
        - Gate: `2.0% <= true_ev_pct <= 15.0%`.

      Track 2 — `MATRIX_DERIVED` (Alternate OU not quoted by Pinnacle, plus BTTS):
        - Multi-line Pinnacle fit on synchronized (`<= 300s`) 1X2 + main OU + main AH
          with clamped 13x13 Dixon-Coles and league prior rho; gate `fit_rmse <= 0.015`.
        - Alternate OU (absent from Pinnacle): `3.0% <= true_ev_pct <= 15.0%`.
        - BTTS YES: `3.0% <= true_ev_pct <= 15.0%`.
        - BTTS NO: `5.0% <= true_ev_pct <= 15.0%` (absorbs DC systematic negative bias).

    Outlier Flagging (NEVER drops `> 1.05x` median):
      - Sets `is_outlier = True` iff `soft_book_count >= 3` and
        `best_soft_odds > soft_median_odds * 1.05`, records `median_premium_pct`,
        and records genuine provider `pinnacle_quote_at` & `soft_quote_at` (or NULL).
    """
    canonical_prov = {
        "the_odds_api": "the-odds-api",
        "the-odds-api": "the-odds-api",
        "oddspapi": "oddspapi",
    }.get(str(provider).strip().lower())
    if canonical_prov is None:
        raise ValueError(f"Unsupported provider: {provider}")
    if observed_at >= kickoff_utc:
        return []

    # Step 1: Collect strict 'pinnacle' boards only (rejects pinnacle+30, singbet, sbobet)
    raw_pinnacle_boards: Dict[Tuple[str, Optional[float]], List[float]] = {}
    for key, books in boards.items():
        market, _ = key
        sides = SIDES.get(market)
        if not sides:
            continue
        pin_prices = books.get("pinnacle")
        if pin_prices is None or len(pin_prices) != len(sides) or not all(is_valid_odds(v) for v in pin_prices):
            continue
        # Within-board outcome timestamp sync check (<= 300s) when quote_times provided
        if quote_times:
            ts_list = (quote_times.get(key) or {}).get("pinnacle")
            if ts_list:
                valid_ts = [t for t in ts_list if isinstance(t, datetime)]
                if len(valid_ts) == len(ts_list) and (max(valid_ts) - min(valid_ts)).total_seconds() > MAX_SYNC_DELTA_SECONDS:
                    continue
        raw_pinnacle_boards[key] = [float(v) for v in pin_prices]

    if not raw_pinnacle_boards:
        return []

    # Step 2: Synchronized Pinnacle subset (<= 300s across markets) for Track 2 multi-line fit
    sync_pin_keys = filter_synchronized_market_keys(
        raw_pinnacle_boards.keys(),
        quote_times,
        "pinnacle",
        max_sync_delta_seconds=MAX_SYNC_DELTA_SECONDS,
    )
    sync_pinnacle_boards = {k: v for k, v in raw_pinnacle_boards.items() if k in sync_pin_keys}

    # Build Track 2 multi-line fit: Pinnacle 1X2 + main OU + main AH (BTTS strictly excluded)
    fit: Optional[SharpFitResult] = None
    fit_pinnacle_ts: Optional[datetime] = None
    if ("ML", None) in sync_pinnacle_boards:
        ml_prices = sync_pinnacle_boards[("ML", None)]
        ml_shin = devig_all_methods("ML", ml_prices)["shin"]
        ou_power_by_line: Dict[float, float] = {}
        ah_power_by_line: Dict[float, float] = {}
        for (mkt, raw_line), prices in sync_pinnacle_boards.items():
            if mkt == "OU" and raw_line is not None:
                ou_power_by_line[float(raw_line)] = devig_all_methods("OU", prices)["power"][0]
            elif mkt == "AH" and raw_line is not None:
                ah_power_by_line[float(raw_line)] = devig_all_methods("AH", prices)["power"][0]

        if ou_power_by_line:
            main_ou_line = _select_main_line(ou_power_by_line, prefer_target=2.5)
            fit_targets: List[FitTarget] = [
                FitTarget("ML", sel, None, float(ml_shin[i])) for i, sel in enumerate(SIDES["ML"])
            ]
            fit_targets.append(FitTarget("OU", "OVER", main_ou_line, float(ou_power_by_line[main_ou_line])))
            used_fit_keys: List[Tuple[str, Optional[float]]] = [("ML", None), ("OU", main_ou_line)]

            if ah_power_by_line:
                main_ah_line = _select_main_line(ah_power_by_line, prefer_target=0.0)
                fit_targets.append(FitTarget("AH", "HOME", main_ah_line, float(ah_power_by_line[main_ah_line])))
                used_fit_keys.append(("AH", main_ah_line))

            cand_fit = fit_sharp_matrix(fit_targets, league_code=league_code)
            if cand_fit is not None and cand_fit.converged:
                fit = cand_fit
                fit_timestamps = [
                    ts
                    for k in used_fit_keys
                    for ts in [_extract_board_book_timestamp(quote_times, k, "pinnacle")]
                    if ts is not None
                ]
                fit_pinnacle_ts = max(fit_timestamps) if fit_timestamps else None

    # Risk-structure matrix used ONLY to obtain push/half-push R on Track 1 .0/.25/.75 lines
    risk_matrix: Optional[np.ndarray] = (
        fit.matrix if fit is not None else fallback_grid
    )
    rho_prior = league_rho(league_code)

    signals: List[Dict[str, Any]] = []
    ordered_boards = sorted(
        boards.items(),
        key=lambda kv: (kv[0][0], -999.0 if kv[0][1] is None else float(kv[0][1])),
    )

    for board_key, books in ordered_boards:
        market, raw_line = board_key
        sides = SIDES.get(market)
        if not sides:
            continue

        # ------------------------------------------------------------------
        # Track 1: DIRECT_SHARP for AH and OU (exact same-line Pinnacle)
        # ------------------------------------------------------------------
        if market in ("AH", "OU") and raw_line is not None and board_key in sync_pinnacle_boards:
            pin_prices = sync_pinnacle_boards[board_key]
            for idx, selection in enumerate(sides):
                signed_line = -float(raw_line) if (market == "AH" and selection == "AWAY") else float(raw_line)
                if abs(signed_line) < 1e-12:
                    signed_line = 0.0
                best_book, best_odds, med_odds, soft_count = _extract_soft_quotes(books, idx)
                if best_book is None or best_odds is None:
                    continue

                fair_prob, _ = worst_case_devig_prob(market, pin_prices, idx)
                if not (0.01 < fair_prob < 0.99):
                    continue

                if _is_half_line(signed_line):
                    eval_dist = FiveOutcomeDist(fair_prob, 0.0, 0.0, 0.0, 1.0 - fair_prob)
                else:
                    rmat = risk_matrix if risk_matrix is not None else clamped_dixon_coles_matrix(1.35, 1.15, rho=rho_prior)
                    base_dist = five_outcome_distribution(rmat, market, signed_line, selection)
                    eval_dist = anchor_five_outcome_dist(base_dist, fair_prob)

                true_ev_pct = 100.0 * eval_dist.true_ev(best_odds)
                naive_ev_pct = 100.0 * eval_dist.naive_ev(best_odds)
                if not (isfinite(true_ev_pct) and isfinite(naive_ev_pct)):
                    continue
                rounded_true_ev = round(float(true_ev_pct), 4)
                if not (PHASE11K_DIRECT_MIN_EV_PCT <= rounded_true_ev <= PHASE11K_MAX_EV_PCT):
                    continue

                rounded_best_odds = round(float(best_odds), 6)
                rounded_med_odds = round(float(med_odds), 6) if med_odds is not None else None
                rounded_active_r = min(1.0, max(0.0, round(float(eval_dist.active_stake_r), 6)))
                if rounded_best_odds <= 1.0 or (rounded_med_odds is not None and rounded_med_odds <= 1.0) or rounded_active_r <= 0.0:
                    continue

                outlier_flag = is_stale_soft_outlier(best_odds, med_odds, soft_count)
                med_prem = round(100.0 * (best_odds / med_odds - 1.0), 4) if med_odds is not None else None
                pin_ts = _extract_board_book_timestamp(quote_times, board_key, "pinnacle", idx)
                soft_ts = _extract_board_book_timestamp(quote_times, board_key, best_book, idx)
                q_kelly_pct = max(0.0, round(100.0 * five_outcome_kelly_fraction(eval_dist, best_odds, kelly_scale=0.25), 4))

                signals.append(
                    {
                        "observed_at": observed_at,
                        "fixture_key": fixture_key,
                        "league_code": league_code,
                        "home_team": home_team,
                        "away_team": away_team,
                        "kickoff_utc": kickoff_utc,
                        "provider": canonical_prov,
                        "market": market,
                        "selection": selection,
                        "line": signed_line,
                        "line_key": _canonical_line_key(signed_line),
                        "experiment_rule_version": EXPERIMENT_RULE_VERSION,
                        "pricing_type": PRICING_TYPE_DIRECT_SHARP,
                        "pricing_source": "direct_pinnacle_same_line_worst_devig",
                        "sharp_source": "pinnacle",
                        "best_bookmaker": best_book,
                        "best_soft_odds": rounded_best_odds,
                        "soft_median_odds": rounded_med_odds,
                        "soft_book_count": int(soft_count),
                        "is_outlier": bool(outlier_flag),
                        "median_premium_pct": med_prem,
                        "pinnacle_quote_at": pin_ts,
                        "soft_quote_at": soft_ts,
                        "quote_ts_source": _resolve_quote_ts_source(pin_ts, soft_ts),
                        "fair_odds": round(1.0 / fair_prob, 6),
                        "fair_prob": round(float(fair_prob), 8),
                        "active_stake_r": rounded_active_r,
                        "true_ev_pct": rounded_true_ev,
                        "naive_ev_pct": round(float(naive_ev_pct), 4),
                        "quarter_kelly_pct": q_kelly_pct,
                        "fit_rmse": round(float(fit.fit_rmse), 6) if fit is not None else None,
                        "implied_lh": round(float(fit.lam_home), 5) if fit is not None else None,
                        "implied_la": round(float(fit.lam_away), 5) if fit is not None else None,
                        "archive_lh": round(float(archive_lh), 5) if archive_lh is not None else None,
                        "archive_la": round(float(archive_la), 5) if archive_la is not None else None,
                    }
                )
            continue

        # ------------------------------------------------------------------
        # Track 2: MATRIX_DERIVED for Alternate OU (absent from Pinnacle) & BTTS
        # ------------------------------------------------------------------
        if fit is None or fit.fit_rmse > PHASE11K_MATRIX_MAX_RMSE:
            continue

        is_alt_ou = market == "OU" and raw_line is not None and board_key not in raw_pinnacle_boards
        is_btts = market == "BTTS"
        if not (is_alt_ou or is_btts):
            continue

        for idx, selection in enumerate(sides):
            signed_line = None if raw_line is None else float(raw_line)
            best_book, best_odds, med_odds, soft_count = _extract_soft_quotes(books, idx)
            if best_book is None or best_odds is None:
                continue

            eval_dist = five_outcome_distribution(fit.matrix, market, signed_line, selection)
            fair_prob = eval_dist.fair_cover_prob
            if not (0.01 < fair_prob < 0.99):
                continue

            true_ev_pct = 100.0 * eval_dist.true_ev(best_odds)
            naive_ev_pct = 100.0 * eval_dist.naive_ev(best_odds)
            if not (isfinite(true_ev_pct) and isfinite(naive_ev_pct)):
                continue

            if is_alt_ou:
                min_ev = PHASE11K_MATRIX_OU_ALT_MIN_EV_PCT
                pricing_source = "sharp_matrix_v2_ou_alt"
            elif selection == "YES":
                min_ev = PHASE11K_MATRIX_BTTS_YES_MIN_EV_PCT
                pricing_source = "sharp_matrix_v2_btts_yes"
            else:
                min_ev = PHASE11K_MATRIX_BTTS_NO_MIN_EV_PCT
                pricing_source = "sharp_matrix_v2_btts_no"

            rounded_true_ev = round(float(true_ev_pct), 4)
            if not (min_ev <= rounded_true_ev <= PHASE11K_MAX_EV_PCT):
                continue

            rounded_best_odds = round(float(best_odds), 6)
            rounded_med_odds = round(float(med_odds), 6) if med_odds is not None else None
            rounded_active_r = min(1.0, max(0.0, round(float(eval_dist.active_stake_r), 6)))
            if rounded_best_odds <= 1.0 or (rounded_med_odds is not None and rounded_med_odds <= 1.0) or rounded_active_r <= 0.0:
                continue

            outlier_flag = is_stale_soft_outlier(best_odds, med_odds, soft_count)
            med_prem = round(100.0 * (best_odds / med_odds - 1.0), 4) if med_odds is not None else None
            soft_ts = _extract_board_book_timestamp(quote_times, board_key, best_book, idx)
            q_kelly_pct = max(0.0, round(100.0 * five_outcome_kelly_fraction(eval_dist, best_odds, kelly_scale=0.25), 4))

            signals.append(
                {
                    "observed_at": observed_at,
                    "fixture_key": fixture_key,
                    "league_code": league_code,
                    "home_team": home_team,
                    "away_team": away_team,
                    "kickoff_utc": kickoff_utc,
                    "provider": canonical_prov,
                    "market": market,
                    "selection": selection,
                    "line": signed_line,
                    "line_key": _canonical_line_key(signed_line),
                    "experiment_rule_version": EXPERIMENT_RULE_VERSION,
                    "pricing_type": PRICING_TYPE_MATRIX_DERIVED,
                    "pricing_source": pricing_source,
                    "sharp_source": "pinnacle",
                    "best_bookmaker": best_book,
                    "best_soft_odds": rounded_best_odds,
                    "soft_median_odds": rounded_med_odds,
                    "soft_book_count": int(soft_count),
                    "is_outlier": bool(outlier_flag),
                    "median_premium_pct": med_prem,
                    "pinnacle_quote_at": fit_pinnacle_ts,
                    "soft_quote_at": soft_ts,
                    "quote_ts_source": _resolve_quote_ts_source(fit_pinnacle_ts, soft_ts),
                    "fair_odds": round(1.0 / fair_prob, 6),
                    "fair_prob": round(float(fair_prob), 8),
                    "active_stake_r": rounded_active_r,
                    "true_ev_pct": rounded_true_ev,
                    "naive_ev_pct": round(float(naive_ev_pct), 4),
                    "quarter_kelly_pct": q_kelly_pct,
                    "fit_rmse": round(float(fit.fit_rmse), 6),
                    "implied_lh": round(float(fit.lam_home), 5),
                    "implied_la": round(float(fit.lam_away), 5),
                    "archive_lh": round(float(archive_lh), 5) if archive_lh is not None else None,
                    "archive_la": round(float(archive_la), 5) if archive_la is not None else None,
                }
            )

    return signals
