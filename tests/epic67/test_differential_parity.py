"""
SALMO.DEV — EPIC 67A: Exhaustive Differential Parity Test Suite
Tests exact parity between TypeScript FourMarketShadowEngine and Python Reference Implementation
across 7,260 exhaustive (scores 0-10 x lines x sides/selections) combinations.
"""

import os
import json
import unittest
from tests.epic67.reference_settlement import (
    reference_settle_ah,
    reference_settle_ou,
    reference_profit,
    reference_expected_profit,
    reference_5way_ah_grid
)

class TestDifferentialParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        json_path = os.path.join(os.path.dirname(__file__), "..", "..", "scratch", "ts_settlement_grid.json")
        if not os.path.exists(json_path):
            raise FileNotFoundError(f"Missing {json_path}. Run node scratch/export_engine_settlements.js first.")
        with open(json_path, "r", encoding="utf-8") as f:
            cls.ts_results = json.load(f)

    def test_01_exhaustive_settlement_parity(self):
        """Verify 100% agreement across all 7,260 scenarios between Python and TypeScript."""
        self.assertEqual(len(self.ts_results), 7260)
        
        mismatches = 0
        total_checked = 0
        
        for item in self.ts_results:
            total_checked += 1
            item_type = item['type']
            h = item['h']
            a = item['a']
            line = item['line']
            ts_outcome = item['outcome']
            ts_profit = item['profit']
            
            if item_type == 'AH':
                side = item['side']
                py_outcome = reference_settle_ah(side, line, h, a)
                py_profit = reference_profit(py_outcome, odds=2.00, stake=1.0)
            elif item_type == 'OU':
                sel = item['selection']
                py_outcome = reference_settle_ou(sel, line, h, a)
                py_profit = reference_profit(py_outcome, odds=2.00, stake=1.0)
            else:
                continue
                
            if py_outcome != ts_outcome or abs(py_profit - ts_profit) > 1e-4:
                mismatches += 1
                if mismatches <= 5:
                    print(f"MISMATCH in {item_type}: h={h}, a={a}, line={line} -> TS=({ts_outcome}, {ts_profit}) vs PY=({py_outcome}, {py_profit})")
                    
        self.assertEqual(mismatches, 0, f"Found {mismatches} mismatches out of {total_checked} scenarios!")
        print(f"\n[DIFFERENTIAL TEST SUCCESS] Exact 100.00% match across all {total_checked:,} exhaustive scenarios!")

    def test_02_ev_5way_parity_synthetic_grid(self):
        """Verify 5-way Asian Handicap expected profit decomposition on test grid."""
        # Create a simple synthetic grid
        grid = [[0.0] * 7 for _ in range(7)]
        # Put 35% on 1-0, 30% on 0-0, 35% on 0-1
        grid[1][0] = 0.35
        grid[0][0] = 0.30
        grid[0][1] = 0.35
        
        # Line 0.0 (Push line)
        decomp_home = reference_5way_ah_grid(grid, handicap_line=0.0, is_away=False)
        self.assertAlmostEqual(decomp_home['win'], 0.35, places=4)
        self.assertAlmostEqual(decomp_home['push'], 0.30, places=4)
        self.assertAlmostEqual(decomp_home['loss'], 0.35, places=4)
        
        # Test EV with odds = 3.00:
        # Expected profit = 0.35 * 2.0 + 0.30 * 0.0 + 0.35 * (-1.0) = 0.70 - 0.35 = 0.35 (+35.0%)
        ev_profit = reference_expected_profit(decomp_home, odds=3.00)
        self.assertAlmostEqual(ev_profit, 0.35, places=4)
        
        # Line -0.25 (Quarter line)
        decomp_q = reference_5way_ah_grid(grid, handicap_line=-0.25, is_away=False)
        # 1-0: 1 - 0 - 0.25 = +0.75 -> WIN (35%)
        # 0-0: 0 - 0 - 0.25 = -0.25 -> HALF_LOSS (30%)
        # 0-1: 0 - 1 - 0.25 = -1.25 -> LOSS (35%)
        self.assertAlmostEqual(decomp_q['win'], 0.35, places=4)
        self.assertAlmostEqual(decomp_q['half_loss'], 0.30, places=4)
        self.assertAlmostEqual(decomp_q['loss'], 0.35, places=4)
        self.assertAlmostEqual(decomp_q['push'], 0.0, places=4)
        
        # Expected profit with odds = 2.00:
        # 0.35 * (2-1) + 0.30 * (-0.5) + 0.35 * (-1) = 0.35 - 0.15 - 0.35 = -0.15 (-15.0%)
        ev_q = reference_expected_profit(decomp_q, odds=2.00)
        self.assertAlmostEqual(ev_q, -0.15, places=4)

if __name__ == "__main__":
    unittest.main()
