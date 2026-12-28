"""Unit tests for Phase 11K SHADOW-Only Multi-Market Signal Logger & Zero-Credit CLV Reporter."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from pipelines.scanner import fair_price_telemetry as telemetry
from pipelines.scanner import run_7day_scan as scanner
from pipelines.scanner import sharp_matrix_v2 as sm
from pipelines.scanner.bookmaker_offers import is_exchange
from scripts.research import settle_and_report_shadow_matrix as reporter


NOW = datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc)
KICKOFF = NOW + timedelta(hours=24)
ROOT = Path(__file__).resolve().parents[3]
MIGRATION = ROOT / "db/migrations/ledger/20261228000027_phase11k_shadow_matrix_signals.sql"


# ---------------------------------------------------------------------------
# 1. Exact 5-Outcome Settlement Across ALL Line Types (.0, .25, .5, .75)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "hg,ag,market,line,selection,odds,expected_status,expected_pnl",
    [
        # Integer .0 lines (AH -1.0, AH 0.0, AH +1.0, OU 2.0, OU 3.0)
        (3, 1, "AH", -1.0, "HOME", Decimal("2.10"), "WIN", Decimal("1.10")),
        (2, 1, "AH", -1.0, "HOME", Decimal("2.10"), "PUSH", Decimal("0")),
        (1, 1, "AH", -1.0, "HOME", Decimal("2.10"), "LOSS", Decimal("-1")),
        (1, 0, "AH", 0.0, "HOME", Decimal("1.90"), "WIN", Decimal("0.90")),
        (1, 1, "AH", 0.0, "HOME", Decimal("1.90"), "PUSH", Decimal("0")),
        (0, 1, "AH", 0.0, "HOME", Decimal("1.90"), "LOSS", Decimal("-1")),
        (2, 1, "OU", 2.0, "OVER", Decimal("1.60"), "WIN", Decimal("0.60")),
        (1, 1, "OU", 2.0, "OVER", Decimal("1.60"), "PUSH", Decimal("0")),
        (1, 0, "OU", 2.0, "OVER", Decimal("1.60"), "LOSS", Decimal("-1")),
        (1, 1, "OU", 3.0, "UNDER", Decimal("1.80"), "WIN", Decimal("0.80")),
        (2, 1, "OU", 3.0, "UNDER", Decimal("1.80"), "PUSH", Decimal("0")),
        (3, 1, "OU", 3.0, "UNDER", Decimal("1.80"), "LOSS", Decimal("-1")),
        # Quarter .25 lines (AH -0.25, AH +0.25, OU 2.25, OU 3.25)
        (2, 1, "AH", -0.25, "HOME", Decimal("2.00"), "WIN", Decimal("1.00")),
        (1, 1, "AH", -0.25, "HOME", Decimal("2.00"), "HALF_LOSS", Decimal("-0.5")),
        (0, 1, "AH", -0.25, "HOME", Decimal("2.00"), "LOSS", Decimal("-1")),
        (2, 1, "AH", 0.25, "HOME", Decimal("1.80"), "WIN", Decimal("0.80")),
        (1, 1, "AH", 0.25, "HOME", Decimal("1.80"), "HALF_WIN", Decimal("0.40")),
        (0, 1, "AH", 0.25, "HOME", Decimal("1.80"), "LOSS", Decimal("-1")),
        (2, 1, "OU", 2.25, "OVER", Decimal("1.90"), "WIN", Decimal("0.90")),
        (1, 1, "OU", 2.25, "OVER", Decimal("1.90"), "HALF_LOSS", Decimal("-0.5")),
        (1, 0, "OU", 2.25, "OVER", Decimal("1.90"), "LOSS", Decimal("-1")),
        (1, 1, "OU", 2.25, "UNDER", Decimal("2.00"), "HALF_WIN", Decimal("0.50")),
        (2, 1, "OU", 3.25, "UNDER", Decimal("1.80"), "HALF_WIN", Decimal("0.40")),
        (2, 2, "OU", 3.25, "UNDER", Decimal("1.80"), "LOSS", Decimal("-1")),
        # Half .5 lines (AH -0.5, AH +0.5, OU 2.5)
        (1, 0, "AH", -0.5, "HOME", Decimal("1.95"), "WIN", Decimal("0.95")),
        (0, 0, "AH", -0.5, "HOME", Decimal("1.95"), "LOSS", Decimal("-1")),
        (0, 0, "AH", 0.5, "AWAY", Decimal("1.85"), "WIN", Decimal("0.85")),
        (1, 0, "AH", 0.5, "AWAY", Decimal("1.85"), "LOSS", Decimal("-1")),
        (2, 1, "OU", 2.5, "OVER", Decimal("2.05"), "WIN", Decimal("1.05")),
        (1, 1, "OU", 2.5, "OVER", Decimal("2.05"), "LOSS", Decimal("-1")),
        # Quarter .75 lines (AH -0.75, AH +0.75, OU 2.75)
        (3, 1, "AH", -0.75, "HOME", Decimal("2.20"), "WIN", Decimal("1.20")),
        (2, 1, "AH", -0.75, "HOME", Decimal("2.20"), "HALF_WIN", Decimal("0.60")),
        (1, 1, "AH", -0.75, "HOME", Decimal("2.20"), "LOSS", Decimal("-1")),
        (1, 1, "AH", 0.75, "AWAY", Decimal("1.90"), "WIN", Decimal("0.90")),
        (2, 1, "AH", 0.75, "AWAY", Decimal("1.90"), "HALF_LOSS", Decimal("-0.5")),
        (3, 1, "AH", 0.75, "AWAY", Decimal("1.90"), "LOSS", Decimal("-1")),
        (3, 1, "OU", 2.75, "OVER", Decimal("2.10"), "WIN", Decimal("1.10")),
        (2, 1, "OU", 2.75, "OVER", Decimal("2.10"), "HALF_WIN", Decimal("0.55")),
        (1, 1, "OU", 2.75, "OVER", Decimal("2.10"), "LOSS", Decimal("-1")),
        (2, 1, "OU", 2.75, "UNDER", Decimal("1.85"), "HALF_LOSS", Decimal("-0.5")),
        (1, 1, "OU", 2.75, "UNDER", Decimal("1.85"), "WIN", Decimal("0.85")),
        # BTTS & extended alternate OU (> 4.5)
        (2, 1, "BTTS", None, "YES", Decimal("1.80"), "WIN", Decimal("0.80")),
        (2, 0, "BTTS", None, "NO", Decimal("2.20"), "WIN", Decimal("1.20")),
        (3, 2, "OU", 5.25, "UNDER", Decimal("1.70"), "HALF_WIN", Decimal("0.35")),
    ],
)
def test_exact_five_outcome_settlement_all_line_types(
    hg, ag, market, line, selection, odds, expected_status, expected_pnl
):
    res, unit_pnl = reporter.settle_signal_outcome(hg, ag, market, line, selection, odds)
    assert res == expected_status
    assert unit_pnl == expected_pnl


# ---------------------------------------------------------------------------
# 2. Track 1 (DIRECT_SHARP) & Track 2 (MATRIX_DERIVED, BTTS NO >= 5.0%)
# ---------------------------------------------------------------------------

def _build_fixture_fixture_boards(*, sharp_key: str = "pinnacle"):
    mat = sm.clamped_dixon_coles_matrix(1.55, 1.20, rho=sm.league_rho("E0"))
    ml_p = [sm.five_outcome_distribution(mat, "ML", None, s).fair_cover_prob for s in ("HOME", "DRAW", "AWAY")]
    ou25_p = sm.five_outcome_distribution(mat, "OU", 2.5, "OVER").fair_cover_prob
    ah0_dist = sm.five_outcome_distribution(mat, "AH", 0.0, "HOME")
    ah0_p = ah0_dist.fair_cover_prob
    ou325_dist = sm.five_outcome_distribution(mat, "OU", 3.25, "OVER")
    btts_yes_p = sm.five_outcome_distribution(mat, "BTTS", None, "YES").fair_cover_prob
    btts_no_p = 1.0 - btts_yes_p

    vig = 1.022
    boards = {
        ("ML", None): {
            sharp_key: [1.0 / (p * vig) for p in ml_p],
            "bet365": [0.97 / ml_p[0], 0.97 / ml_p[1], 0.97 / ml_p[2]],
        },
        ("OU", 2.5): {
            sharp_key: [1.0 / (ou25_p * vig), 1.0 / ((1.0 - ou25_p) * vig)],
            # Clean +2.6% DIRECT_SHARP EV on OVER 2.5
            "bet365": [1.026 / ou25_p, 0.95 / (1.0 - ou25_p)],
            "unibet": [1.00 / ou25_p, 0.95 / (1.0 - ou25_p)],
            "betano": [0.99 / ou25_p, 0.95 / (1.0 - ou25_p)],
        },
        ("AH", 0.0): {
            sharp_key: [1.0 / (ah0_p * vig), 1.0 / ((1.0 - ah0_p) * vig)],
            # Set soft odds so HOME naive EV is +2.3% (< 2% after push-adjustment R ~ 0.74 -> ~1.7%!)
            # and AWAY clears >= 2.0% true EV even after worst-case Power de-vig & R discount.
            "bet365": [1.023 / ah0_p, 1.045 / (1.0 - ah0_p)],
            "unibet": [1.00 / ah0_p, 1.02 / (1.0 - ah0_p)],
            "betano": [0.99 / ah0_p, 1.01 / (1.0 - ah0_p)],
        },
        # Alternate OU 3.25 NOT quoted by Pinnacle -> Track 2 MATRIX_DERIVED (>= 3.0% true EV)
        ("OU", 3.25): {
            "bet365": [(1.0 + 0.036 / ou325_dist.active_stake_r) / ou325_dist.fair_cover_prob, 0.94 / (1.0 - ou325_dist.fair_cover_prob)],
            "unibet": [1.01 / ou325_dist.fair_cover_prob, 0.94 / (1.0 - ou325_dist.fair_cover_prob)],
            "betano": [1.00 / ou325_dist.fair_cover_prob, 0.94 / (1.0 - ou325_dist.fair_cover_prob)],
        },
        ("BTTS", None): {
            "bet365": [1.032 / btts_yes_p, 1.0315 / btts_no_p],  # YES +3.2% (pass), NO +3.15% (REJECT < 5%)
            "unibet": [1.01 / btts_yes_p, 1.01 / btts_no_p],
            "betano": [1.00 / btts_yes_p, 1.00 / btts_no_p],
        },
    }
    return boards, mat, btts_yes_p, btts_no_p, ou25_p, ah0_dist


def test_direct_sharp_push_adjusted_ev_and_btts_no_5pct_gate():
    boards, _, btts_yes_p, btts_no_p, _, _ = _build_fixture_fixture_boards()
    pin_ts = NOW - timedelta(seconds=30)
    soft_ts = NOW - timedelta(seconds=90)
    qtimes = {
        key: {bk: [pin_ts if bk == "pinnacle" else soft_ts] * len(prices) for bk, prices in books.items()}
        for key, books in boards.items()
    }

    sigs = sm.build_phase11k_shadow_signals(
        boards,
        fixture_key="oddspapi:fx1",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
        quote_times=qtimes,
    )
    by_key = {(s["market"], s["selection"], s["line"], s["pricing_type"]): s for s in sigs}

    # Track 1 DIRECT_SHARP: OU 2.5 OVER passes (>= 2.0%), AH 0.0 AWAY passes (push-adjusted >= 2.0%)
    assert ("OU", "OVER", 2.5, "DIRECT_SHARP") in by_key
    assert ("AH", "AWAY", 0.0, "DIRECT_SHARP") in by_key
    # AH 0.0 HOME had naive EV +2.3%, but push-adjusted EV ~ +1.7% < 2.0% -> MUST be excluded!
    assert ("AH", "HOME", 0.0, "DIRECT_SHARP") not in by_key
    ah_away = by_key[("AH", "AWAY", 0.0, "DIRECT_SHARP")]
    assert 0.65 < ah_away["active_stake_r"] < 0.85
    assert ah_away["true_ev_pct"] == pytest.approx(ah_away["active_stake_r"] * ah_away["naive_ev_pct"], abs=1e-2)
    assert ah_away["experiment_rule_version"] == "phase11k_v1"

    # Track 2 MATRIX_DERIVED: Alt OU 3.25 OVER passes (>= 3.0%), BTTS YES passes (+3.2% >= 3.0%)
    assert ("OU", "OVER", 3.25, "MATRIX_DERIVED") in by_key
    assert ("BTTS", "YES", None, "MATRIX_DERIVED") in by_key
    # BTTS NO at +3.15% MUST be rejected (< 5.0%)
    assert ("BTTS", "NO", None, "MATRIX_DERIVED") not in by_key

    # Test MATRIX_DERIVED alt OU & BTTS YES boundary: +2.50% (> 2% direct floor, < 3% matrix floor) REJECTED
    ou325_dist = sm.five_outcome_distribution(
        sm.clamped_dixon_coles_matrix(1.55, 1.20, rho=sm.league_rho("E0")), "OU", 3.25, "OVER"
    )
    boards_edge = {k: dict(v) for k, v in boards.items()}
    boards_edge[("OU", 3.25)] = {
        "bet365": [(1.0 + 0.025 / ou325_dist.active_stake_r) / ou325_dist.fair_cover_prob, 0.94 / (1.0 - ou325_dist.fair_cover_prob)],
        "unibet": [1.01 / ou325_dist.fair_cover_prob, 0.94 / (1.0 - ou325_dist.fair_cover_prob)],
        "betano": [1.00 / ou325_dist.fair_cover_prob, 0.94 / (1.0 - ou325_dist.fair_cover_prob)],
    }
    boards_edge[("BTTS", None)] = {
        "bet365": [1.025 / btts_yes_p, 1.049 / btts_no_p],
        "unibet": [1.01 / btts_yes_p, 1.01 / btts_no_p],
        "betano": [1.00 / btts_yes_p, 1.00 / btts_no_p],
    }
    sigs_below = sm.build_phase11k_shadow_signals(
        boards_edge,
        fixture_key="oddspapi:fx1_below",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
        quote_times=qtimes,
    )
    assert not any(s["market"] == "OU" and s["line"] == 3.25 for s in sigs_below)
    assert not any(s["market"] == "BTTS" for s in sigs_below)

    # Test BTTS NO at +4.90% -> still REJECTED; BTTS YES at +3.05% -> ACCEPTED
    boards[("BTTS", None)]["bet365"] = [1.0305 / btts_yes_p, 1.049 / btts_no_p]
    sigs_49 = sm.build_phase11k_shadow_signals(
        boards,
        fixture_key="oddspapi:fx1",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
        quote_times=qtimes,
    )
    assert any(s["market"] == "BTTS" and s["selection"] == "YES" and s["pricing_type"] == "MATRIX_DERIVED" for s in sigs_49)
    assert not any(s["market"] == "BTTS" and s["selection"] == "NO" for s in sigs_49)

    # Verify exact rounded EV boundaries against DB CHECK constraints ([2.0, 15.0] DIRECT, [3.0, 15.0] OU alt/BTTS YES, [5.0, 15.0] BTTS NO)
    ou25_pin = boards[("OU", 2.5)]["pinnacle"]
    ou25_worst_p, _ = sm.worst_case_devig_prob("OU", ou25_pin, 0)
    # 1.99994% -> rounds to 1.9999 (< 2.0) rejected; 1.99996% -> rounds to 2.0000 (>= 2.0) accepted
    # 15.00004% -> rounds to 15.0000 (<= 15.0) accepted; 15.00006% -> rounds to 15.0001 (> 15.0) rejected
    for ev_target, expect_keep in ((1.99994, False), (1.99996, True), (15.00004, True), (15.00006, False)):
        b_round = {k: dict(v) for k, v in boards.items()}
        b_round[("OU", 2.5)] = {
            "pinnacle": ou25_pin,
            "bet365": [(1.0 + ev_target / 100.0) / ou25_worst_p, 0.94 / (1.0 - ou25_worst_p)],
        }
        sigs_r = sm.build_phase11k_shadow_signals(
            b_round,
            fixture_key=f"oddspapi:round_{ev_target}",
            league_code="E0",
            home_team="Home FC",
            away_team="Away FC",
            kickoff_utc=KICKOFF,
            observed_at=NOW,
            provider="oddspapi",
            quote_times=qtimes,
        )
        matched = [s for s in sigs_r if s["market"] == "OU" and s["line"] == 2.5 and s["selection"] == "OVER"]
        assert bool(matched) is expect_keep
        if expect_keep:
            assert 2.0 <= matched[0]["true_ev_pct"] <= 15.0

    # Test BTTS NO at +5.10% -> ACCEPTED
    boards[("BTTS", None)]["bet365"] = [0.95 / btts_yes_p, 1.051 / btts_no_p]
    sigs_51 = sm.build_phase11k_shadow_signals(
        boards,
        fixture_key="oddspapi:fx1",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
        quote_times=qtimes,
    )
    btts_no = next(s for s in sigs_51 if s["market"] == "BTTS" and s["selection"] == "NO")
    assert btts_no["pricing_type"] == "MATRIX_DERIVED"
    assert btts_no["true_ev_pct"] >= 5.0
    assert btts_no["pinnacle_quote_at"] == pin_ts
    assert btts_no["soft_quote_at"] == soft_ts
    assert btts_no["quote_ts_source"] == "provider_bookmaker_changed_at"


# ---------------------------------------------------------------------------
# 3. Outlier Flagging (> 1.05x Median Kept!) & Dual Timestamps
# ---------------------------------------------------------------------------

def test_outlier_gt_105x_median_is_flagged_not_dropped_with_dual_timestamps():
    boards, _, _, _, ou25_p, _ = _build_fixture_fixture_boards()
    # Set bet365 to +8.0% above fair while median is -2.0% below fair -> > 1.10x median (outlier!)
    boards[("OU", 2.5)]["bet365"] = [1.08 / ou25_p, 0.94 / (1.0 - ou25_p)]
    boards[("OU", 2.5)]["unibet"] = [0.98 / ou25_p, 0.94 / (1.0 - ou25_p)]
    boards[("OU", 2.5)]["betano"] = [0.97 / ou25_p, 0.94 / (1.0 - ou25_p)]

    pin_ts = NOW - timedelta(seconds=20)
    soft_ts = NOW - timedelta(minutes=18)
    qtimes = {
        ("OU", 2.5): {
            "pinnacle": [pin_ts, pin_ts],
            "bet365": [soft_ts, soft_ts],
            "unibet": [pin_ts, pin_ts],
            "betano": [pin_ts, pin_ts],
        },
        ("ML", None): {"pinnacle": [pin_ts, pin_ts, pin_ts]},
        ("AH", 0.0): {"pinnacle": [pin_ts, pin_ts]},
    }

    sigs = sm.build_phase11k_shadow_signals(
        boards,
        fixture_key="oddspapi:outlier",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
        quote_times=qtimes,
    )
    ou_sig = next(s for s in sigs if s["market"] == "OU" and s["line"] == 2.5 and s["selection"] == "OVER")
    assert ou_sig["pricing_type"] == "DIRECT_SHARP"
    assert ou_sig["is_outlier"] is True
    assert ou_sig["median_premium_pct"] > 5.0
    assert ou_sig["pinnacle_quote_at"] == pin_ts
    assert ou_sig["soft_quote_at"] == soft_ts
    assert ou_sig["quote_ts_source"] == "provider_bookmaker_changed_at"

    # When quote_times is absent, timestamps MUST stay None (never fabricated!)
    sigs_no_ts = sm.build_phase11k_shadow_signals(
        boards,
        fixture_key="oddspapi:nots",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
        quote_times=None,
    )
    ou_nots = next(s for s in sigs_no_ts if s["market"] == "OU" and s["line"] == 2.5 and s["selection"] == "OVER")
    assert ou_nots["pinnacle_quote_at"] is None
    assert ou_nots["soft_quote_at"] is None
    assert ou_nots["quote_ts_source"] == "unavailable"


# ---------------------------------------------------------------------------
# 4. Exchange & pinnacle+30 Blocking
# ---------------------------------------------------------------------------

def test_exchanges_and_pinnacle_plus_30_remain_strictly_blocked():
    # pinnacle+30 must yield ZERO signals
    boards_p30, _, _, _, _, _ = _build_fixture_fixture_boards(sharp_key="pinnacle+30")
    sigs_p30 = sm.build_phase11k_shadow_signals(
        boards_p30,
        fixture_key="oddspapi:p30",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
    )
    assert sigs_p30 == []

    # Canonical is_exchange() keys and defensive exchange-only prefixes MUST all be blocked;
    # retail Betfair sportsbook keys (betfair_sb_uk, betfair_sb) MUST stay allowed.
    for ex_key in ("matchbook", "betfair", "betfair-ex", "betfair_ex_eu", "betfair_ex_uk", "betfair_ex_au", "betfair_ex_it", "betfair_exchange", "betfair-exchange", "betdaq", "smarkets"):
        assert sm.is_blocked_exchange(ex_key) is True
    for canonical_ex in ("matchbook", "betfair", "betfair-ex", "betfair_ex_eu", "betfair_ex_uk", "betfair_ex_au", "betdaq", "smarkets"):
        assert is_exchange(canonical_ex) is True
    assert sm.is_blocked_exchange("orbitx") is True
    for retail_key in ("bet365", "betfair_sb_uk", "betfair_sb"):
        assert is_exchange(retail_key) is False
        assert sm.is_blocked_exchange(retail_key) is False

    # Exchanges only on OU 2.5 must be ignored completely
    boards_pin, _, _, _, ou25_p, _ = _build_fixture_fixture_boards(sharp_key="pinnacle")
    boards_pin[("OU", 2.5)] = {
        "pinnacle": boards_pin[("OU", 2.5)]["pinnacle"],
        "matchbook": [1.09 / ou25_p, 0.95 / (1.0 - ou25_p)],
        "betfair_ex_eu": [1.10 / ou25_p, 0.95 / (1.0 - ou25_p)],
        "smarkets": [1.08 / ou25_p, 0.95 / (1.0 - ou25_p)],
        "betdaq": [1.08 / ou25_p, 0.95 / (1.0 - ou25_p)],
        "orbitx": [1.08 / ou25_p, 0.95 / (1.0 - ou25_p)],
    }
    sigs_ex = sm.build_phase11k_shadow_signals(
        boards_pin,
        fixture_key="oddspapi:ex",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
    )
    assert not any(s["market"] == "OU" and s["line"] == 2.5 for s in sigs_ex)


# ---------------------------------------------------------------------------
# 5. Non-Blocking Batch Insert & Zero Touch to salmo_picks_ledger
# ---------------------------------------------------------------------------

def test_batch_insert_non_blocking_isolation_and_migration_hygiene(monkeypatch, caplog):
    class RecordingConn:
        def __init__(self, fail_matrix=False):
            self.calls = []
            self.fail_matrix = fail_matrix
            self.aborted = False

        def execute(self, sql, params=None):
            self.calls.append((sql, params))
            if sql.startswith("ROLLBACK TO SAVEPOINT"):
                self.aborted = False
                return self
            if self.aborted:
                raise RuntimeError("transaction aborted")
            if self.fail_matrix and sql.startswith("INSERT INTO public.salmo_shadow_matrix_signals"):
                self.aborted = True
                raise RuntimeError("simulated shadow matrix db failure")
            return self

    boards, _, _, _, _, _ = _build_fixture_fixture_boards()
    base_sig = sm.build_phase11k_shadow_signals(
        boards,
        fixture_key="oddspapi:fx0",
        league_code="E0",
        home_team="Home FC",
        away_team="Away FC",
        kickoff_utc=KICKOFF,
        observed_at=NOW,
        provider="oddspapi",
    )[0]
    many = [dict(base_sig, fixture_key=f"oddspapi:fx{i}") for i in range(80)]

    # 80 rows -> 1 single chunk (SAVEPOINT + 1 batched INSERT + RELEASE = 3 calls)
    conn_ok = RecordingConn()
    telemetry.write_matrix_signals(conn_ok, many)
    assert len(conn_ok.calls) == 3
    sql, params = conn_ok.calls[1]
    assert sql.startswith("INSERT INTO public.salmo_shadow_matrix_signals")
    assert "ON CONFLICT (fixture_key, market, selection, line_key, pricing_type, provider, observed_at) DO NOTHING" in sql
    assert len(params) == 80 * len(base_sig)

    # Savepoint failure rolls back cleanly without aborting outer transaction or leaking message
    conn_fail = RecordingConn(fail_matrix=True)
    telemetry.write_matrix_signals(conn_fail, many[:5])
    sqls = [s for s, _ in conn_fail.calls]
    assert "ROLLBACK TO SAVEPOINT sp_phase11_telemetry" in sqls
    assert not conn_fail.aborted
    assert "simulated shadow matrix db failure" not in caplog.text

    # Crash inside build_matrix_signals during run_7day_scan.evaluate NEVER breaks public ML seal
    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return NOW if tz is None else NOW.astimezone(tz)

    monkeypatch.setattr(scanner, "datetime", _FrozenDatetime)
    monkeypatch.setattr(scanner, "build_matrix_signals", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
    monkeypatch.setattr(scanner, "archive_anchor", lambda *args: (None, "MID_SEASON"))
    monkeypatch.setattr(scanner, "fit_live_league_params", lambda *args: (-0.05, 0.0))
    sealed = []
    monkeypatch.setattr(scanner, "insert_pick", lambda conn, row: (sealed.append(row) or ("pick-id", "a" * 64)))

    class StubScanConn:
        def execute(self, sql, params=None):
            return []

    ko = NOW + timedelta(hours=6)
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
        "fixtureId": 1111,
        "tournamentId": scanner.LEAGUES["E0"].tournament,
        "participant1Name": "Home FC",
        "participant2Name": "Away FC",
        "sportId": 10,
        "statusId": 0,
        "startTime": ko.isoformat(),
        "bookmakerOdds": {
            "pinnacle": mk_board(2.05, 3.50, 4.00),
            "bet365": mk_board(2.16, 3.25, 3.80),
        },
    }
    res = scanner.evaluate(
        StubScanConn(), [[fixture]], ["E0"], NOW, ko + timedelta(hours=2),
        publish=True, data_provider="oddspapi", scan_mode="full",
    )
    assert res["inserted_count"] == 1
    assert sealed[0]["market"] == "ML"

    # SQL migration hygiene & strict ledger isolation
    raw = MIGRATION.read_bytes()
    assert b"\r" not in raw and not raw.startswith(b"\xef\xbb\xbf")
    sql_body = "\n".join(line for line in raw.decode("utf-8").splitlines() if not line.lstrip().startswith("--"))
    assert "CREATE TABLE IF NOT EXISTS public.salmo_shadow_matrix_signals" in sql_body
    assert "ENABLE ROW LEVEL SECURITY" in sql_body
    assert "REVOKE ALL ON public.salmo_shadow_matrix_signals FROM PUBLIC, anon, authenticated, service_role" in sql_body
    for forbidden in ("salmo_picks_ledger", "salmo_pick_clv_evidence", "salmo_tennis_picks_ledger"):
        assert forbidden not in sql_body


# ---------------------------------------------------------------------------
# 6. Zero-Credit Closing Extraction & CLV Report (market x pricing_type x is_outlier)
# ---------------------------------------------------------------------------

def test_historical_odds_close_strict_pinnacle_and_clv_report_partitioning():
    # Historical odds: strict pinnacle works for AH/OU/BTTS; pinnacle+30-only returns None
    t_close = (KICKOFF - timedelta(minutes=3)).isoformat()
    t_post = (KICKOFF + timedelta(minutes=5)).isoformat()
    hist = {
        "bookmakers": {
            "pinnacle": {
                "markets": {
                    # OU 2.5 = marketId 1010 (outcomes 1010, 1011)
                    "1010": {
                        "outcomes": {
                            "1010": {"players": {"0": [
                                {"active": True, "createdAt": t_close, "price": 1.95},
                                {"active": True, "createdAt": t_post, "price": 1.20},
                            ]}},
                            "1011": {"players": {"0": [
                                {"active": True, "createdAt": t_close, "price": 1.95},
                            ]}},
                        }
                    },
                    # BTTS = marketId 104 (outcomes 104, 105)
                    "104": {
                        "outcomes": {
                            "104": {"players": {"0": [{"active": True, "createdAt": t_close, "price": 1.80}]}},
                            "105": {"players": {"0": [{"active": True, "createdAt": t_close, "price": 2.10}]}},
                        }
                    },
                }
            }
        }
    }
    fair_ou, ts_ou = reporter.extract_strict_pinnacle_close_from_historical(hist, "OU", 2.5, "OVER", KICKOFF)
    assert fair_ou == pytest.approx(2.0, abs=1e-4)
    assert ts_ou == datetime.fromisoformat(t_close)

    fair_btts, _ = reporter.extract_strict_pinnacle_close_from_historical(hist, "BTTS", None, "YES", KICKOFF)
    assert fair_btts is not None and 1.70 < fair_btts < 1.95

    hist_p30 = {"bookmakers": {"pinnacle+30": hist["bookmakers"]["pinnacle"]}}
    assert reporter.extract_strict_pinnacle_close_from_historical(hist_p30, "OU", 2.5, "OVER", KICKOFF) == (None, None)

    # Push-adjusted vs naive CLV
    clv_adj, clv_naive = reporter.compute_clv_metrics(2.10, 2.00, active_stake_r=0.75)
    assert clv_naive == pytest.approx(5.0, abs=1e-4)
    assert clv_adj == pytest.approx(3.75, abs=1e-4)

    # CLV report splits cleanly by market x pricing_type x is_outlier & enforces n >= 100
    rows = []
    # Group 1: AH | DIRECT_SHARP | outlier=false -> 105 signals (READY, positive CI -> PROMOTE_CANDIDATE)
    for i in range(105):
        rows.append({
            "observed_at": NOW + timedelta(minutes=i),
            "fixture_key": f"oddspapi:ah_{i}",
            "market": "AH",
            "pricing_type": "DIRECT_SHARP",
            "is_outlier": False,
            "experiment_rule_version": "phase11k_v1",
            "clv_pct": 2.5 + (i % 3) * 0.2,
            "naive_clv_pct": 3.0,
            "settled_result": "WIN" if i % 2 == 0 else "LOSS",
            "pnl_units": 1.05 if i % 2 == 0 else -1.0,
        })
    # Group 2: AH | DIRECT_SHARP | outlier=true -> 25 signals (< 100 -> BUILDING_SAMPLE)
    for i in range(25):
        rows.append({
            "observed_at": NOW + timedelta(minutes=i),
            "fixture_key": f"oddspapi:ah_out_{i}",
            "market": "AH",
            "pricing_type": "DIRECT_SHARP",
            "is_outlier": True,
            "experiment_rule_version": "phase11k_v1",
            "clv_pct": -1.5,
            "naive_clv_pct": -1.5,
            "settled_result": "LOSS",
            "pnl_units": -1.0,
        })
    # Group 3: BTTS | MATRIX_DERIVED | outlier=false -> 10 signals (< 100 -> BUILDING_SAMPLE)
    for i in range(10):
        rows.append({
            "observed_at": NOW + timedelta(minutes=i),
            "fixture_key": f"oddspapi:btts_{i}",
            "market": "BTTS",
            "pricing_type": "MATRIX_DERIVED",
            "is_outlier": False,
            "experiment_rule_version": "phase11k_v1",
            "clv_pct": 1.8,
            "naive_clv_pct": 1.8,
            "settled_result": "WIN",
            "pnl_units": 0.90,
        })
    # Row with a different experiment_rule_version MUST be ignored
    rows.append({
        "observed_at": NOW,
        "fixture_key": "oddspapi:old",
        "market": "OU",
        "pricing_type": "DIRECT_SHARP",
        "is_outlier": False,
        "experiment_rule_version": "legacy_v0",
        "clv_pct": 50.0,
        "naive_clv_pct": 50.0,
        "settled_result": "WIN",
        "pnl_units": 5.0,
    })

    report = reporter.build_clv_report(rows, activation_utc=NOW, resamples=200)
    assert report["experiment_rule_version"] == "phase11k_v1"
    assert report["total_signals_matched"] == 140
    cells = report["by_market_x_pricing_type_x_outlier"]
    assert set(cells) == {
        "AH|DIRECT_SHARP|outlier=false",
        "AH|DIRECT_SHARP|outlier=true",
        "BTTS|MATRIX_DERIVED|outlier=false",
    }
    g_ready = cells["AH|DIRECT_SHARP|outlier=false"]
    assert g_ready["sample_status"] == "READY"
    assert g_ready["unique_fixtures"] == 105
    assert g_ready["unique_fixtures_settled"] == 105
    assert g_ready["unique_fixtures_with_clv"] == 105
    assert g_ready["promotion_verdict"] == "PROMOTE_CANDIDATE"
    assert g_ready["clv_ci95_low"] > 0.0

    g_out = cells["AH|DIRECT_SHARP|outlier=true"]
    assert g_out["sample_status"] == "BUILDING_SAMPLE"
    assert g_out["samples_remaining"] == 75
    assert g_out["promotion_verdict"] == "NOT_READY_SAMPLE_LT_100"

    g_btts = cells["BTTS|MATRIX_DERIVED|outlier=false"]
    assert g_btts["sample_status"] == "BUILDING_SAMPLE"
    assert g_btts["samples_remaining"] == 90
    assert g_btts["promotion_verdict"] == "NOT_READY_SAMPLE_LT_100"
