"""
Test Suite: AH Settlement Remediation (DEF-01 & DEF-05)
Exhaustively tests:
1. 0-0 Draw settlement: Home -0.5 loses, Away +0.5 wins.
2. 650-case grid across all 25 lines x 13 goal diffs x 2 sides.
3. Whole-ball, half-ball, quarter-ball payoffs.
4. Complementary symmetry between Home and Away.
5. Strict universe line bounds (|line| <= 3.00) rejecting extreme handicaps.
"""

import pytest
from scripts.research.epic74b.ah_settlement_engine import get_ah_return, validate_ah_line, MAX_AH_LINE


def test_01_draw_settlement_counterexample_resolution():
    """DEF-01: Proves Away +0.5 wins and Home -0.5 loses on a 0-0 draw."""
    D = 0  # 0-0 draw
    odds = 1.95
    
    # Bettor takes Home -0.5
    ret_home = get_ah_return(D=D, line=-0.5, side=+1, odds=odds, contract="bettor")
    assert ret_home == -1.0, "Home -0.5 must lose on a 0-0 draw"
    
    # Bettor takes Away +0.5
    ret_away = get_ah_return(D=D, line=+0.5, side=-1, odds=odds, contract="bettor")
    assert pytest.approx(ret_away, abs=1e-7) == odds - 1.0, "Away +0.5 must win on a 0-0 draw"
    
    # Complementary sum under fair odds 2.0 must equal exactly 0.0
    r_h_fair = get_ah_return(D=D, line=-0.5, side=+1, odds=2.0, contract="bettor")
    r_a_fair = get_ah_return(D=D, line=+0.5, side=-1, odds=2.0, contract="bettor")
    assert pytest.approx(r_h_fair + r_a_fair, abs=1e-9) == 0.0


def test_02_fixture_home_contract():
    """Verify fixture_home contract where Away uses the counter-side of Home line."""
    D = 0
    odds = 1.95
    line_h = -0.5
    
    # Home takes -0.5
    r_home = get_ah_return(D=D, line=line_h, side=+1, odds=odds, contract="fixture_home")
    assert r_home == -1.0
    
    # Away takes opposite of Home -0.5
    r_away = get_ah_return(D=D, line=line_h, side=-1, odds=odds, contract="fixture_home")
    assert pytest.approx(r_away, abs=1e-7) == odds - 1.0


def test_03_exhaustive_650_cases_grid():
    """Exhaustive 650-case test covering all lines -3.0 to +3.0 in 0.25 steps."""
    lines = [x / 4.0 for x in range(-12, 13)]  # 25 lines: -3.0 to +3.0
    goal_diffs = list(range(-6, 7))             # 13 goal diffs: -6 to +6
    odds = 1.95
    
    cases_tested = 0
    for line in lines:
        for D in goal_diffs:
            for side in [+1, -1]:
                ret = get_ah_return(D, line, side, odds, contract="bettor")
                cases_tested += 1
                
                # Check valid return bounds
                assert ret >= -1.0
                assert ret <= (odds - 1.0) + 1e-7
                
                # Check whole ball pushes
                if abs(line * 4) % 4 == 0:
                    delta = (+1.0 if side == +1 else -1.0) * D + line
                    if abs(delta) < 1e-7:
                        assert ret == 0.0
                        
    assert cases_tested == 25 * 13 * 2  # Exactly 650 cases


def test_04_quarter_line_half_win_half_loss():
    """Verify quarter lines correctly award half-wins (+0.5*(odds-1)) and half-losses (-0.5)."""
    odds = 2.00
    
    # Home -0.25 with D = 0: Home splits into 0.0 (push) and -0.5 (loss) -> half loss (-0.50)
    ret_h_q = get_ah_return(D=0, line=-0.25, side=+1, odds=odds)
    assert pytest.approx(ret_h_q, abs=1e-7) == -0.50
    
    # Away +0.25 with D = 0: Away splits into 0.0 (push) and +0.5 (win) -> half win (+0.50)
    ret_a_q = get_ah_return(D=0, line=+0.25, side=-1, odds=odds)
    assert pytest.approx(ret_a_q, abs=1e-7) == +0.50


def test_05_universe_bounds_rejection():
    """DEF-05: Verify lines with |line| > 3.00 are strictly rejected."""
    with pytest.raises(ValueError, match="exceeds pre-registered bounds"):
        get_ah_return(D=1, line=3.25, side=+1, odds=1.95)
        
    with pytest.raises(ValueError, match="exceeds pre-registered bounds"):
        get_ah_return(D=1, line=-5.75, side=+1, odds=1.95)
        
    with pytest.raises(ValueError, match="not a valid quarter-line"):
        get_ah_return(D=1, line=0.33, side=+1, odds=1.95)
        
    # Line exactly 3.0 must pass
    ret_boundary = get_ah_return(D=4, line=3.0, side=+1, odds=1.95)
    assert pytest.approx(ret_boundary, abs=1e-7) == 0.95
