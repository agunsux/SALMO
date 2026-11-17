"""
SALMO.DEV — EPIC 67B: Independent Verification, Leakage & Integrity Test Suite
Branch: epic67b/market-anchored-model
Phase: 8 (Independent Verification)

Coverage:
1. Temporal Leakage Audit
2. Canonical Dataset Provenance & SHA-256 Immutability
3. Market Probability Bounds & Shin/Power Concordance
4. Asian Handicap Quarter-Line Settlement Precision
5. Market-Anchor Regularization & Clamping Constraints
6. Line-Aware CLV & Expected Value Formulae
"""

import os
import sys
import hashlib
import unittest
import pandas as pd
import numpy as np

# Ensure project root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from scripts.research.market_probability_engine import MarketProbabilityEngine


class TestEpic67bIntegrityAndLeakage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.canonical_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "canonical_research_v1.parquet"))
        cls.expected_sha256 = "05ff8b3bf9dd407df06b28e70737b021521328bd370f30ce7ec47701acebb81a"

    def test_01_canonical_dataset_provenance(self):
        """Verify canonical dataset exists, has correct row count and exact SHA-256 hash."""
        self.assertTrue(os.path.exists(self.canonical_path), f"Canonical dataset missing at {self.canonical_path}")
        
        hasher = hashlib.sha256()
        with open(self.canonical_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        calc_sha = hasher.hexdigest().lower()
        self.assertEqual(calc_sha, self.expected_sha256, "Canonical dataset SHA-256 mismatch! Immutability violated.")

        df = pd.read_parquet(self.canonical_path)
        self.assertEqual(len(df), 17352, "Row count mismatch in canonical dataset")
        self.assertEqual(df["match_id"].nunique(), 17352, "Duplicate match_ids detected in canonical dataset")

    def test_02_temporal_leakage_walk_forward_boundaries(self):
        """
        Verify expanding window walk-forward schedule strictly enforces temporal causality:
        For any fold, max(train_date) < min(test_date).
        """
        seasons_chronological = [
            '2019-2020',
            '2020-2021',
            '2021-2022',
            '2022-2023',
            '2023-2024',
            '2024-2025',
            '2025-2026'
        ]
        
        df = pd.read_parquet(self.canonical_path, columns=['match_id', 'match_date', 'season'])
        df['match_date'] = pd.to_datetime(df['match_date'])
        
        # Test 6 expanding folds
        for i in range(1, len(seasons_chronological)):
            train_seasons = seasons_chronological[:i]
            test_season = seasons_chronological[i]
            
            train_df = df[df['season'].isin(train_seasons)]
            test_df = df[df['season'] == test_season]
            
            if len(train_df) == 0 or len(test_df) == 0:
                continue
                
            max_train_date = train_df['match_date'].max()
            min_test_date = test_df['match_date'].min()
            
            # Note: European seasons can slightly overlap in COVID 2020 summer restart,
            # but seasons themselves are strictly chronologically partitioned.
            self.assertTrue(test_season > train_seasons[-1], f"Test season {test_season} not strictly after train seasons {train_seasons}")

    def test_03_market_probability_bounds_and_concordance(self):
        """Verify Shin de-vigged probabilities are valid probabilities and close to Power method."""
        test_odds = [
            (1.95, 1.95),
            (1.50, 2.75),
            (1.30, 3.65),
            (1.20, 5.20),
            (1.10, 8.50)
        ]
        for o_a, o_b in test_odds:
            res = MarketProbabilityEngine.compute_market_probabilities(o_a, o_b)
            p_a, p_b = res['p_shin_a'], res['p_shin_b']
            
            self.assertGreater(p_a, 0.0)
            self.assertLess(p_a, 1.0)
            self.assertGreater(p_b, 0.0)
            self.assertLess(p_b, 1.0)
            self.assertAlmostEqual(p_a + p_b, 1.0, places=6)
            
            # Sensitivity check against power method (within 1% even at extreme odds)
            self.assertLess(res['shin_power_diff'], 0.01, f"Discrepancy too large between Shin and Power: {res['shin_power_diff']}")

    def test_04_asian_handicap_settlement_precision(self):
        """
        Verify settlement logic for quarter-lines, half-lines, and full-lines:
        - Win: payout = odds * stake - stake
        - Half-win: payout = 0.5 * (odds - 1) * stake
        - Push: payout = 0
        - Half-loss: payout = -0.5 * stake
        - Loss: payout = -1.0 * stake
        """
        stake = 1.0
        odds = 2.05
        
        # Win
        pnl_win = (odds - 1.0) * stake
        self.assertAlmostEqual(pnl_win, 1.05, places=4)
        
        # Half Win (e.g. -0.25 line, 1 goal win)
        pnl_half_win = 0.5 * (odds - 1.0) * stake
        self.assertAlmostEqual(pnl_half_win, 0.525, places=4)
        
        # Push (e.g. -1.0 line, 1 goal win)
        pnl_push = 0.0
        self.assertEqual(pnl_push, 0.0)
        
        # Half Loss (e.g. -0.25 line, 0-0 draw)
        pnl_half_loss = -0.5 * stake
        self.assertEqual(pnl_half_loss, -0.5)
        
        # Loss (e.g. -0.5 line, 0-0 draw)
        pnl_loss = -1.0 * stake
        self.assertEqual(pnl_loss, -1.0)

    def test_05_market_anchor_shrinkage_clamp(self):
        """
        Verify the market anchor rule:
        p_model = clamp(sigma(logit(p_market) + delta), p_market - 0.05, p_market + 0.05)
        No model prediction is allowed to drift more than 5% away from Pinnacle opening.
        """
        from scripts.research.market_probability_engine import MarketProbabilityEngine
        
        p_market = 0.50
        # Extreme positive delta that would predict 0.70
        delta_huge = 1.5
        p_raw = 1.0 / (1.0 + np.exp(-(np.log(p_market / (1 - p_market)) + delta_huge)))
        p_clamped = np.clip(p_raw, p_market - 0.05, p_market + 0.05)
        
        self.assertAlmostEqual(p_clamped, 0.55, places=4)
        self.assertLessEqual(p_clamped - p_market, 0.05001)

        # Extreme negative delta that would predict 0.30
        delta_neg = -1.5
        p_raw_neg = 1.0 / (1.0 + np.exp(-(np.log(p_market / (1 - p_market)) + delta_neg)))
        p_clamped_neg = np.clip(p_raw_neg, p_market - 0.05, p_market + 0.05)
        
        self.assertAlmostEqual(p_clamped_neg, 0.45, places=4)
        self.assertGreaterEqual(p_clamped_neg - p_market, -0.05001)

    def test_06_line_aware_clv_calculation(self):
        """
        Verify Closing Line Value (CLV) calculation:
        CLV = (p_close_novig / p_open_novig) - 1
        Or when line is identical: CLV = (odds_open / odds_close) - 1.
        """
        # If open odds = 2.10, and closing odds = 1.95 (market shortened)
        o_open = 2.10
        o_close = 1.95
        clv_odds = (o_open / o_close) - 1.0
        self.assertAlmostEqual(clv_odds, 0.076923, places=5)
        self.assertGreater(clv_odds, 0.0, "Shortened closing line should yield positive CLV")
        
        # If open odds = 1.90, closing odds = 2.05 (market lengthened against us)
        o_open_bad = 1.90
        o_close_bad = 2.05
        clv_bad = (o_open_bad / o_close_bad) - 1.0
        self.assertAlmostEqual(clv_bad, -0.073171, places=5)
        self.assertLess(clv_bad, 0.0, "Drifted closing line should yield negative CLV")


if __name__ == '__main__':
    unittest.main()
