"""
Unit Tests for Market Probability Engine (Shin vs Power De-vigging)
Branch: epic67b/market-anchored-model
"""

import math
import unittest
from scripts.research.market_probability_engine import MarketProbabilityEngine

class TestMarketProbabilityEngine(unittest.TestCase):
    def test_01_symmetric_odds(self):
        """Symmetric odds must produce exactly 0.50 probability on both sides."""
        res = MarketProbabilityEngine.compute_market_probabilities(1.95, 1.95)
        self.assertAlmostEqual(res['p_shin_a'], 0.5, places=6)
        self.assertAlmostEqual(res['p_shin_b'], 0.5, places=6)
        self.assertAlmostEqual(res['p_power_a'], 0.5, places=6)
        self.assertAlmostEqual(res['p_power_b'], 0.5, places=6)
        self.assertAlmostEqual(res['shin_power_diff'], 0.0, places=6)

    def test_02_zero_vig_fair_odds(self):
        """Odds of 2.00 vs 2.00 have zero overround and produce exact 0.50."""
        res = MarketProbabilityEngine.compute_market_probabilities(2.00, 2.00)
        self.assertAlmostEqual(res['margin_pct'], 0.0, places=6)
        self.assertAlmostEqual(res['p_shin_a'], 0.5, places=6)
        self.assertAlmostEqual(res['p_shin_b'], 0.5, places=6)

    def test_03_favorite_longshot_bias_shin(self):
        """
        Shin method accounts for favorite-longshot bias:
        For asymmetric odds with vig (e.g. 1.20 vs 5.00), proportional de-vigging over-estimates
        the longshot probability; Shin assigns lower probability to the longshot and higher to favorite.
        """
        res = MarketProbabilityEngine.compute_market_probabilities(1.20, 5.00)
        p_shin_fav = res['p_shin_a']
        p_prop_fav = res['p_proportional_a']
        p_shin_dog = res['p_shin_b']
        p_prop_dog = res['p_proportional_b']

        self.assertGreater(p_shin_fav, p_prop_fav, "Shin should award higher probability to favorite than proportional")
        self.assertLess(p_shin_dog, p_prop_dog, "Shin should award lower probability to longshot than proportional")
        self.assertAlmostEqual(p_shin_fav + p_shin_dog, 1.0, places=7)

    def test_04_shin_vs_power_sensitivity(self):
        """Shin and Power methods should be mutually consistent within tight tolerance (< 0.01)."""
        test_pairs = [
            (1.90, 1.90),
            (1.80, 2.05),
            (1.50, 2.70),
            (1.35, 3.40),
            (1.22, 4.50),
            (1.15, 6.50)
        ]
        for o_a, o_b in test_pairs:
            res = MarketProbabilityEngine.compute_market_probabilities(o_a, o_b)
            diff = res['shin_power_diff']
            self.assertLess(diff, 0.01, f"Shin vs Power discrepancy too large for {o_a} vs {o_b}: {diff}")
            self.assertAlmostEqual(res['p_shin_a'] + res['p_shin_b'], 1.0, places=7)
            self.assertAlmostEqual(res['p_power_a'] + res['p_power_b'], 1.0, places=7)

    def test_05_invalid_odds_rejection(self):
        """Odds <= 1.0 must be rejected with ValueError."""
        with self.assertRaises(ValueError):
            MarketProbabilityEngine.compute_market_probabilities(0.95, 2.00)
        with self.assertRaises(ValueError):
            MarketProbabilityEngine.compute_market_probabilities(1.95, 1.00)

if __name__ == '__main__':
    unittest.main()
