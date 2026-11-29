"""
SALMO / HandicapLab — Rigorous Market De-Vigging & Asian Handicap Settlement Utilities.

Implements:
1. 2-way Power Method (solving (1/o1)^k + (1/o2)^k = 1 via Brent's / bisection solver)
2. 3-way Shin's Method (solving for insider-trading fraction z in [0, 1) with Power fallback)
3. Pure quarter-line Asian Handicap settlement (`settle_asian_handicap`)
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import Callable, List, Literal, Optional, Sequence, Tuple

logger = logging.getLogger(__name__)

AHSide = Literal["home", "away"]
AHOutcome = Literal["WIN", "HALF_WIN", "PUSH", "HALF_LOSS", "LOSS"]

SIMPLEX_TOLERANCE = 1e-6


@dataclass(frozen=True)
class Devig2WayResult:
    prob_1: float
    prob_2: float
    overround: float
    exponent_k: float
    method: str = "power"


@dataclass(frozen=True)
class Devig3WayResult:
    prob_h: float
    prob_d: float
    prob_a: float
    overround: float
    shin_z: float
    method: str = "shin"


@dataclass(frozen=True)
class AHSettlementResult:
    outcome: AHOutcome
    pnl_multiplier: float


def _is_valid_odds(val: Optional[float]) -> bool:
    return val is not None and isinstance(val, (int, float)) and math.isfinite(val) and val > 1.0


def _bisect_or_brent(
    fn: Callable[[float], float],
    lo: float,
    hi: float,
    tol: float = 1e-12,
    max_iter: int = 200,
) -> float:
    """
    Find root of monotonic continuous scalar function `fn` on [lo, hi].
    Uses scipy.optimize.brentq when installed, with an exact pure-Python bisection fallback.
    """
    try:
        from scipy.optimize import brentq  # type: ignore

        return float(brentq(fn, lo, hi, xtol=tol, maxiter=max_iter))
    except ImportError:
        pass

    f_lo = fn(lo)
    f_hi = fn(hi)
    if abs(f_lo) <= tol:
        return lo
    if abs(f_hi) <= tol:
        return hi
    if f_lo * f_hi > 0:
        raise ValueError(f"Root not bracketed on [{lo}, {hi}]: f(lo)={f_lo}, f(hi)={f_hi}")

    a, b = lo, hi
    fa = f_lo
    for _ in range(max_iter):
        mid = 0.5 * (a + b)
        fm = fn(mid)
        if abs(fm) <= tol or (b - a) <= tol:
            return mid
        if fa * fm <= 0:
            b = mid
        else:
            a = mid
            fa = fm
    return 0.5 * (a + b)


def devig_power_nway(odds: Sequence[Optional[float]]) -> Optional[Tuple[List[float], float, float]]:
    """
    Generalized N-way Power de-vigging solving sum((1 / o_i)^k) = 1 for k > 0.
    Returns (fair_probs, overround, k) or None if any odds value is invalid.
    """
    if len(odds) < 2 or not all(_is_valid_odds(o) for o in odds):
        return None

    implied = [1.0 / float(o) for o in odds]  # type: ignore[arg-type]
    overround = sum(implied)

    if abs(overround - 1.0) <= 1e-12:
        return implied, overround, 1.0

    def obj(k: float) -> float:
        return sum(q ** k for q in implied) - 1.0

    lo = 1e-6
    hi = 2.0
    while obj(hi) > 0 and hi < 1e6:
        hi *= 2.0
    if obj(lo) < 0 or obj(hi) > 0:
        # Degenerate extreme bracket fallback
        probs = [q / overround for q in implied]
        return probs, overround, 1.0

    k_star = _bisect_or_brent(obj, lo, hi, tol=1e-12)
    probs = [q ** k_star for q in implied]
    total = sum(probs)
    if abs(total - 1.0) > SIMPLEX_TOLERANCE:
        probs = [p / total for p in probs]
    return probs, overround, k_star


def devig_power_2way(
    odds_1: Optional[float],
    odds_2: Optional[float],
) -> Optional[Devig2WayResult]:
    """
    Power method de-vigging for 2-way markets (Asian Handicap, Over/Under 2.5).
    Solves (1/o1)^k + (1/o2)^k = 1 and verifies sum(p_i) = 1.0 +/- 1e-6.
    """
    res = devig_power_nway((odds_1, odds_2))
    if res is None:
        return None
    probs, overround, k_star = res
    p1, p2 = probs[0], probs[1]
    assert abs((p1 + p2) - 1.0) <= SIMPLEX_TOLERANCE, f"Power 2-way simplex violation: {p1 + p2}"
    return Devig2WayResult(
        prob_1=round(p1, 6),
        prob_2=round(p2, 6),
        overround=round(overround, 5),
        exponent_k=round(k_star, 6),
        method="power",
    )


def devig_shin_3way(
    odds_h: Optional[float],
    odds_d: Optional[float],
    odds_a: Optional[float],
) -> Optional[Devig3WayResult]:
    """
    Shin's (1991/1993) method for 3-way 1X2 / Moneyline markets.
    Solves for insider-trading fraction z in [0, 1) such that:
        sum_i [ (sqrt(z^2 + 4*(1-z)*(q_i^2)/S) - z) / (2*(1-z)) ] = 1
    where q_i = 1 / odds_i and S = sum(q_i).
    Falls back cleanly to 3-way Power method (with warning) if solver fails or S <= 1.0.
    """
    if not (_is_valid_odds(odds_h) and _is_valid_odds(odds_d) and _is_valid_odds(odds_a)):
        return None

    q = [1.0 / float(odds_h), 1.0 / float(odds_d), 1.0 / float(odds_a)]  # type: ignore[arg-type]
    s_sum = sum(q)

    # Zero-vig or slight arbitrage quote (S <= 1.0): Shin z >= 0 is undefined; use Power method
    if s_sum <= 1.0 + 1e-12:
        power_res = devig_power_nway((odds_h, odds_d, odds_a))
        if power_res is None:
            return None
        probs, overround, _ = power_res
        return Devig3WayResult(
            prob_h=round(probs[0], 6),
            prob_d=round(probs[1], 6),
            prob_a=round(probs[2], 6),
            overround=round(overround, 5),
            shin_z=0.0,
            method="power_zero_vig",
        )

    def shin_probs(z: float) -> List[float]:
        denom = 2.0 * (1.0 - z)
        return [
            (math.sqrt(z * z + 4.0 * (1.0 - z) * (qi * qi) / s_sum) - z) / denom
            for qi in q
        ]

    def shin_obj(z: float) -> float:
        return sum(shin_probs(z)) - 1.0

    try:
        z_star = _bisect_or_brent(shin_obj, 0.0, 1.0 - 1e-9, tol=1e-12)
        probs = shin_probs(z_star)
        total = sum(probs)
        if abs(total - 1.0) > SIMPLEX_TOLERANCE:
            raise ValueError(f"Shin probabilities failed simplex check: sum={total}")
        # Round carefully while preserving exact 6-decimal simplex sum == 1.000000
        ph = round(probs[0], 6)
        pd = round(probs[1], 6)
        pa = round(1.0 - ph - pd, 6)
        assert abs((ph + pd + pa) - 1.0) <= SIMPLEX_TOLERANCE
        return Devig3WayResult(
            prob_h=ph,
            prob_d=pd,
            prob_a=pa,
            overround=round(s_sum, 5),
            shin_z=round(z_star, 6),
            method="shin",
        )
    except Exception as exc:
        logger.warning(
            "Shin 3-way solver did not converge for odds=(%s, %s, %s): %s; falling back to Power method.",
            odds_h,
            odds_d,
            odds_a,
            exc,
        )
        power_res = devig_power_nway((odds_h, odds_d, odds_a))
        if power_res is None:
            return None
        probs, overround, _ = power_res
        ph = round(probs[0], 6)
        pd = round(probs[1], 6)
        pa = round(1.0 - ph - pd, 6)
        return Devig3WayResult(
            prob_h=ph,
            prob_d=pd,
            prob_a=pa,
            overround=round(overround, 5),
            shin_z=0.0,
            method="power_fallback",
        )


def settle_asian_handicap(
    home_goals: int,
    away_goals: int,
    line: float,
    side: AHSide,
) -> AHSettlementResult:
    """
    Pure Asian Handicap settlement engine supporting full (0, +/-1), half (+/-0.5, +/-1.5),
    and quarter (+/-0.25, +/-0.75) lines.

    Convention: `line` is the handicap applied to the chosen `side`.
      e.g. Home -0.25 -> side='home', line=-0.25
           Away +0.25 -> side='away', line=+0.25

    Returns AHSettlementResult(outcome, pnl_multiplier) where:
      WIN -> +1.0, HALF_WIN -> +0.5, PUSH -> 0.0, HALF_LOSS -> -0.5, LOSS -> -1.0
    """
    side_norm = side.strip().lower()
    if side_norm not in {"home", "away"}:
        raise ValueError(f"Invalid AH side: {side!r} (expected 'home' or 'away')")
    if home_goals < 0 or away_goals < 0:
        raise ValueError(f"Goals cannot be negative: home={home_goals}, away={away_goals}")

    scaled = line * 4.0
    if abs(scaled - round(scaled)) > 1e-6:
        raise ValueError(f"AH line must be a multiple of 0.25, got {line}")

    diff = float(home_goals - away_goals) if side_norm == "home" else float(away_goals - home_goals)
    quarter_units = abs(int(round(scaled)))

    if quarter_units % 2 == 1:
        # Quarter line splits 50/50 across (line - 0.25) and (line + 0.25)
        adj1 = diff + (line - 0.25)
        adj2 = diff + (line + 0.25)
        r1 = 1 if adj1 > 1e-9 else (-1 if adj1 < -1e-9 else 0)
        r2 = 1 if adj2 > 1e-9 else (-1 if adj2 < -1e-9 else 0)
        score = r1 + r2
        if score == 2:
            return AHSettlementResult("WIN", 1.0)
        if score == 1:
            return AHSettlementResult("HALF_WIN", 0.5)
        if score == 0:
            return AHSettlementResult("PUSH", 0.0)
        if score == -1:
            return AHSettlementResult("HALF_LOSS", -0.5)
        return AHSettlementResult("LOSS", -1.0)

    adj = diff + line
    if adj > 1e-9:
        return AHSettlementResult("WIN", 1.0)
    if adj < -1e-9:
        return AHSettlementResult("LOSS", -1.0)
    return AHSettlementResult("PUSH", 0.0)


def compute_ah_profit(outcome: AHOutcome, decimal_odds: float, stake: float = 1.0) -> float:
    """Compute exact PnL in stake units for a settled Asian Handicap wager."""
    if not _is_valid_odds(decimal_odds):
        raise ValueError(f"Invalid decimal odds: {decimal_odds}")
    if outcome == "WIN":
        return round((decimal_odds - 1.0) * stake, 6)
    if outcome == "HALF_WIN":
        return round(0.5 * (decimal_odds - 1.0) * stake, 6)
    if outcome == "PUSH":
        return 0.0
    if outcome == "HALF_LOSS":
        return round(-0.5 * stake, 6)
    if outcome == "LOSS":
        return round(-1.0 * stake, 6)
    raise ValueError(f"Unknown AH outcome: {outcome!r}")
