"""
Tests for Betfair Exchange De-Vigging, Unified Sharp-Close Precedence,
and Exact Quarter-Line AH Expected Value Formula Parity.
"""

from __future__ import annotations

import math
from datetime import date

import numpy as np
import pytest

from pipelines.archive.sources.football_data import parse_football_data_csv
from pipelines.archive.transform.canonicalize import build_canonical_records
from pipelines.archive.transform.devig import compute_ah_profit, settle_asian_handicap
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.quant.score_matrix import (
    derive_ah_5outcome_from_matrix,
    dixon_coles_matrix,
)


def test_betfair_exchange_csv_parsing_and_unified_sharp_precedence():
    """
    Verify strict sharp-benchmark precedence:
      Row 1: Pinnacle present -> sharp_close_source == 'pinnacle'
      Row 2: Pinnacle missing, Betfair Exchange present -> sharp_close_source == 'betfair_exchange'
      Row 3: Pinnacle & Betfair missing, Closing Avg present -> sharp_close_source == 'market_avg'
    """
    csv_text = (
        "Div,Date,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,"
        "PSH,PSD,PSA,PSCH,PSCD,PSCA,"
        "BFEH,BFED,BFEA,BFECH,BFECD,BFECA,"
        "AvgH,AvgD,AvgA,AvgCH,AvgCD,AvgCA,"
        "P>2.5,P<2.5,PC>2.5,PC<2.5,BFE>2.5,BFE<2.5,BFEC>2.5,BFEC<2.5,AvgC>2.5,AvgC<2.5,"
        "AHh,AHCh,PAHH,PAHA,PCAHH,PCAHA,BFEAHH,BFEAHA,BFECAHH,BFECAHA,AvgCAHH,AvgCAHA\n"
        # Row 1: Pinnacle present
        "E0,10/01/2026,15:00,Arsenal,Chelsea,2,1,H,"
        "1.80,3.70,4.60,1.75,3.80,4.80,"
        "1.82,3.75,4.70,1.77,3.85,4.90,"
        "1.78,3.65,4.50,1.74,3.75,4.70,"
        "1.85,2.05,1.82,2.08,1.86,2.06,1.84,2.08,1.80,2.02,"
        "-0.75,-0.75,1.98,1.94,1.95,1.97,2.00,1.95,1.97,1.98,1.92,1.93\n"
        # Row 2: Pinnacle absent (post-Jan 2026), Betfair Exchange present
        "E0,20/01/2026,15:00,Liverpool,Everton,3,0,H,"
        ",,,,,,"
        "1.45,4.90,7.80,1.42,5.10,8.20,"
        "1.42,4.70,7.20,1.40,4.85,7.50,"
        ",,,,1.68,2.30,1.65,2.36,1.62,2.28,"
        "-1.25,-1.25,,,,,1.96,1.98,1.94,2.00,1.90,1.94\n"
        # Row 3: Pinnacle & Betfair absent, Closing Market Avg present
        "E0,25/01/2026,15:00,Chelsea,Fulham,1,1,D,"
        ",,,,,,"
        ",,,,,,"
        "1.70,3.80,5.00,1.68,3.85,5.10,"
        ",,,,,,,,1.80,2.00,"
        "-0.75,-0.75,,,,,,,,,1.90,1.95\n"
    )

    fd_rows = parse_football_data_csv(csv_text.encode("utf-8"), "E0", "2526")
    assert len(fd_rows) == 3

    canonical, summary = build_canonical_records(fd_rows, [], TeamMatcher())
    assert len(canonical) == 3
    assert summary.pinnacle_close_count == 1
    assert summary.sharp_close_count == 3

    assert canonical[0]["sharp_close_source_1x2"] == "pinnacle"
    assert canonical[0]["sharp_close_source_ou25"] == "pinnacle"
    assert canonical[0]["sharp_close_source_ah"] == "pinnacle"

    assert canonical[1]["sharp_close_source_1x2"] == "betfair_exchange"
    assert canonical[1]["sharp_close_source_ou25"] == "betfair_exchange"
    assert canonical[1]["sharp_close_source_ah"] == "betfair_exchange"
    assert math.isclose(
        canonical[1]["sharp_close_prob_h"] + canonical[1]["sharp_close_prob_d"] + canonical[1]["sharp_close_prob_a"],
        1.0,
        abs_tol=1e-6,
    )

    assert canonical[2]["sharp_close_source_1x2"] == "market_avg"
    assert canonical[2]["sharp_close_source_ou25"] == "market_avg"
    assert canonical[2]["sharp_close_source_ah"] == "market_avg"


@pytest.mark.parametrize("line", [-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0])
def test_quarter_line_ah_ev_matches_exact_score_grid_settlement(line: float):
    """
    Verify AH5OutcomeProbs.expected_value(odds) matches direct sum over all 11x11 scores
    using exact `settle_asian_handicap` + `compute_ah_profit`, and EV(O_fair) == 0.000000.
    """
    mat = dixon_coles_matrix(1.62, 1.18, rho=-0.06, lam_3=0.04)
    ah_home = derive_ah_5outcome_from_matrix(mat, line, side="home")
    assert math.isclose(
        ah_home.p_full_win + ah_home.p_half_win + ah_home.p_push + ah_home.p_half_loss + ah_home.p_full_loss,
        1.0,
        abs_tol=1e-10,
    )

    # 1. Exact EV == 0 at fair odds
    o_fair = ah_home.fair_odds
    assert math.isclose(ah_home.expected_value(o_fair), 0.0, abs_tol=1e-10)

    # 2. Exact match against direct cell-by-cell settlement expectation at O = 2.04
    test_odds = 2.04
    direct_ev = 0.0
    for h in range(mat.shape[0]):
        for a in range(mat.shape[1]):
            res = settle_asian_handicap(h, a, line, "home")
            direct_ev += float(mat[h, a]) * compute_ah_profit(res.outcome, test_odds, stake=1.0)

    assert math.isclose(ah_home.expected_value(test_odds), direct_ev, abs_tol=1e-8)
