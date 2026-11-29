"""
SALMO.DEV — EPIC 81: Deterministic QA Test Suite for Unified Dixon-Coles Engine & Paper-Trading Pipeline
Covers:
1. Shin 3-way & proportional 2-way de-vigging
2. Dixon-Coles tau(h,a) matrix normalization and tail mass (< 10^-4)
3. Quarter-line AH/OU exact 50/50 split and DNB=0.0 equivalence
4. BTTS exact derivation from joint score matrix M_{h,a} (RESEARCH_ONLY)
5. FeedOutlierSanityGuard rejection rules (|ln| > 0.35, |diff| > 0.25)
6. QuotaCircuitBreaker hard stop at 90% and PROVIDER_QUOTA_EXHAUSTED behavior
7. Immutable ledger deduplication and view separation (/picks vs /research)
"""

import unittest
import math
import json
import tempfile
from pathlib import Path
import numpy as np

from scripts.research.epic81.unified_pricing_kernel import (
    DeVIgEngine,
    ScoreDistributionEngine,
    Unified4MarketTranslator
)
from scripts.research.epic81.paper_trading_pipeline import (
    FeedOutlierSanityGuard,
    QuotaCircuitBreaker,
    PaperTradingPipelineOrchestrator
)


class TestDeVIgEngine(unittest.TestCase):
    def test_proportional_2way(self):
        o1, o2 = 1.95, 1.95  # Standard balanced market
        p1, p2, overround = DeVIgEngine.devig_proportional_2way(o1, o2)
        self.assertAlmostEqual(p1 + p2, 1.0, places=7)
        self.assertAlmostEqual(p1, 0.5, places=5)
        self.assertAlmostEqual(p2, 0.5, places=5)
        self.assertGreater(overround, 1.0)

        # Unbalanced market
        o1, o2 = 1.50, 2.70
        p1, p2, _ = DeVIgEngine.devig_proportional_2way(o1, o2)
        self.assertAlmostEqual(p1 + p2, 1.0, places=7)
        self.assertGreater(p1, p2)

    def test_shin_3way(self):
        # Balanced 1X2 market
        o_h, o_d, o_a = 2.80, 3.20, 2.80
        p_h, p_d, p_a, z = DeVIgEngine.devig_shin_3way(o_h, o_d, o_a)
        self.assertAlmostEqual(p_h + p_d + p_a, 1.0, places=5)
        self.assertGreaterEqual(z, 0.0)
        self.assertAlmostEqual(p_h, p_a, places=3)

        # Favorite vs Underdog
        o_h, o_d, o_a = 1.40, 4.80, 8.50
        p_h, p_d, p_a, z = DeVIgEngine.devig_shin_3way(o_h, o_d, o_a)
        self.assertAlmostEqual(p_h + p_d + p_a, 1.0, places=5)
        self.assertGreater(p_h, 0.65)
        self.assertGreater(p_d, p_a)


class TestScoreDistributionEngine(unittest.TestCase):
    def setUp(self):
        self.engine = ScoreDistributionEngine()

    def test_dixon_coles_tau_and_normalization(self):
        mu_h = 1.65
        mu_a = 1.15
        rho = -0.11

        matrix, tail_mass = self.engine.dixon_coles(mu_h, mu_a, rho)
        
        # Grid dimension 11x11 (0..10)
        self.assertEqual(matrix.shape, (11, 11))
        
        # All non-negative
        self.assertTrue(np.all(matrix >= 0.0))
        
        # Tail mass strictly bounded < 1e-4
        self.assertLess(tail_mass, 1e-4)
        
        # Matrix sum normalized to 1.0
        self.assertAlmostEqual(float(matrix.sum()), 1.0, places=5)

    def test_tau_low_score_adjustment_values(self):
        # In Dixon-Coles:
        # tau(0,0) = 1 - mu_h*mu_a*rho
        # tau(1,0) = 1 + mu_a*rho
        # tau(0,1) = 1 + mu_h*rho
        # tau(1,1) = 1 - rho
        mu_h = 1.5
        mu_a = 1.2
        rho = -0.10

        mat_dc, _ = self.engine.dixon_coles(mu_h, mu_a, rho)
        mat_ind, _ = self.engine.independent_poisson(mu_h, mu_a)

        # Unnormalized ratio for (0,0) must equal 1 - mu_h*mu_a*rho
        expected_tau_00 = 1.0 - mu_h * mu_a * rho
        # (accounting for grid normalization scaling)
        tau_00_obs = (mat_dc[0, 0] / mat_ind[0, 0])
        self.assertAlmostEqual(tau_00_obs / (mat_dc[2, 2] / mat_ind[2, 2]), expected_tau_00, delta=0.01)

    def test_fast_invert_market_prior(self):
        target_h, target_d, target_a = 0.45, 0.28, 0.27
        res = self.engine.fast_invert_market_prior(target_h, target_d, target_a, model_type="dixon_coles")
        self.assertTrue(res["success"])
        self.assertIn("lam_h", res)
        self.assertIn("lam_a", res)
        self.assertIn("rho", res)
        
        matrix = res["score_matrix"]
        p_h = float(np.sum(np.tril(matrix, -1)))
        p_d = float(np.sum(np.diag(matrix)))
        p_a = float(np.sum(np.triu(matrix, 1)))

        self.assertAlmostEqual(p_h, target_h, delta=0.04)
        self.assertAlmostEqual(p_d, target_d, delta=0.04)
        self.assertAlmostEqual(p_a, target_a, delta=0.04)

    def test_bivariate_poisson(self):
        mat_bp, tail = self.engine.bivariate_poisson(1.2, 0.9, 0.2)
        self.assertEqual(mat_bp.shape, (11, 11))
        self.assertTrue(np.all(mat_bp >= 0.0))
        self.assertLess(tail, 1e-4)
        self.assertAlmostEqual(float(mat_bp.sum()), 1.0, places=5)


class TestUnified4MarketTranslator(unittest.TestCase):
    def setUp(self):
        engine = ScoreDistributionEngine()
        self.matrix, _ = engine.dixon_coles(1.6, 1.2, -0.08)
        self.translator = Unified4MarketTranslator(self.matrix)

    def test_moneyline_1x2_derivation(self):
        ml = self.translator.translate_moneyline()
        p_h, p_d, p_a = ml["p_home"], ml["p_draw"], ml["p_away"]
        self.assertAlmostEqual(p_h + p_d + p_a, 1.0, places=5)
        self.assertGreater(p_h, 0.0)
        self.assertGreater(p_d, 0.0)
        self.assertGreater(p_a, 0.0)

    def test_asian_handicap_dnb_and_quarter_lines(self):
        # DNB = AH 0.0
        ah_0 = self.translator.translate_asian_handicap(0.0)
        self.assertFalse(ah_0["is_quarter_line"])
        # In DNB, p_cover_home = p_win_h / (1 - p_push_h)
        expected_dnb = ah_0["p_win_home"] / (1.0 - ah_0["p_push_home"])
        self.assertAlmostEqual(ah_0["p_cover_home"], expected_dnb, places=5)

        # Quarter line -0.75: exact 50/50 blend of -0.5 and -1.0
        ah_quarter = self.translator.translate_asian_handicap(-0.75)
        self.assertTrue(ah_quarter["is_quarter_line"])
        ah_lower = self.translator.translate_asian_handicap(-1.0)
        ah_upper = self.translator.translate_asian_handicap(-0.5)

        expected_cov = 0.5 * (ah_lower["p_cover_home"] + ah_upper["p_cover_home"])
        self.assertAlmostEqual(ah_quarter["p_cover_home"], expected_cov, places=5)

    def test_over_under_lines(self):
        # Line 2.5 (half-line)
        ou_25 = self.translator.translate_over_under(2.5)
        self.assertFalse(ou_25["is_quarter_line"])
        self.assertAlmostEqual(ou_25["p_push"], 0.0, places=5)

        # Line 3.0 (whole-line)
        ou_30 = self.translator.translate_over_under(3.0)
        self.assertGreater(ou_30["p_push"], 0.0)

        # Line 2.75 (quarter-line): blend of 2.5 and 3.0
        ou_275 = self.translator.translate_over_under(2.75)
        self.assertTrue(ou_275["is_quarter_line"])
        expected_cov_over = 0.5 * (ou_25["p_cover_over"] + ou_30["p_cover_over"])
        self.assertAlmostEqual(ou_275["p_cover_over"], expected_cov_over, places=5)

    def test_btts_research_only(self):
        btts = self.translator.translate_btts()
        self.assertEqual(btts["status"], "RESEARCH_ONLY")
        p_btts_yes = btts["p_btts_yes"]
        # BTTS Yes must equal sum of matrix cells where h >= 1 and a >= 1
        expected_btts = float(np.sum(self.matrix[1:, 1:]))
        self.assertAlmostEqual(p_btts_yes, expected_btts, places=5)
        self.assertAlmostEqual(btts["p_btts_yes"] + btts["p_btts_no"], 1.0, places=5)


class TestFeedOutlierSanityGuard(unittest.TestCase):
    def test_valid_quotes_pass(self):
        valid, err = FeedOutlierSanityGuard.validate(1.95, 1.90)
        self.assertTrue(valid)
        self.assertIsNone(err)

        valid, err = FeedOutlierSanityGuard.validate(2.50, 2.30)
        self.assertTrue(valid)
        self.assertIsNone(err)

    def test_log_ratio_exceeded_rejects(self):
        # soft=1.80, sharp=3.00 -> |ln(1.80/3.00)| = 0.5108 > 0.35
        valid, err = FeedOutlierSanityGuard.validate(1.80, 3.00)
        self.assertFalse(valid)
        self.assertIn("OUTLIER_QUOTE_REJECTED", err)

    def test_prob_diff_exceeded_rejects(self):
        # soft=1.20, sharp=2.00 -> |1/1.2 - 1/2| = 0.3333 > 0.25
        valid, err = FeedOutlierSanityGuard.validate(1.20, 2.00)
        self.assertFalse(valid)
        self.assertIn("OUTLIER_QUOTE_REJECTED", err)

    def test_invalid_odds_rejects(self):
        valid, err = FeedOutlierSanityGuard.validate(0.95, 1.95)
        self.assertFalse(valid)
        self.assertIn("Invalid decimal odds", err)


class TestQuotaCircuitBreaker(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.state_file = Path(self.temp_dir.name) / "quota_test.json"
        self.breaker = QuotaCircuitBreaker(self.state_file)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_quota_tracking_and_allowance(self):
        can_req, reason = self.breaker.can_request(10)
        self.assertTrue(can_req)
        self.assertEqual(reason, "ALLOWED")

        self.breaker.record_usage(10)
        self.assertEqual(self.breaker.state["monthly_calls_used"], 10)
        self.assertEqual(self.breaker.state["daily_calls_used"], 10)

    def test_circuit_breaker_tripping_at_90_percent(self):
        # Monthly limit = 250, 90% ceiling = 225
        self.breaker.record_usage(224)
        # Next 2 calls will hit 226 > 225
        can_req, reason = self.breaker.can_request(2)
        self.assertFalse(can_req)
        self.assertEqual(reason, "PROVIDER_QUOTA_EXHAUSTED")
        self.assertTrue(self.breaker.state["circuit_breaker_tripped"])
        self.assertIn("Monthly quota exceeded 90% ceiling", self.breaker.state["tripped_reason"])

    def test_daily_ceiling_tripping(self):
        # Daily limit = 50, 90% ceiling = 45
        self.breaker.record_usage(44)
        # Next 2 calls will hit 46 > 45
        can_req, reason = self.breaker.can_request(2)
        self.assertFalse(can_req)
        self.assertEqual(reason, "PROVIDER_QUOTA_EXHAUSTED")
        self.assertTrue(self.breaker.state["circuit_breaker_tripped"])


class TestDeduplicationAndLedgerIntegrity(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.orch = PaperTradingPipelineOrchestrator(
            mode="RESEARCH",
            output_dir=Path(self.temp_dir.name)
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_duplicate_prevention(self):
        fixtures = [
            {
                "id": "fix_1",
                "league": "Premier League",
                "home_team": "Arsenal",
                "away_team": "Chelsea",
                "kickoff_utc": "2026-11-28T15:00:00Z",
                "pin_odds_home": 1.95,
                "pin_odds_draw": 3.60,
                "pin_odds_away": 4.10,
                "ah_line": -0.5,
                "soft_odds_ah_home": 1.95,
                "ou_line": 2.5,
                "soft_odds_ou_over": 1.90,
                "soft_odds_btts_yes": 1.85,
                "soft_odds_btts_no": 1.95,
            },
            # Exact duplicate fixture
            {
                "id": "fix_1_duplicate",
                "league": "Premier League",
                "home_team": "Arsenal",
                "away_team": "Chelsea",
                "kickoff_utc": "2026-11-28T15:00:00Z",
                "pin_odds_home": 1.95,
                "pin_odds_draw": 3.60,
                "pin_odds_away": 4.10,
                "ah_line": -0.5,
                "soft_odds_ah_home": 1.95,
                "ou_line": 2.5,
                "soft_odds_ou_over": 1.90,
                "soft_odds_btts_yes": 1.85,
                "soft_odds_btts_no": 1.95,
            }
        ]

        result = self.orch.run_cycle(fixtures, now_utc="2026-11-28T13:00:00+00:00")
        report = result["report"]
        self.assertEqual(report["fixtures_discovered"], 2)
        self.assertEqual(report["duplicates_prevented"], 1)
        self.assertEqual(report["fixtures_normalized"], 1)


if __name__ == '__main__':
    unittest.main()
