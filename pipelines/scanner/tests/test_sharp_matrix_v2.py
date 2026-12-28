"""Unit tests for Phase 11J Sharp Matrix v2 (math, equivalence, realism filters, isolation)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pytest

from pipelines.scanner import fair_price_telemetry as telemetry
from pipelines.scanner import run_7day_scan as scanner
from pipelines.scanner import sharp_matrix_v2 as sm
from scripts.research.audit_sharp_matrix_v2 import run_audit


NOW = datetime(2026, 12, 28, 8, 0, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[3]


# ---------------------------------------------------------------------------
# 1. Clamped Dixon-Coles Score Matrix (MAX_GOALS = 12) & League Rho Priors
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "lam_h,lam_a,rho",
    [
        (1.45, 1.15, -0.0687),
        (5.50, 5.20, 0.25),    # 1 - lh*la*rho = 1 - 7.15 < 0 -> must clamp to 0
        (5.50, 5.20, -0.35),   # 1 + lh*rho < 0 and 1 + la*rho < 0 -> must clamp to 0
        (0.05, 6.00, -0.50),
        (0.01, 0.01, 1.50),    # 1 - rho < 0 on (1,1) -> must clamp to 0
        (3.80, 3.80, 0.0011),
    ],
)
def test_clamped_dixon_coles_non_negative_and_normalized_13x13(lam_h, lam_a, rho):
    mat = sm.clamped_dixon_coles_matrix(lam_h, lam_a, rho=rho)
    assert sm.MAX_GOALS == 12
    assert mat.shape == (13, 13)
    assert np.all(np.isfinite(mat))
    assert float(mat.min()) >= 0.0
    assert float(mat.sum()) == pytest.approx(1.0, abs=1e-12)


def test_league_rho_priors_match_salmo_calibration():
    assert sm.league_rho("E0") == pytest.approx(-0.0687)
    assert sm.league_rho("e1") == pytest.approx(-0.0465)
    assert sm.league_rho("I1") == pytest.approx(-0.0142)
    assert sm.league_rho("I2") == pytest.approx(-0.0823)
    assert sm.league_rho("SC0") == pytest.approx(0.0011)
    # Fallback for leagues without calibrated anchor
    assert sm.league_rho("E3") == pytest.approx(-0.05)
    assert sm.league_rho("UNKNOWN") == pytest.approx(-0.05)
    assert sm.league_rho(None) == pytest.approx(-0.05)


# ---------------------------------------------------------------------------
# 2. Exact Push-Adjusted True EV Identity & 5-Outcome Quarter Kelly
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "market,line,selection,soft_odds",
    [
        ("AH", 0.0, "HOME", 2.10),
        ("AH", -1.0, "HOME", 2.40),
        ("AH", 1.0, "AWAY", 1.85),
        ("AH", -0.25, "HOME", 1.98),
        ("AH", -0.75, "HOME", 2.15),
        ("AH", 0.75, "AWAY", 1.92),
        ("AH", 0.25, "AWAY", 2.05),
        ("OU", 2.0, "OVER", 1.65),
        ("OU", 3.0, "UNDER", 1.78),
        ("OU", 2.25, "OVER", 1.88),
        ("OU", 2.75, "UNDER", 1.95),
    ],
)
def test_push_adjusted_true_ev_algebraic_identity_and_kelly(market, line, selection, soft_odds):
    mat = sm.clamped_dixon_coles_matrix(1.62, 1.18, rho=sm.league_rho("E0"))
    dist = sm.five_outcome_distribution(mat, market, line, selection)

    # Probability mass must sum to 1.0 and have non-trivial push/half-push mass on .0/.25/.75
    total_mass = dist.p_fw + dist.p_hw + dist.p_push + dist.p_hl + dist.p_fl
    assert total_mass == pytest.approx(1.0, abs=1e-12)
    assert 0.0 < dist.active_stake_r < 1.0

    # Identity 1: true_ev == W * (odds - 1) - L
    w = dist.p_fw + 0.5 * dist.p_hw
    l = dist.p_fl + 0.5 * dist.p_hl
    r = 1.0 - dist.p_push - 0.5 * (dist.p_hw + dist.p_hl)
    assert dist.active_stake_r == pytest.approx(r, abs=1e-12)

    ev_from_wl = w * (soft_odds - 1.0) - l
    ev_from_r = r * (soft_odds / dist.fair_odds - 1.0)
    assert dist.true_ev(soft_odds) == pytest.approx(ev_from_wl, abs=1e-12)
    assert dist.true_ev(soft_odds) == pytest.approx(ev_from_r, abs=1e-12)
    assert dist.true_ev(soft_odds) == pytest.approx(r * dist.naive_ev(soft_odds), abs=1e-12)

    # Anchoring to an external sharp fair probability preserves the exact same identity
    anchored = sm.anchor_five_outcome_dist(dist, 0.53)
    assert anchored.fair_cover_prob == pytest.approx(0.53, abs=1e-12)
    assert anchored.true_ev(soft_odds) == pytest.approx(
        anchored.active_stake_r * (soft_odds / anchored.fair_odds - 1.0), abs=1e-12
    )

    # Zero EV at fair odds -> Kelly == 0; positive EV above fair odds -> Kelly > 0
    assert sm.five_outcome_kelly_fraction(dist, dist.fair_odds) == pytest.approx(0.0, abs=1e-9)
    hi_odds = dist.fair_odds * 1.06
    qk = sm.five_outcome_kelly_fraction(dist, hi_odds, kelly_scale=0.25)
    assert 0.0 < qk < 0.25

    # Binary line reduces to classic Quarter Kelly = 0.25 * EV / (odds - 1)
    ml_dist = sm.five_outcome_distribution(mat, "ML", None, "HOME")
    ml_odds = ml_dist.fair_odds * 1.05
    expected_bin_qk = 0.25 * ml_dist.true_ev(ml_odds) / (ml_odds - 1.0)
    assert sm.five_outcome_kelly_fraction(ml_dist, ml_odds, kelly_scale=0.25) == pytest.approx(
        expected_bin_qk, abs=1e-10
    )


# ---------------------------------------------------------------------------
# 3. Worst-Case De-Vig, Multi-Line Fit (BTTS Excluded) & Sync Filter
# ---------------------------------------------------------------------------

def test_worst_case_devig_uses_shin_power_3way_and_power_mult_2way():
    ev_3w, p_3w, methods_3w = sm.worst_case_ev("ML", [1.55, 4.30, 6.20], 2, 6.60)
    assert set(methods_3w) == {"shin", "power"}
    assert ev_3w == pytest.approx(min(methods_3w.values()), abs=1e-12)
    assert p_3w * 6.60 - 1.0 == pytest.approx(ev_3w, abs=1e-12)

    ev_2w, p_2w, methods_2w = sm.worst_case_ev("AH", [1.50, 2.75], 1, 2.90, active_stake_r=0.80)
    assert set(methods_2w) == {"power", "multiplicative"}
    assert ev_2w == pytest.approx(min(methods_2w.values()), abs=1e-12)
    assert 0.80 * (p_2w * 2.90 - 1.0) == pytest.approx(ev_2w, abs=1e-12)


def test_multi_line_fit_recovers_lambdas_and_excludes_btts_and_unsynced_quotes():
    true_lh, true_la, rho = 1.72, 1.08, sm.league_rho("E0")
    mat = sm.clamped_dixon_coles_matrix(true_lh, true_la, rho=rho)

    targets = [
        sm.FitTarget("ML", s, None, sm.five_outcome_distribution(mat, "ML", None, s).fair_cover_prob)
        for s in ("HOME", "DRAW", "AWAY")
    ]
    for line in (1.5, 2.0, 2.5, 3.0, 3.5):
        targets.append(sm.FitTarget("OU", "OVER", line, sm.five_outcome_distribution(mat, "OU", line, "OVER").fair_cover_prob))
    for line in (-1.0, -0.5, 0.0, 0.5):
        targets.append(sm.FitTarget("AH", "HOME", line, sm.five_outcome_distribution(mat, "AH", line, "HOME").fair_cover_prob))
    # Inject a poisoned BTTS target -> MUST be ignored by fit_sharp_matrix
    targets.append(sm.FitTarget("BTTS", "YES", None, 0.99))

    fit = sm.fit_sharp_matrix(targets, league_code="E0")
    assert fit is not None and fit.converged
    assert "BTTS" not in fit.market_families
    assert fit.lam_home == pytest.approx(true_lh, abs=1e-4)
    assert fit.lam_away == pytest.approx(true_la, abs=1e-4)
    assert fit.fit_rmse < 1e-6

    # Synchronization filter rejects quotes > 300s apart from anchor
    t0 = NOW
    qtimes = {
        ("ML", None): {"pinnacle": [t0, t0, t0]},
        ("OU", 2.5): {"pinnacle": [t0 + timedelta(seconds=120), t0 + timedelta(seconds=120)]},
        ("AH", -0.5): {"pinnacle": [t0 + timedelta(seconds=301), t0 + timedelta(seconds=301)]},
    }
    synced = sm.filter_synchronized_market_keys(qtimes.keys(), qtimes, "pinnacle")
    assert ("ML", None) in synced and ("OU", 2.5) in synced
    assert ("AH", -0.5) not in synced


# ---------------------------------------------------------------------------
# 4. Equivalence Shopping (0.00% Model Error)
# ---------------------------------------------------------------------------

def test_equivalence_shopping_exact_identities():
    ml_probs = {"HOME": 0.48, "DRAW": 0.27, "AWAY": 0.25}
    ah_home = {
        -0.5: 0.48,
        0.5: 0.75,
        0.0: 0.48 / (0.48 + 0.25),
    }
    equiv = sm.derive_equivalence_benchmarks(ml_probs=ml_probs, ah_home_probs=ah_home)

    # AH -0.5 <-> ML (Home & Away), R = 1.0
    assert equiv[("AH", "HOME", -0.5)][:2] == pytest.approx((0.48, 1.0))
    assert equiv[("AH", "AWAY", -0.5)][:2] == pytest.approx((0.25, 1.0))
    assert equiv[("ML", "HOME", None)][:2] == pytest.approx((0.48, 1.0))
    assert equiv[("ML", "AWAY", None)][:2] == pytest.approx((0.25, 1.0))

    # AH +0.5 <-> Double Chance (1X / X2), R = 1.0
    assert equiv[("AH", "HOME", 0.5)][:2] == pytest.approx((0.75, 1.0))
    assert equiv[("AH", "AWAY", 0.5)][:2] == pytest.approx((0.52, 1.0))
    assert equiv[("DC", "1X", None)][:2] == pytest.approx((0.75, 1.0))
    assert equiv[("DC", "X2", None)][:2] == pytest.approx((0.52, 1.0))

    # AH 0.0 <-> Draw No Bet, exact push-adjusted R = 1 - P(DRAW) = 0.73
    expected_dnb_h = 0.48 / 0.73
    expected_dnb_a = 0.25 / 0.73
    assert equiv[("AH", "HOME", 0.0)][:2] == pytest.approx((expected_dnb_h, 0.73))
    assert equiv[("AH", "AWAY", 0.0)][:2] == pytest.approx((expected_dnb_a, 0.73))
    assert equiv[("DNB", "HOME", None)][:2] == pytest.approx((expected_dnb_h, 0.73))
    assert equiv[("DNB", "AWAY", None)][:2] == pytest.approx((expected_dnb_a, 0.73))

    # Synthetic Draw from Pinnacle AH +0.5 - AH -0.5 == 0.75 - 0.48 = 0.27
    assert equiv[("ML", "DRAW", None)][:2] == pytest.approx((0.27, 1.0))
    assert equiv[("ML", "DRAW", None)][2] == "equiv_synthetic_draw"


# ---------------------------------------------------------------------------
# 5. Execution Realism Filters (pinnacle+30, Exchanges, Stale Outlier, >15% EV)
# ---------------------------------------------------------------------------

def _synthetic_consistent_boards(*, sharp_key: str = "pinnacle"):
    mat = sm.clamped_dixon_coles_matrix(1.60, 1.15, rho=sm.league_rho("E0"))
    ml_p = [sm.five_outcome_distribution(mat, "ML", None, s).fair_cover_prob for s in ("HOME", "DRAW", "AWAY")]
    ou25_p = sm.five_outcome_distribution(mat, "OU", 2.5, "OVER").fair_cover_prob
    ah0_p = sm.five_outcome_distribution(mat, "AH", 0.0, "HOME").fair_cover_prob
    btts_p = sm.five_outcome_distribution(mat, "BTTS", None, "YES").fair_cover_prob

    # Add realistic ~2.5% Pinnacle vig
    vig = 1.025
    boards = {
        ("ML", None): {
            sharp_key: [1.0 / (p * vig) for p in ml_p],
            # Soft books: clean +3% EV on HOME, within 1.05x median (3 soft books)
            "bet365": [1.03 / ml_p[0], 0.96 / ml_p[1], 0.96 / ml_p[2]],
            "unibet": [1.00 / ml_p[0], 0.95 / ml_p[1], 0.95 / ml_p[2]],
            "betano": [0.99 / ml_p[0], 0.94 / ml_p[1], 0.94 / ml_p[2]],
        },
        ("OU", 2.5): {
            sharp_key: [1.0 / (ou25_p * vig), 1.0 / ((1.0 - ou25_p) * vig)],
            "bet365": [0.97 / ou25_p, 0.97 / (1.0 - ou25_p)],
            "unibet": [0.96 / ou25_p, 0.96 / (1.0 - ou25_p)],
            "betano": [0.95 / ou25_p, 0.95 / (1.0 - ou25_p)],
        },
        ("AH", 0.0): {
            sharp_key: [1.0 / (ah0_p * vig), 1.0 / ((1.0 - ah0_p) * vig)],
            "bet365": [0.97 / ah0_p, 0.97 / (1.0 - ah0_p)],
        },
        # Soft-only AH -0.5 (no Pinnacle AH -0.5) -> pure EQUIVALENCE from Pinnacle ML
        ("AH", -0.5): {
            "bet365": [1.035 / ml_p[0], 0.95 / (1.0 - ml_p[0])],
            "unibet": [1.01 / ml_p[0], 0.95 / (1.0 - ml_p[0])],
            "betano": [1.00 / ml_p[0], 0.95 / (1.0 - ml_p[0])],
        },
        # BTTS -> MATRIX_DERIVED (+4.5% EV, within 1.05x median)
        ("BTTS", None): {
            "bet365": [1.045 / btts_p, 0.95 / (1.0 - btts_p)],
            "unibet": [1.02 / btts_p, 0.95 / (1.0 - btts_p)],
            "betano": [1.01 / btts_p, 0.95 / (1.0 - btts_p)],
        },
    }
    return boards, ml_p, btts_p


def test_realism_filters_block_p30_exchanges_stale_outliers_and_feed_errors():
    # 1. pinnacle+30 rejected in strict mode, accepted only when strict_pinnacle=False
    boards_p30, _, _ = _synthetic_consistent_boards(sharp_key="pinnacle+30")
    fit_strict, sig_strict = sm.evaluate_fixture_boards(
        boards_p30,
        fixture_key="oddspapi:p30",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=NOW + timedelta(hours=24),
        observed_at=NOW,
        provider="oddspapi",
        strict_pinnacle=True,
    )
    assert fit_strict is None and sig_strict == []

    # 2. Strict pinnacle passes clean EQUIVALENCE, DIRECT_SHARP, and MATRIX_DERIVED signals
    boards_pin, ml_p, btts_p = _synthetic_consistent_boards(sharp_key="pinnacle")
    fit_ok, sig_ok = sm.evaluate_fixture_boards(
        boards_pin,
        fixture_key="oddspapi:pin",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=NOW + timedelta(hours=24),
        observed_at=NOW,
        provider="oddspapi",
        strict_pinnacle=True,
    )
    assert fit_ok is not None and fit_ok.fit_rmse <= 0.008
    tiers = {s["pricing_tier"] for s in sig_ok}
    assert {sm.TIER_EQUIVALENCE, sm.TIER_DIRECT_SHARP, sm.TIER_MATRIX_DERIVED} <= tiers

    # 3. Exchange variants are blocked while retail sportsbooks (incl. betfair_sb_uk / betfair_sb) stay allowed
    for ex in ("matchbook", "betfair", "betfair-ex", "betfair_ex_eu", "betfair_ex_it", "betfair_exchange", "betfair-exchange", "smarkets", "betdaq", "orbitx"):
        assert sm.is_blocked_exchange(ex) is True
    for retail in ("bet365", "unibet_nl", "betfair_sb_uk", "betfair_sb"):
        assert sm.is_blocked_exchange(retail) is False

    boards_ex, _, _ = _synthetic_consistent_boards(sharp_key="pinnacle")
    boards_ex[("BTTS", None)] = {
        "matchbook": [1.08 / btts_p, 0.95 / (1.0 - btts_p)],
        "betfair_ex_eu": [1.08 / btts_p, 0.95 / (1.0 - btts_p)],
        "smarkets": [1.08 / btts_p, 0.95 / (1.0 - btts_p)],
        "betdaq": [1.08 / btts_p, 0.95 / (1.0 - btts_p)],
        "orbitx": [1.08 / btts_p, 0.95 / (1.0 - btts_p)],
    }
    _, sig_ex = sm.evaluate_fixture_boards(
        boards_ex,
        fixture_key="oddspapi:ex",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=NOW + timedelta(hours=24),
        observed_at=NOW,
        provider="oddspapi",
    )
    assert not any(s["market"] == "BTTS" for s in sig_ex)

    # 4. Stale soft outlier (> 1.05x median with >= 3 soft books) rejected
    assert sm.is_stale_soft_outlier(2.11, 2.00, 3) is True
    assert sm.is_stale_soft_outlier(2.10, 2.00, 3) is False
    assert sm.is_stale_soft_outlier(2.30, 2.00, 2) is False

    boards_stale, _, _ = _synthetic_consistent_boards(sharp_key="pinnacle")
    boards_stale[("BTTS", None)] = {
        "bet365": [1.10 / btts_p, 0.95 / (1.0 - btts_p)],  # > 1.05x median (0.98/btts_p)
        "unibet": [0.98 / btts_p, 0.95 / (1.0 - btts_p)],
        "betano": [0.97 / btts_p, 0.95 / (1.0 - btts_p)],
    }
    _, sig_stale = sm.evaluate_fixture_boards(
        boards_stale,
        fixture_key="oddspapi:stale",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=NOW + timedelta(hours=24),
        observed_at=NOW,
        provider="oddspapi",
    )
    assert not any(s["market"] == "BTTS" for s in sig_stale)

    # 5. Feed error (> +15% EV) rejected even when median matches
    boards_feed, _, _ = _synthetic_consistent_boards(sharp_key="pinnacle")
    boards_feed[("BTTS", None)] = {
        "bet365": [1.18 / btts_p, 0.95 / (1.0 - btts_p)],
        "unibet": [1.17 / btts_p, 0.95 / (1.0 - btts_p)],
        "betano": [1.16 / btts_p, 0.95 / (1.0 - btts_p)],
    }
    _, sig_feed = sm.evaluate_fixture_boards(
        boards_feed,
        fixture_key="oddspapi:feed",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=NOW + timedelta(hours=24),
        observed_at=NOW,
        provider="oddspapi",
    )
    assert not any(s["market"] == "BTTS" for s in sig_feed)


# ---------------------------------------------------------------------------
# 6. Non-Blocking Isolation & Branch B Stick-to-ML Zero-Ledger-Touch Guarantee
# ---------------------------------------------------------------------------

def test_zero_transport_zero_ledger_touch_and_non_blocking_shadow_isolation(monkeypatch):
    # Static isolation checks on sharp_matrix_v2 and production modules (Branch B)
    sm_source = (ROOT / "pipelines/scanner/sharp_matrix_v2.py").read_text(encoding="utf-8")
    for forbidden in ("import httpx", "import requests", "telegram_notify", "from pipelines.scanner.providers", "salmo_picks_ledger"):
        assert forbidden not in sm_source

    fpt_source = (ROOT / "pipelines/scanner/fair_price_telemetry.py").read_text(encoding="utf-8")
    scan_source = (ROOT / "pipelines/scanner/run_7day_scan.py").read_text(encoding="utf-8")
    # Phase 11K keeps sharp_matrix_v2 isolated inside shadow-only fair_price_telemetry;
    # scanner never imports sharp_matrix_v2 directly and telemetry never writes to salmo_picks_ledger.
    assert "sharp_matrix_v2" not in scan_source
    assert "INSERT INTO public.salmo_picks_ledger" not in fpt_source
    assert "UPDATE public.salmo_picks_ledger" not in fpt_source

    # Behavioral check: a crash inside shadow telemetry NEVER disrupts public ML sealing
    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW if tz is None else NOW.astimezone(tz)

    def crash_shadow(*args, **kwargs):
        raise RuntimeError("simulated shadow hook failure")

    monkeypatch.setattr(scanner, "datetime", _FrozenDatetime)
    monkeypatch.setattr(scanner, "build_observations", crash_shadow)
    monkeypatch.setattr(scanner, "archive_anchor", lambda *args: (None, "MID_SEASON"))
    monkeypatch.setattr(scanner, "fit_live_league_params", lambda *args: (-0.05, 0.0))

    sealed = []
    monkeypatch.setattr(scanner, "insert_pick", lambda conn, row: (sealed.append(row) or ("pick-uuid", "a" * 64)))

    class StubConn:
        def execute(self, sql, params=None):
            return []

    kickoff = NOW + timedelta(hours=6)
    ts = (NOW - timedelta(minutes=2)).isoformat()

    def mk_board(*prices):
        return {
            "bookmakerIsActive": True,
            "suspended": False,
            "markets": {
                "101": {
                    "marketActive": True,
                    "outcomes": {
                        str(101 + i): {"players": {"0": {"active": True, "price": p, "bookmakerChangedAt": ts}}}
                        for i, p in enumerate(prices)
                    },
                }
            },
        }

    fixture = {
        "fixtureId": 1110,
        "tournamentId": scanner.LEAGUES["E0"].tournament,
        "participant1Name": "Home FC",
        "participant2Name": "Away FC",
        "sportId": 10,
        "statusId": 0,
        "startTime": kickoff.isoformat(),
        "bookmakerOdds": {
            "pinnacle": mk_board(2.05, 3.50, 4.00),
            "bet365": mk_board(2.16, 3.25, 3.80),  # Clean >+3.5% EV on ML HOME
        },
    }
    res = scanner.evaluate(
        StubConn(),
        [[fixture]],
        ["E0"],
        NOW,
        kickoff + timedelta(hours=2),
        publish=True,
    )
    assert res["inserted_count"] == 1
    assert len(sealed) == 1
    assert sealed[0]["market"] == "ML"
    assert sealed[0]["side"] == "HOME"


def test_audit_cli_triggers_branch_b_when_strict_signals_zero_or_lomo_fails():
    # Minimal mock shadow dataset with 0 multi-market fixtures -> Branch B Stick to ML
    rows = [
        {
            "candidate_id": "c1",
            "observed_at": NOW,
            "fixture_key": "the_odds_api:m1",
            "league_code": "E0",
            "home_team": "Home FC",
            "away_team": "Away FC",
            "kickoff_utc": NOW + timedelta(hours=24),
            "market": "ML",
            "selection": "HOME",
            "line": None,
            "line_key": "NONE",
            "provider": "the-odds-api",
            "sharp_fair_odds": 2.0,
            "sharp_prob": 0.5,
            "model_prob": 0.5,
            "model_prob_source": "archive_dc_elo",
            "best_soft_odds": 2.20,
            "soft_median_odds": 2.02,  # Stale outlier (> 2.02 * 1.05 = 2.121)
            "soft_book_count": 10,
            "ev_vs_sharp_pct": 10.0,
            "sharp_source": "pinnacle",
            "best_bookmaker": "unibet_nl",
            "lam_home": 1.5,
            "lam_away": 1.1,
        }
    ]
    report = run_audit(rows)
    assert report["auto_gate"]["decision"] == "BRANCH_B_STICK_TO_ML"
    assert report["auto_gate"]["clean_signals_strict_pinnacle"] == 0
