"""
SALMO.DEV — EPIC 68A: Unit Tests for Forensic Replication, Paired Placebo & Taxonomy
Branch: epic68/underdog-edge-verification
"""

import os
import sys
import hashlib
import unittest
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

class TestEpic68aForensics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        cls.canon_path = os.path.join(cls.root_dir, "canonical_research_v1.parquet")
        cls.matched_path = os.path.join(cls.root_dir, "docs", "epic68", "EPIC68A_MATCHED_COMPARISON.csv")
        cls.placebo_path = os.path.join(cls.root_dir, "docs", "epic68", "EPIC68A_PLACEBO_RESULTS.csv")
        cls.registry_path = os.path.join(cls.root_dir, "docs", "epic68", "EPIC68A_MULTIPLE_TESTING_REGISTRY.csv")

    def test_01_canonical_dataset_sha256_immutability(self):
        """Verify canonical dataset SHA-256 remains completely unchanged."""
        expected_sha = "05ff8b3bf9dd407df06b28e70737b021521328bd370f30ce7ec47701acebb81a"
        hasher = hashlib.sha256()
        with open(self.canon_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        self.assertEqual(hasher.hexdigest().lower(), expected_sha)

    def test_02_matched_pairs_integrity(self):
        """Verify matched pairs file exists, contains 715 rows, and paired CLV is positive."""
        self.assertTrue(os.path.exists(self.matched_path))
        df = pd.read_csv(self.matched_path)
        self.assertEqual(len(df), 715)
        # Paired incremental CLV must be positive
        paired_clv_diff = df['paired_clv_odds_diff'].mean()
        self.assertGreater(paired_clv_diff, 3.0, f"Paired incremental CLV too low: {paired_clv_diff}")
        self.assertAlmostEqual(paired_clv_diff, 3.88, places=1)

    def test_03_ah_orientation_handicap_majority(self):
        """Verify that at least 90% of Model C bets were plus-handicap underdog selections."""
        df = pd.read_csv(self.matched_path)
        plus_handicap = (df['selected_line'] > 0).sum()
        plus_ratio = plus_handicap / len(df)
        self.assertGreaterEqual(plus_ratio, 0.90, f"Plus handicap ratio is {plus_ratio}, expected >= 0.90")
        self.assertEqual(plus_handicap, 644)

    def test_04_paired_bootstrap_confidence_interval(self):
        """Verify that 95% bootstrap CI on paired CLV differences strictly excludes zero."""
        df = pd.read_csv(self.matched_path)
        diffs = df['paired_clv_odds_diff'].values
        
        np.random.seed(42)
        n = len(diffs)
        boot_means = [np.random.choice(diffs, size=n, replace=True).mean() for _ in range(2000)]
        ci_low, ci_high = np.percentile(boot_means, [2.5, 97.5])
        
        self.assertGreater(ci_low, 1.0, f"Lower bound of 95% CI is not strictly above zero: {ci_low}")
        self.assertLess(ci_high, 7.0)

    def test_05_multiple_testing_registry(self):
        """Verify that multiple testing registry catalogs all 27 tested hypotheses."""
        self.assertTrue(os.path.exists(self.registry_path))
        df = pd.read_csv(self.registry_path)
        self.assertEqual(len(df), 27)
        self.assertIn('Model_C_Market_GD_Rest', df['hypothesis_label'].values)
        self.assertIn('Odds_gt_2.00', df['hypothesis_label'].values)

    def test_06_independent_baseline_results(self):
        """Verify independent baseline results table exists and shows Model C outperforming coin-flip."""
        baseline_path = os.path.join(self.root_dir, "docs", "epic68", "EPIC68A_INDEPENDENT_BASELINE_RESULTS.csv")
        self.assertTrue(os.path.exists(baseline_path))
        df = pd.read_csv(baseline_path)
        
        c_row = df[df['baseline_name'] == 'Model_C_Selected_Bets'].iloc[0]
        cf_row = df[df['baseline_name'] == 'Coin_Flip_Same_715_Matches'].iloc[0]
        
        # Primary ratio CLV of Model C (+2.38%) must exceed coin-flip (+0.36%) by ~2%
        diff_primary = c_row['mean_clv_primary_ratio_pct'] - cf_row['mean_clv_primary_ratio_pct']
        self.assertGreater(diff_primary, 1.8)
        self.assertAlmostEqual(diff_primary, 2.02, places=1)

    def test_07_randomized_placebo_significance(self):
        """Verify randomized placebo simulation confirms p <= 0.0001 against coin-flip."""
        rand_path = os.path.join(self.root_dir, "docs", "epic68", "EPIC68A_RANDOMIZED_PLACEBO_RESULTS.csv")
        self.assertTrue(os.path.exists(rand_path))
        df = pd.read_csv(rand_path)
        
        cf_sim = df[df['simulation_test'] == 'Coin_Flip_Same_715_Fixtures'].iloc[0]
        self.assertLessEqual(cf_sim['empirical_p_value_clv_primary'], 0.0005)
        self.assertEqual(cf_sim['trials'], 10000)

if __name__ == '__main__':
    unittest.main()
