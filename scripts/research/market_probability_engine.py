"""
SALMO.DEV — EPIC 67B: Market-Implied Probability Engine
Implements rigorous no-vig probability calculation using:
1. Shin Method (Primary)
2. Power Method (Sensitivity check)

References:
- Shin, H. S. (1992). 'Prices of state-contingent claims with informed traders, and the favourite-longshot bias'. The Economic Journal.
- Štrumbelj, E. (2014). 'On determining probability forecasts from betting odds'. International Journal of Forecasting.
- Clarke, S. R. (2011). 'Adjusting bookmaker odds to true probabilities'.
"""

import math
import numpy as np
from scipy import optimize

class MarketProbabilityEngine:
    """
    Computes de-vigged market probabilities from bookmaker decimal odds.
    """

    @staticmethod
    def devig_shin_2way(odds_a: float, odds_b: float) -> tuple[float, float, float]:
        """
        Computes no-vig probabilities for a 2-way market using Shin's method.
        Returns: (p_a, p_b, z) where z is the estimated insider trading parameter.
        """
        if odds_a <= 1.0 or odds_b <= 1.0:
            raise ValueError(f"Invalid decimal odds: {odds_a}, {odds_b}. Must be > 1.0.")

        pi_a = 1.0 / odds_a
        pi_b = 1.0 / odds_b
        overround = pi_a + pi_b

        if abs(overround - 1.0) < 1e-7:
            # Zero-vig market
            return pi_a, pi_b, 0.0

        if overround < 1.0:
            # Negative vig (arbitrage/erroneous line)
            p_a = pi_a / overround
            p_b = pi_b / overround
            return p_a, p_b, 0.0

        # Shin's formula for 2-way market:
        # Solve for z in [0, 0.5] such that sum(p_i(z)) = 1
        def shin_objective(z):
            if abs(z) < 1e-9:
                return overround - 1.0
            if abs(z - 1.0) < 1e-9:
                return -1.0
            # p_i(z) = (sqrt(z^2 + 4*(1-z)*pi_i^2 / overround) - z) / (2*(1-z))
            p_a_cand = (math.sqrt(z**2 + 4.0 * (1.0 - z) * (pi_a**2) / overround) - z) / (2.0 * (1.0 - z))
            p_b_cand = (math.sqrt(z**2 + 4.0 * (1.0 - z) * (pi_b**2) / overround) - z) / (2.0 * (1.0 - z))
            return (p_a_cand + p_b_cand) - 1.0

        try:
            # Bracket root between 0 and 0.49
            sol = optimize.brentq(shin_objective, 1e-8, 0.49, xtol=1e-8)
            z_star = sol
        except Exception:
            # Fallback if overround is unusually large or small
            z_star = max(0.0, (overround - 1.0) / overround)

        denom = 2.0 * (1.0 - z_star)
        if denom < 1e-8:
            p_a = pi_a / overround
            p_b = pi_b / overround
        else:
            p_a = (math.sqrt(z_star**2 + 4.0 * (1.0 - z_star) * (pi_a**2) / overround) - z_star) / denom
            p_b = (math.sqrt(z_star**2 + 4.0 * (1.0 - z_star) * (pi_b**2) / overround) - z_star) / denom

        # Normalize to exactly 1.0
        tot = p_a + p_b
        p_a /= tot
        p_b /= tot

        return p_a, p_b, z_star

    @staticmethod
    def devig_power_2way(odds_a: float, odds_b: float) -> tuple[float, float, float]:
        """
        Computes no-vig probabilities for a 2-way market using the Power method (Smith 2006).
        Returns: (p_a, p_b, k) where k is the fitted exponent.
        """
        if odds_a <= 1.0 or odds_b <= 1.0:
            raise ValueError(f"Invalid decimal odds: {odds_a}, {odds_b}. Must be > 1.0.")

        pi_a = 1.0 / odds_a
        pi_b = 1.0 / odds_b
        overround = pi_a + pi_b

        if abs(overround - 1.0) < 1e-7:
            return pi_a, pi_b, 1.0

        # Solve for k in [1.0, 5.0] such that pi_a^k + pi_b^k = 1
        def power_objective(k):
            return (pi_a**k + pi_b**k) - 1.0

        try:
            sol = optimize.brentq(power_objective, 1.0, 5.0, xtol=1e-8)
            k_star = sol
        except Exception:
            k_star = 1.0

        p_a = pi_a**k_star
        p_b = pi_b**k_star
        tot = p_a + p_b
        p_a /= tot
        p_b /= tot

        return p_a, p_b, k_star

    @classmethod
    def compute_market_probabilities(cls, odds_a: float, odds_b: float) -> dict:
        """
        Calculates both Shin and Power de-vigged probabilities, returning audit metadata.
        """
        p_shin_a, p_shin_b, z = cls.devig_shin_2way(odds_a, odds_b)
        p_pow_a, p_pow_b, k = cls.devig_power_2way(odds_a, odds_b)

        # Proportional for comparison only (not primary)
        pi_a = 1.0 / odds_a
        pi_b = 1.0 / odds_b
        overround = pi_a + pi_b
        p_prop_a = pi_a / overround
        p_prop_b = pi_b / overround

        return {
            'p_shin_a': p_shin_a,
            'p_shin_b': p_shin_b,
            'shin_z': z,
            'p_power_a': p_pow_a,
            'p_power_b': p_pow_b,
            'power_k': k,
            'p_proportional_a': p_prop_a,
            'p_proportional_b': p_prop_b,
            'overround': overround,
            'margin_pct': (overround - 1.0) * 100.0,
            'shin_power_diff': abs(p_shin_a - p_pow_a)
        }
