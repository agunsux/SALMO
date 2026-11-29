"""Tests for block-bootstrap determinism, Kelly bankroll bounds, and end-to-end walk-forward smoke."""

from __future__ import annotations

import math

import numpy as np

from pipelines.quant.backtest import run_single_fold, simulate_bets, summarize_bets
from pipelines.quant.stats import block_bootstrap_mean, simulate_bankroll
from pipelines.quant.tests.test_leakage_guard_perturbation import _make_synthetic_archive


def test_block_bootstrap_determinism_and_direction():
    rng = np.random.default_rng(7)
    blocks = np.repeat(np.arange(1, 51), 10)
    # Strong positive signal (+0.15 per bet)
    pos_vals = rng.normal(loc=0.15, scale=0.4, size=len(blocks))

    r1 = block_bootstrap_mean(pos_vals, blocks, n_boot=1000, seed=42)
    r2 = block_bootstrap_mean(pos_vals, blocks, n_boot=1000, seed=42)

    assert r1 == r2, "Bootstrap with identical fixed seed must be 100% deterministic"
    assert r1.ci_low > 0.0
    assert r1.p_value_gt_zero < 0.01
    assert r1.n_blocks == 50

    # Negative signal
    neg_vals = rng.normal(loc=-0.10, scale=0.4, size=len(blocks))
    rn = block_bootstrap_mean(neg_vals, blocks, n_boot=1000, seed=42)
    assert rn.mean < 0.0
    assert rn.p_value_gt_zero > 0.90


def test_fractional_kelly_bankroll_cap_and_drawdown():
    blocks = np.arange(1, 21)
    pnls = np.array([1.0, -1.0, 0.9, -1.0, 0.95] * 4, dtype=np.float64)
    odds = np.full(20, 2.0, dtype=np.float64)
    evs = np.full(20, 0.05, dtype=np.float64)

    res = simulate_bankroll(pnls, odds, evs, blocks, kelly_fraction=0.25, max_bet_frac=0.03)
    assert res["kelly_final_bankroll"] > 0.0
    assert 0.0 <= res["kelly_max_dd_pct"] <= 100.0
    assert res["flat_max_dd_units"] >= 1.0


def test_walkforward_single_fold_end_to_end_smoke():
    # Build synthetic 3-season dataset (2223, 2324, 2425)
    df1 = _make_synthetic_archive(n_weeks=24, seed=11)
    df1["season_code"] = ["2223" if i < 32 else ("2324" if i < 64 else "2425") for i in range(len(df1))]

    test_df, preds_map, meta = run_single_fold(
        df1,
        train_seasons=["2223"],
        val_seasons=["2324"],
        test_seasons=["2425"],
    )
    assert len(test_df) == meta["test_n"] > 0
    assert set(preds_map.keys()) == {
        "Market_SharpOpen",
        "Market_SharpClose",
        "M1_Baseline_DixonColes",
        "M2_Enhanced_DC_Elo_ProxyXG",
        "M3_Hybrid_MarketBlend",
    }

    # Simulate bets on market_max_open & summarize
    bdf = simulate_bets(
        test_df,
        preds_map["M3_Hybrid_MarketBlend"],
        strategy_name="M3_Hybrid_MarketBlend",
        venue="market_max_open",
        ev_threshold=0.01,
        use_confidence_gate=False,
    )
    summ = summarize_bets(bdf, n_boot=200, seed=42)
    assert summ["bets"] == len(bdf)
    assert math.isfinite(summ["flat_yield_pct"])
