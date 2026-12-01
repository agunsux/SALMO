"""
SALMO / HandicapLab — Exact 5-Outcome Asian Totals, Asian Handicap, ML & BTTS Pricing Engine.

Supports ALL Asian Total Goal Lines (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5,
2.75, 3.0, 3.25, 3.5, 3.75, 4.0, 4.25, 4.5) and ALL quarter/half/integer Asian Handicaps
with exact 1-Unit settlement, Power (2-way) & Shin (3-way) de-vigging, exact split-line EV,
and zero-leakage sharp-odds score-matrix fallback.
"""
from __future__ import annotations

from decimal import Decimal
import math
from math import isfinite
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import minimize_scalar

from pipelines.quant.score_matrix import (
    dixon_coles_matrix,
    _HOME_WIN_MASK,
    _AWAY_WIN_MASK,
)

SIDES: Dict[str, Tuple[str, ...]] = {
    "ML": ("HOME", "DRAW", "AWAY"),
    "AH": ("HOME", "AWAY"),
    "OU": ("OVER", "UNDER"),
    "BTTS": ("YES", "NO"),
}
OUTCOMES: Tuple[str, ...] = ("LOSS", "HALF_LOSS", "PUSH", "HALF_WIN", "WIN")


def status(home: int, away: int, market: str, line: Optional[float], side: str) -> str:
    """Exact 5-outcome settlement status for ML, BTTS, Asian Handicap, and Asian Totals."""
    if any(type(n) is not int or n < 0 for n in (home, away)) or side not in SIDES[market]:
        raise ValueError("Invalid score or selection")
    if market == "ML":
        return "WIN" if side == ("HOME" if home > away else "AWAY" if home < away else "DRAW") else "LOSS"
    if market == "BTTS":
        return "WIN" if (home > 0 and away > 0) == (side == "YES") else "LOSS"
    if line is None:
        raise ValueError("Asian market requires non-null line")
    q = line * 4
    if not isfinite(q) or abs(q - round(q)) > 1e-9 or (market == "OU" and not 2 <= round(q) <= 18):
        raise ValueError(f"Invalid Asian line: {line}")
    qi = int(round(q))
    if market == "OU":
        d = (4 * (home + away) - qi) * (1 if side == "OVER" else -1)
    else:
        d = 4 * (home - away) * (1 if side == "HOME" else -1) + qi
    offset = abs(qi) % 2
    sign = lambda x: int(x > 0) - int(x < 0)
    return OUTCOMES[2 + sign(d - offset) + sign(d + offset)]


def pnl(result: str, odds: float | str | Decimal) -> Decimal:
    """Exact 1-Unit net PnL: WIN +(o-1), HALF_WIN +(o-1)/2, PUSH/VOID 0, HALF_LOSS -0.5, LOSS -1."""
    o = Decimal(str(odds))
    if not o.is_finite() or o <= 1:
        raise ValueError(f"Invalid decimal odds: {odds}")
    return {
        "WIN": o - 1,
        "HALF_WIN": (o - 1) / 2,
        "PUSH": Decimal(0),
        "VOID": Decimal(0),
        "HALF_LOSS": Decimal("-0.5"),
        "LOSS": Decimal(-1),
    }[result]


def settle_asian_total(home: int, away: int, line: float, side: str, odds: float | str | Decimal) -> Tuple[str, Decimal]:
    s = status(home, away, "OU", line, side)
    return s, pnl(s, odds)


def settle_asian_handicap(home: int, away: int, line: float, side: str, odds: float | str | Decimal) -> Tuple[str, Decimal]:
    s = status(home, away, "AH", line, side)
    return s, pnl(s, odds)


def settle_moneyline(home: int, away: int, side: str, odds: float | str | Decimal) -> Tuple[str, Decimal]:
    s = status(home, away, "ML", None, side)
    return s, pnl(s, odds)


def settle_btts(home: int, away: int, side: str, odds: float | str | Decimal) -> Tuple[str, Decimal]:
    s = status(home, away, "BTTS", None, side)
    return s, pnl(s, odds)


def distribution(grid: np.ndarray, market: str, line: Optional[float], side: str) -> Dict[str, float]:
    """Compute exact 5-outcome probability mass from an 11x11 score matrix."""
    result = dict.fromkeys(OUTCOMES, 0.0)
    for h, row in enumerate(grid):
        for a, p in enumerate(row):
            result[status(h, a, market, line, side)] += float(p)
    return result


def exact_ev(dist: Dict[str, float], odds: float) -> float:
    """Exact split-line EV = P(W)*(o-1) + P(HW)*(o-1)/2 - 0.5*P(HL) - P(L)."""
    return sum(p * float(pnl(s, odds)) for s, p in dist.items())


def power(odds: Sequence[float]) -> List[float]:
    """Power-method de-vig (2-way or N-way): finds k > 0 such that sum(o_i^(-k)) = 1."""
    if len(odds) < 2 or any(not isfinite(o) or o <= 1.0 for o in odds):
        raise ValueError("Incomplete or invalid decimal odds")
    inv_sum = sum(1.0 / o for o in odds)
    if inv_sum <= 1.0 + 1e-12:
        raw = [1.0 / o for o in odds]
        tot = sum(raw)
        return [p / tot for p in raw]
    lo, hi = 0.0, 64.0
    for _ in range(65):
        x = (lo + hi) / 2.0
        if sum(o ** -x for o in odds) > 1.0:
            lo = x
        else:
            hi = x
    probs = [o ** -hi for o in odds]
    tot = sum(probs)
    return [p / tot for p in probs]


def shin_devig_3way(odds: Sequence[float]) -> List[float]:
    """3-way Shin (1993) de-vig correcting favorite-longshot bias for 1X2 Moneyline."""
    if len(odds) != 3 or any(not isfinite(o) or o <= 1.0 for o in odds):
        raise ValueError("3-way Shin de-vig requires exactly 3 valid decimal odds > 1.0")
    q = [1.0 / o for o in odds]
    s = sum(q)
    if s <= 1.0 + 1e-9:
        return [qi / s for qi in q]

    def shin_probs(z: float) -> List[float]:
        out = []
        for qi in q:
            disc = z * z + 4.0 * (1.0 - z) * (qi * qi) / s
            p = (math.sqrt(max(disc, 0.0)) - z) / (2.0 * (1.0 - z))
            out.append(p)
        return out

    lo, hi = 0.0, 0.50
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if sum(shin_probs(mid)) > 1.0:
            lo = mid
        else:
            hi = mid
    probs = shin_probs(0.5 * (lo + hi))
    tot = sum(probs)
    if tot <= 0.0 or any(p <= 0.0 for p in probs):
        return power(odds)
    return [p / tot for p in probs]


def devig_market(market: str, odds: Sequence[float]) -> List[float]:
    """Dispatch Shin de-vig for 3-way ML and Power de-vig for 2-way Asian / BTTS markets."""
    if market == "ML" and len(odds) == 3:
        return shin_devig_3way(odds)
    return power(odds)


def anchor(dist: Dict[str, float], fair: float) -> Dict[str, float]:
    """
    Preserve score-grid push/half-win/half-loss risk structure while anchoring effective
    fair cover probability = (P_W + 0.5*P_HW) / (1 - P_P - 0.5*(P_HW + P_HL)) == fair.
    Falls back smoothly to proportional scaling if extreme favorite pushes raw win/loss < 0.
    """
    p = dict(dist)
    risk = 1.0 - p["PUSH"] - 0.5 * (p["HALF_WIN"] + p["HALF_LOSS"])
    if risk <= 1e-9:
        raise ValueError("Degenerate zero-risk distribution")
    win = fair * risk - 0.5 * p["HALF_WIN"]
    loss = (1.0 - fair) * risk - 0.5 * p["HALF_LOSS"]
    if win >= -1e-12 and loss >= -1e-12:
        return {**p, "WIN": max(0.0, win), "LOSS": max(0.0, loss)}

    # Graceful fallback for extreme skewed lines: keep exact push mass, scale W/HW vs HL/L
    non_push = max(1e-6, 1.0 - p["PUSH"])
    old_w = p["WIN"] + p["HALF_WIN"]
    old_l = p["LOSS"] + p["HALF_LOSS"]
    hw_share = (p["HALF_WIN"] / old_w) if old_w > 1e-9 else 0.0
    hl_share = (p["HALF_LOSS"] / old_l) if old_l > 1e-9 else 0.0
    c_w = 1.0 - 0.5 * hw_share
    c_l = 1.0 - 0.5 * hl_share
    denom = fair * c_l + (1.0 - fair) * c_w
    w_new = (fair * c_l * non_push) / max(denom, 1e-9)
    l_new = max(0.0, non_push - w_new)
    return {
        "WIN": w_new * (1.0 - hw_share),
        "HALF_WIN": w_new * hw_share,
        "PUSH": p["PUSH"],
        "HALF_LOSS": l_new * hl_share,
        "LOSS": l_new * (1.0 - hl_share),
    }


def score_matrix_from_sharp_odds(
    ml_probs: Optional[Sequence[float]] = None,
    ou25_over_prob: Optional[float] = None,
    rho: float = -0.05,
    lam_3: float = 0.0,
    metadata: Optional[dict] = None,
) -> np.ndarray:
    """
    Zero-leakage analytical Dixon-Coles 11x11 score-matrix inversion from prematch sharp odds.
    Used when a club is newly promoted / absent from historical archive so Asian quarter/integer
    lines still receive accurate push/half-win risk structure.
    """
    if ou25_over_prob is not None and isfinite(ou25_over_prob) and 0.05 < ou25_over_prob < 0.95:
        def ou_err(mu: float) -> float:
            p_under = math.exp(-mu) * (1.0 + mu + 0.5 * mu * mu)
            return ((1.0 - p_under) - ou25_over_prob) ** 2

        mu = float(minimize_scalar(ou_err, bounds=(1.0, 5.5), method="bounded").x)
    elif ml_probs and len(ml_probs) == 3 and isfinite(ml_probs[1]):
        mu = max(1.6, min(3.8, 3.6 - 3.5 * max(0.10, min(0.42, ml_probs[1]))))
    else:
        mu = 2.65

    if ml_probs and len(ml_probs) == 3 and all(isfinite(x) for x in ml_probs):
        target_diff = float(ml_probs[0]) - float(ml_probs[2])

        def share_err(s: float) -> float:
            m = dixon_coles_matrix(mu * s, mu * (1.0 - s), rho=rho, lam_3=lam_3)
            return ((float(m[_HOME_WIN_MASK].sum()) - float(m[_AWAY_WIN_MASK].sum())) - target_diff) ** 2

        share = float(minimize_scalar(share_err, bounds=(0.15, 0.85), method="bounded").x)
    else:
        share = 0.54

    if metadata is not None:
        metadata.update(mu=mu, model_source="sharp_odds_fallback")
    return dixon_coles_matrix(mu * share, mu * (1.0 - share), rho=rho, lam_3=lam_3)
