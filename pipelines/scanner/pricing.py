"""5-Outcome Asian Totals & Asian Handicap Settlement, De-Vigging, and Split-Line EV Engine."""
from __future__ import annotations

from decimal import Decimal
import math
from math import isfinite
from typing import Dict, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import minimize_scalar

from pipelines.quant.score_matrix import dixon_coles_matrix, _HOME_WIN_MASK, _AWAY_WIN_MASK

SIDES = {
    "ML": ("HOME", "DRAW", "AWAY"),
    "AH": ("HOME", "AWAY"),
    "OU": ("OVER", "UNDER"),
    "BTTS": ("YES", "NO"),
}
OUTCOMES = ("LOSS", "HALF_LOSS", "PUSH", "HALF_WIN", "WIN")


def status(home: int, away: int, market: str, line: Optional[float], side: str) -> str:
    """Exact settlement outcome across ML, BTTS, Asian Handicap, and Asian Totals (0.5..4.5)."""
    if any(type(n) is not int or n < 0 for n in (home, away)) or side not in SIDES[market]:
        raise ValueError("Invalid score or selection")
    if market == "ML":
        return "WIN" if side == ("HOME" if home > away else "AWAY" if home < away else "DRAW") else "LOSS"
    if market == "BTTS":
        return "WIN" if (home > 0 and away > 0) == (side == "YES") else "LOSS"
    if line is None:
        raise ValueError("Asian market requires a line")
    q = float(line) * 4.0
    if not isfinite(q) or abs(q - round(q)) > 1e-9:
        raise ValueError("Invalid Asian line")
    qi = int(round(q))
    if market == "OU" and not (2 <= qi <= 18):
        raise ValueError("Invalid Asian Total line (must be 0.5..4.5 in 0.25 steps)")
    d = (
        (4 * (home + away) - qi) * (1 if side == "OVER" else -1)
        if market == "OU"
        else 4 * (home - away) * (1 if side == "HOME" else -1) + qi
    )
    offset = abs(qi) % 2
    sgn = lambda x: int(x > 0) - int(x < 0)
    return OUTCOMES[2 + sgn(d - offset) + sgn(d + offset)]


def pnl(result: str, odds) -> Decimal:
    """Exact 1.00-Unit flat-stake PnL."""
    o = Decimal(str(odds))
    if not o.is_finite() or o <= 1:
        raise ValueError("Invalid decimal odds")
    return {
        "WIN": o - 1,
        "HALF_WIN": (o - 1) / 2,
        "PUSH": Decimal(0),
        "VOID": Decimal(0),
        "HALF_LOSS": Decimal("-0.5"),
        "LOSS": Decimal(-1),
    }[result]


def settle_asian_total(home: int, away: int, line: float, side: str, odds) -> Tuple[str, Decimal]:
    s = status(home, away, "OU", line, side)
    return s, pnl(s, odds)


def settle_asian_handicap(home: int, away: int, line: float, side: str, odds) -> Tuple[str, Decimal]:
    s = status(home, away, "AH", line, side)
    return s, pnl(s, odds)


def settle_moneyline(home: int, away: int, side: str, odds) -> Tuple[str, Decimal]:
    s = status(home, away, "ML", None, side)
    return s, pnl(s, odds)


def settle_btts(home: int, away: int, side: str, odds) -> Tuple[str, Decimal]:
    s = status(home, away, "BTTS", None, side)
    return s, pnl(s, odds)


def distribution(grid: np.ndarray, market: str, line: Optional[float], side: str) -> Dict[str, float]:
    """Compute exact 5-outcome probability mass from an 11x11 joint score matrix."""
    result = dict.fromkeys(OUTCOMES, 0.0)
    for h, row in enumerate(grid):
        for a, p in enumerate(row):
            result[status(h, a, market, line, side)] += float(p)
    return result


def exact_ev(dist: Dict[str, float], odds: float) -> float:
    """
    Exact 5-outcome split EV per 1-unit stake:
      EV = P_win*(o-1) + P_half_win*(o-1)/2 + P_push*0 - 0.5*P_half_loss - P_loss
    """
    return sum(p * float(pnl(s, odds)) for s, p in dist.items())


def power(odds: Sequence[float]) -> list[float]:
    """Power de-vigging for 2-way (and general N-way) decimal odds."""
    if len(odds) < 2 or any(not isfinite(o) or o <= 1.0 for o in odds):
        raise ValueError("Incomplete market")
    lo, hi = 0.0, 64.0
    for _ in range(65):
        x = (lo + hi) / 2.0
        if sum(o ** -x for o in odds) > 1.0:
            lo = x
        else:
            hi = x
    probs = [o ** -hi for o in odds]
    s = sum(probs)
    return [p / s for p in probs]


def shin_devig_3way(odds: Sequence[float]) -> list[float]:
    """Exact 3-way Shin de-vigging for 1X2 Moneyline (corrects favorite-longshot bias)."""
    if len(odds) != 3 or any(not isfinite(o) or o <= 1.0 for o in odds):
        raise ValueError("3-way Shin de-vig requires 3 valid odds > 1.0")
    inv = [1.0 / float(o) for o in odds]
    overround = sum(inv)
    if overround <= 1.0 + 1e-12:
        return [q / overround for q in inv]

    def shin_probs(z: float) -> list[float]:
        out = []
        for q in inv:
            disc = max(0.0, z * z + 4.0 * (1.0 - z) * (q * q) / overround)
            out.append((math.sqrt(disc) - z) / max(2.0 * (1.0 - z), 1e-12))
        return out

    lo, hi = 0.0, 0.5
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if sum(shin_probs(mid)) > 1.0:
            lo = mid
        else:
            hi = mid
    probs = shin_probs(0.5 * (lo + hi))
    total = sum(probs)
    return [p / total for p in probs]


def devig_market(market: str, odds: Sequence[float]) -> list[float]:
    """Use Shin for 3-way Moneyline and Power for 2-way AH, Asian Totals, and BTTS."""
    if market == "ML" and len(odds) == 3:
        return shin_devig_3way(odds)
    return power(odds)


def anchor(dist: Dict[str, float], fair: float) -> Dict[str, float]:
    """
    Anchor a 5-outcome split distribution to a sharp fair cover probability `fair`,
    preserving push / half-win / half-loss risk mass when feasible (falling back to
    proportional scaling if a extreme line makes exact preservation infeasible).
    """
    p = dict(dist)
    risk = 1.0 - p["PUSH"] - 0.5 * (p["HALF_WIN"] + p["HALF_LOSS"])
    win = fair * risk - 0.5 * p["HALF_WIN"]
    loss = (1.0 - fair) * risk - 0.5 * p["HALF_LOSS"]
    if min(win, loss) >= -1e-9:
        return {**p, "WIN": max(0.0, win), "LOSS": max(0.0, loss)}
    # Smooth proportional rescaling preserving push mass while matching exact fair_cover_prob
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
) -> Optional[np.ndarray]:
    """
    Prematch-only Dixon-Coles 11x11 score matrix inverted from sharp 1X2 + optional O/U 2.5 fair probabilities.
    Used cleanly as a zero-leakage risk-mass fallback when a newly promoted team has no archive history.
    """
    if ml_probs is None or len(ml_probs) != 3:
        return None
    p_h, p_d, p_a = float(ml_probs[0]), float(ml_probs[1]), float(ml_probs[2])
    if not (isfinite(p_h) and isfinite(p_d) and isfinite(p_a)):
        return None

    if ou25_over_prob is not None and isfinite(ou25_over_prob) and 0.05 < ou25_over_prob < 0.95:
        def ou_err(mu: float) -> float:
            p_under = math.exp(-mu) * (1.0 + mu + 0.5 * mu * mu)
            return ((1.0 - p_under) - ou25_over_prob) ** 2

        mu = float(minimize_scalar(ou_err, bounds=(1.0, 5.5), method="bounded").x)
    else:
        mu = max(1.7, min(3.7, 3.55 - 3.4 * max(0.10, min(0.42, p_d))))

    target_diff = max(-0.92, min(0.92, p_h - p_a))

    def share_err(s: float) -> float:
        m = dixon_coles_matrix(mu * s, mu * (1.0 - s), rho=rho)
        return ((float(m[_HOME_WIN_MASK].sum()) - float(m[_AWAY_WIN_MASK].sum())) - target_diff) ** 2

    share = float(minimize_scalar(share_err, bounds=(0.15, 0.85), method="bounded").x)
    return dixon_coles_matrix(mu * share, mu * (1.0 - share), rho=rho)
