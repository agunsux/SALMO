"""Offline unit tests for Phase 12A League Intelligence Matrix, KPI & Residual scripts."""
from __future__ import annotations

from datetime import date, timedelta
import math
from typing import List

import numpy as np
import pandas as pd
import pytest

from scripts.research import audit_edge_density_and_residuals as aer
from scripts.research import audit_league_intelligence_matrix as lim


def _make_synthetic_league_df(
    league_code: str,
    *,
    n_teams: int = 8,
    gamma: float = 0.30,
    rho: float = -0.05,
    mu0: float = 0.20,
    seed: int = 123,
    seasons: tuple[str, ...] = ("2122", "2223", "2324"),
    start_date: date = date(2021, 8, 1),
) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    teams = [f"{league_code}_T{i}" for i in range(n_teams)]
    att = np.linspace(-0.35, 0.35, n_teams)
    dfn = np.linspace(-0.25, 0.25, n_teams)
    rows: List[dict] = []
    cur = start_date
    uid = 0
    for s_idx, season in enumerate(seasons):
        season_start = start_date + timedelta(days=365 * s_idx)
        cur = season_start
        for _round in range(10):
            for i in range(n_teams):
                for j in range(n_teams):
                    if i == j:
                        continue
                    lh = math.exp(mu0 + gamma + att[i] - dfn[j])
                    la = math.exp(mu0 + att[j] - dfn[i])
                    mat = lim.clamped_dixon_coles_matrix(lh, la, rho=rho)
                    flat_idx = int(rng.choice(mat.size, p=mat.ravel()))
                    hg, ag = divmod(flat_idx, mat.shape[1])
                    y = 0 if hg > ag else (1 if hg == ag else 2)
                    rows.append({
                        "match_uid": f"{league_code}_{uid}",
                        "league_code": league_code,
                        "season_code": season,
                        "match_date": cur,
                        "home_team_id": teams[i],
                        "away_team_id": teams[j],
                        "home_team_name": teams[i],
                        "away_team_name": teams[j],
                        "home_goals": int(hg),
                        "away_goals": int(ag),
                        "outcome_1x2": ["H", "D", "A"][y],
                        "pin_close_h": np.nan if season == "2627" else 2.10,
                        "pin_close_d": np.nan if season == "2627" else 3.40,
                        "pin_close_a": np.nan if season == "2627" else 3.60,
                        "bfech": 2.05,
                        "bfecd": 3.50,
                        "bfeca": 3.70,
                    })
                    uid += 1
            cur += timedelta(days=14)
    return pd.DataFrame(rows)


def test_jpn_calendar_transition_and_folds():
    assert lim.effective_era_start("JPN") == date(2021, 1, 1)
    assert lim.effective_era_start("AUT") == date(2021, 7, 1)
    assert lim.oos_folds_for_league("JPN") == ("2023", "2024", "2025", "2627")
    assert lim.oos_folds_for_league("AUT") == ("2324", "2425", "2526", "2627")
    assert lim.pre_oos_val_season("JPN") == "2022"
    assert lim.active_seasons_for_league("JPN") == ("2025", "2627")


def test_summer_calendar_folds_and_era_start():
    for code in ("BRA", "USA", "SWE", "NOR"):
        assert lim.effective_era_start(code) == date(2021, 1, 1)
        assert lim.oos_folds_for_league(code) == ("2023", "2024", "2025", "2026")
        assert lim.pre_oos_val_season(code) == "2022"
        assert lim.active_seasons_for_league(code) == ("2025", "2026")


def test_walk_forward_zero_lookahead_and_future_perturbation():
    base_df = _make_synthetic_league_df("AUT", seed=7, seasons=("2122", "2223", "2324"))
    perturbed = base_df.copy()
    # Flip ALL outcomes strictly after 2023-10-01; predictions before 2023-10-01 MUST be unchanged!
    cutoff = date(2023, 10, 1)
    future_mask = perturbed["match_date"] >= cutoff
    perturbed.loc[future_mask, "home_goals"] = 5
    perturbed.loc[future_mask, "away_goals"] = 0

    wf_a = lim.run_league_walk_forward(base_df, "AUT")
    wf_b = lim.run_league_walk_forward(perturbed, "AUT")

    early_a = [r for r in wf_a["pred_rows"] if date.fromisoformat(r["match_date"]) < cutoff]
    early_b = [r for r in wf_b["pred_rows"] if date.fromisoformat(r["match_date"]) < cutoff]
    assert len(early_a) > 0 and len(early_a) == len(early_b)
    for ra, rb in zip(early_a, early_b):
        assert ra["match_uid"] == rb["match_uid"]
        assert ra["p_h"] == pytest.approx(rb["p_h"], abs=1e-12)
        assert ra["p_d"] == pytest.approx(rb["p_d"], abs=1e-12)
        assert ra["p_a"] == pytest.approx(rb["p_a"], abs=1e-12)


def test_independent_fit_recovers_distinct_params_and_beats_naive_transfer():
    df_low_ha = _make_synthetic_league_df("AUT", gamma=0.05, rho=-0.10, mu0=0.45, seed=11)
    df_high_ha = _make_synthetic_league_df("E0", gamma=0.55, rho=0.05, mu0=0.05, seed=22)

    wf_e0 = lim.run_league_walk_forward(df_high_ha, "E0", record_cutoffs=True)
    wf_aut = lim.run_league_walk_forward(df_low_ha, "AUT", epl_cutoff_params=wf_e0["cutoff_params"])

    sum_e0 = lim.summarize_league_predictions(wf_e0["pred_rows"])
    sum_aut = lim.summarize_league_predictions(wf_aut["pred_rows"])

    assert sum_e0["params"]["gamma_mean"] > sum_aut["params"]["gamma_mean"] + 0.25
    tr = sum_aut["vs_epl_transfer"]
    assert tr is not None and tr["n"] > 0
    # Independent fit must outperform heavily mismatched naive EPL transfer (negative delta LL)
    assert tr["delta_ll_indep_minus_epl_transfer"] < 0.0


def test_unblended_pin_vs_bfe_separation_in_2627():
    df = _make_synthetic_league_df("POL", seed=5, seasons=("2122", "2223", "2627"))
    wf = lim.run_league_walk_forward(df, "POL")
    summary = lim.summarize_league_predictions(wf["pred_rows"])
    assert summary["vs_pin"]["blended"] is False
    assert summary["vs_bfe"]["blended"] is False
    assert summary["vs_pin"]["n"] == 0
    assert summary["vs_pin"]["coverage_pct"] == 0.0
    assert summary["vs_bfe"]["n"] == summary["n_oos"]
    assert summary["vs_bfe"]["coverage_pct"] == 100.0


def test_benjamini_hochberg_fdr_monotonic_and_noise_label():
    p_vals = [0.001, 0.02, 0.04, 0.20, 0.80]
    q_vals, rejected = aer.benjamini_hochberg_fdr(p_vals, alpha=0.05)
    assert len(q_vals) == 5
    # Verify exact BH values sorted: 0.001*5/1=0.005, 0.02*5/2=0.05, 0.04*5/3=0.066667, 0.2*5/4=0.25, 0.8*5/5=0.8
    assert q_vals[0] == pytest.approx(0.005, abs=1e-6)
    assert q_vals[1] == pytest.approx(0.05, abs=1e-6)
    assert q_vals[2] == pytest.approx(0.066667, abs=1e-6)
    assert rejected == [True, True, False, False, False]


def test_market_specific_kpi_separation_and_drawdown():
    picks = [
        {
            "pick_id": "m1", "league_code": "E0", "market": "ML", "settlement_status": "WIN",
            "pnl_units": 1.0, "stake_units": 1.0, "model_prob": 0.55, "sharp_source": "pinnacle",
            "clv_pct": 2.0, "is_published": True, "status": "ACTIVE", "kickoff_utc": "2026-12-01T15:00Z", "sealed_at": "2026-12-01T10:00Z",
        },
        {
            "pick_id": "m2", "league_code": "E0", "market": "ML", "settlement_status": "LOSS",
            "pnl_units": -1.0, "stake_units": 1.0, "model_prob": 0.50, "sharp_source": "pinnacle",
            "clv_pct": None, "is_published": True, "status": "ACTIVE", "kickoff_utc": "2026-12-02T15:00Z", "sealed_at": "2026-12-02T10:00Z",
        },
        {
            "pick_id": "a1", "league_code": "I1", "market": "AH", "settlement_status": "HALF_WIN",
            "pnl_units": 0.45, "stake_units": 1.0, "model_prob": 0.52, "sharp_source": "pinnacle",
            "clv_pct": 1.5, "is_published": True, "status": "ACTIVE", "kickoff_utc": "2026-12-03T15:00Z", "sealed_at": "2026-12-03T10:00Z",
        },
        {
            "pick_id": "a2", "league_code": "I1", "market": "AH", "settlement_status": "PUSH",
            "pnl_units": 0.0, "stake_units": 1.0, "model_prob": 0.50, "sharp_source": "pinnacle",
            "clv_pct": -0.5, "is_published": True, "status": "ACTIVE", "kickoff_utc": "2026-12-04T15:00Z", "sealed_at": "2026-12-04T10:00Z",
        },
        {
            "pick_id": "s1", "league_code": "SC0", "market": "ML", "settlement_status": "WIN",
            "pnl_units": 5.0, "stake_units": 1.0, "model_prob": 0.5, "sharp_source": "pinnacle",
            "clv_pct": 10.0, "is_published": True, "status": "ACTIVE", "kickoff_utc": "2026-12-05T15:00Z", "sealed_at": "2026-12-05T10:00Z",
        },
    ]
    bfe_map = {"m2": -1.2}

    ml = aer.compute_market_kpis(picks, bfe_map, market_filter="ML", bootstrap_resamples=200)
    ah = aer.compute_market_kpis(picks, bfe_map, market_filter="AH", bootstrap_resamples=200)
    assert ml["blended"] is False and ml["settled_picks"] == 2
    assert ml["net_units"] == pytest.approx(0.0)
    assert ml["max_drawdown_u"] == pytest.approx(1.0)
    assert ml["pin_clv"]["n"] == 1 and ml["pin_clv"]["coverage_pct"] == 50.0
    assert ml["bfe_clv"]["n"] == 1 and ml["bfe_clv"]["mean_pct"] == pytest.approx(-1.2)

    assert ah["settled_picks"] == 2
    assert ah["outcomes"]["HALF_WIN"] == 1 and ah["outcomes"]["PUSH"] == 1
    assert ah["win_rate_eff_non_push_pct"] == pytest.approx(50.0)
    assert ah["net_units"] == pytest.approx(0.45)
    assert ah["pin_clv"]["n"] == 2 and ah["bfe_clv"]["n"] == 0
    assert ah["power_flag"] == "INSUFFICIENT_SAMPLE"


def test_readonly_connection_enforces_transaction_read_only():
    calls = []

    class FakeConn:
        def __init__(self, dsn, options=None):
            calls.append(("connect", dsn, options))

        def execute(self, sql):
            calls.append(("execute", sql))

    conn = lim.open_readonly_connection("postgresql://example/db", connect_fn=FakeConn)
    assert conn is not None
    assert calls[0] == ("connect", "postgresql://example/db", "-c default_transaction_read_only=on")
    assert calls[1] == ("execute", "SET TRANSACTION READ ONLY")
