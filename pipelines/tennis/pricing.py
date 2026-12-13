"""Two-way decimal odds; EV is a fractional return per unit, not percent points."""

from math import exp, expm1, isfinite, log


def _odds(o: float) -> float:
    if not isfinite(o) or o <= 1:
        raise ValueError("Decimal odds must be finite and greater than one")
    return o


def power_devig(odds_a: float, odds_b: float) -> tuple[float, float]:
    a, b = log(_odds(odds_a)), log(_odds(odds_b))
    # Use the smaller term on the left to avoid rounding 1 + epsilon to 1.
    a, b = max(a, b), min(a, b)
    lo, hi = 0.0, 1.0
    while exp(-hi * a) > -expm1(-hi * b):
        hi *= 2
    for _ in range(128):
        k = (lo + hi) / 2
        if k in (lo, hi):
            break
        if exp(-k * a) > -expm1(-k * b):
            lo = k
        else:
            hi = k
    longshot = exp(-((lo + hi) / 2) * a)
    pair = (longshot, 1 - longshot)
    return pair if odds_a >= odds_b else pair[::-1]


def multiplicative_devig(odds_a: float, odds_b: float) -> tuple[float, float]:
    a, b = 1 / _odds(odds_a), 1 / _odds(odds_b)
    return a / (a + b), b / (a + b)


def shin_devig(odds_a: float, odds_b: float) -> tuple[float, float]:
    """Two-way Shin equals additive de-vig; negative insider mass is unsupported."""
    a, b = 1 / _odds(odds_a), 1 / _odds(odds_b)
    margin = a + b - 1
    if margin < -1e-15:
        raise ValueError("Shin requires a nonnegative overround")
    return a - margin / 2, b - margin / 2


def sharp_fair_odds(p_sharp: float) -> float:
    if not 0 < p_sharp <= 1:
        raise ValueError("Probability must be positive and at most one")
    return 1 / p_sharp


def expected_value(p_sharp: float, soft_odds: float) -> float:
    if not 0 <= p_sharp <= 1:
        raise ValueError("Invalid probability")
    return p_sharp * _odds(soft_odds) - 1