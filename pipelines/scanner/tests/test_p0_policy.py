from collections import Counter
from datetime import datetime, timedelta, timezone
import json

import pytest

from pipelines.scanner.run_7day_scan import MODEL_VERSION, LEAGUES, evaluate, prices_for_fixture, read_policy
from pipelines.scanner.seal import digest, insert_pick


@pytest.mark.parametrize("policy,expected", [("DISABLED", None), ("SHADOW", "SHADOW"),
                                             ("PILOT_WATCHLIST", "ACTIVE"), ("GO", "ACTIVE")])
def test_sharp_draw_respects_pocket_policy(policy, expected):
    boards = {("ML", None): {"pinnacle": [2.6, 2.75, 3.0], "22bet": [2.0, 3.2, 2.0]}}
    rows = prices_for_fixture(boards, None, "I1", "MID_SEASON", {("I1", "ML"): {"status": policy}}, {}, Counter())
    if expected is None:
        assert rows == []
    else:
        row, = rows
        assert (row["status"], row["published"], row["side"], row["risk_tier"]) == (
            expected, expected == "ACTIVE", "DRAW", "HIGH_VARIANCE"
        )


def test_odds_band_alignment_and_core_risk_tier():
    # 1.44 rejected; 1.45 accepted with CORE risk tier ([1.45, 4.50] matches backtest.py)
    pockets = {("I1", "ML"): {"status": "GO"}}
    rejected = prices_for_fixture(
        {("ML", None): {"pinnacle": [1.30, 5.50, 10.0], "22bet": [1.44, 5.0, 9.0]}},
        None, "I1", "MID_SEASON", pockets, {}, Counter(),
    )
    assert rejected == []

    accepted = prices_for_fixture(
        {("ML", None): {"pinnacle": [1.30, 5.50, 10.0], "22bet": [1.45, 5.0, 9.0]}},
        None, "I1", "MID_SEASON", pockets, {}, Counter(),
    )
    row, = accepted
    assert row["odds"] == 1.45 and row["risk_tier"] == "CORE" and row["status"] == "ACTIVE"
    assert row["ref_stake_u"] == 1.00


def test_real_disabled_pocket_is_skipped_before_pricing():
    pockets, weights = read_policy()
    metrics = Counter()
    assert prices_for_fixture({("OU", 2.25): {}}, None, "I1", "MID_SEASON", pockets, weights, metrics) == []
    assert metrics["disabled_pocket_skips"] == 1


@pytest.mark.parametrize("odds,selected", [(4.50, True), (4.51, False)])
def test_upper_live_odds_boundary(odds, selected):
    boards = {("ML", None): {"pinnacle": [1.85, 4.10, 4.00], "22bet": [1.60, odds, 2.50]}}
    rows = prices_for_fixture(boards, None, "I1", "MID_SEASON", {("I1", "ML"): {"status": "GO"}}, {}, Counter())
    assert bool(rows) == selected
    if selected:
        assert rows[0]["odds"] == odds and rows[0]["ref_stake_u"] == 0.50


@pytest.mark.parametrize("missing", ["model_version", "policy_version", "git_sha", "snapshot_hash",
                                      "risk_tier", "status", "ref_stake_u", "model_metadata"])
def test_insert_rejects_missing_seal_versions_before_sql(missing):
    row = {
        "model_version": "v1", "policy_version": "p1", "git_sha": "a" * 40,
        "snapshot_hash": "b" * 64, "risk_tier": "CORE", "status": "ACTIVE", "ref_stake_u": 1.0,
        "model_metadata": {"mu": 2.5, "home_elo": 1500, "away_elo": 1500, "rho": -0.02, "lam_3": 0.03},
    }
    del row[missing]
    with pytest.raises(ValueError, match="complete audit fields"):
        insert_pick(None, row)


@pytest.mark.parametrize(
    "code,expected,expected_policy_tier",
    [(c, "ACTIVE", "GO") for c in ("I1", "D1", "E0", "E1", "T1", "I2")]
    + [(c, "ACTIVE", "PILOT_WATCHLIST") for c in ("E2", "E3")]
    + [(c, "SHADOW", "SHADOW") for c in ("SC0", "G1")],
)
def test_versioned_seal_payload_and_explainability_metadata(monkeypatch, code, expected, expected_policy_tier):
    captured = {}

    class StubResult:
        def fetchone(self):
            return ("pick-uuid-1", "deadbeef" * 8)

    class StubConn:
        def execute(self, sql, params=None):
            text = " ".join(sql.split())
            if "FROM archive.matches_canonical" in text:
                return [
                    (code, f"team_{i % 6}", f"team_{(i + 1) % 6}", 2 if i % 2 == 0 else 1, 1,
                     f"Team {i % 6}", f"Team {(i + 1) % 6}", "2526", datetime(2026, 2, 1, tzinfo=timezone.utc).date() + timedelta(days=i))
                    for i in range(70)
                ]
            if "FROM archive.team_aliases" in text:
                return [(code, f"Team {i}", f"team_{i}") for i in range(6)]
            if "FROM public.salmo_picks_ledger" in text:
                return []
            if "insert into public.salmo_picks_ledger" in text.lower():
                captured["sql"] = sql
                captured["params"] = params
                return StubResult()
            raise AssertionError(f"Unexpected SQL: {sql}")

    kickoff = (datetime.now(timezone.utc) + timedelta(hours=4)).replace(microsecond=0)
    boards = [[{
        "fixtureId": "9001",
        "tournamentId": LEAGUES[code].tournament,
        "sportId": 10,
        "statusId": 0,
        "startTime": kickoff.isoformat().replace("+00:00", "Z"),
        "participant1Name": "Team 0",
        "participant2Name": "Team 1",
        "bookmakerOdds": {
            "pinnacle": {
                "bookmakerIsActive": True, "suspended": False,
                "markets": {"101": {"marketActive": True, "outcomes": {
                    "101": {"players": {"0": {"active": True, "price": 2.60, "changedAt": "2026-11-29T01:00:00Z"}}},
                    "102": {"players": {"0": {"active": True, "price": 2.75, "changedAt": "2026-11-29T01:00:00Z"}}},
                    "103": {"players": {"0": {"active": True, "price": 3.00, "changedAt": "2026-11-29T01:00:00Z"}}},
                }}},
            },
            "22bet": {
                "bookmakerIsActive": True, "suspended": False,
                "markets": {"101": {"marketActive": True, "outcomes": {
                    "101": {"players": {"0": {"active": True, "price": 2.00, "changedAt": "2026-11-29T01:00:00Z"}}},
                    "102": {"players": {"0": {"active": True, "price": 3.20, "changedAt": "2026-11-29T01:00:00Z"}}},
                    "103": {"players": {"0": {"active": True, "price": 2.00, "changedAt": "2026-11-29T01:00:00Z"}}},
                }}},
            },
        },
    }]]
    for book in boards[0][0]["bookmakerOdds"].values():
        for outcome in book["markets"]["101"]["outcomes"].values():
            outcome["players"]["0"]["changedAt"] = (kickoff - timedelta(hours=5)).isoformat()

    from pipelines.scanner import run_7day_scan as scan
    params_by_code = {
        "I1": (-0.03, 0.02),
        "I2": (-0.0867, 0.0055),
        "E2": (-0.0113, 0.0),
        "G1": (-0.0805, 0.0),
        "E3": (-0.0023, 0.0122),
        "SC0": (0.01, 0.05),
        **{c: (-0.05, 0.02) for c in ("D1", "E0", "E1", "T1")},
    }
    def fit(league, history):
        assert league == code and len(history) == 70
        return params_by_code[league]
    monkeypatch.setattr(scan, "fit_live_league_params", fit)
    res = evaluate(StubConn(), boards, [code], datetime.now(timezone.utc), datetime.now(timezone.utc) + timedelta(days=2), publish=True)

    if expected is None:
        assert res["inserted_count"] == res["preview_count"] == 0 and not captured
        # Simulate a pricing regression; the persistence boundary must still refuse B1.
        monkeypatch.setattr(scan, "prices_for_fixture", lambda *_: [{"market": "ML"}])
        assert evaluate(StubConn(), boards, [code], datetime.now(timezone.utc), kickoff + timedelta(days=1), True)["inserted_count"] == 0
        assert not captured
        return

    assert res["inserted_count"] == 1
    versions = res["versions"]
    assert versions["model_version"] == MODEL_VERSION
    assert versions["snapshot_hash"] == digest(json.dumps(boards, sort_keys=True, separators=(",", ":"), allow_nan=False))
    assert versions["policy_version"] == "2026-12-11-phase7d-e3-swap"
    assert len(versions["git_sha"]) in (40, 64)

    params = captured["params"]
    assert params["model_version"] == MODEL_VERSION == "live-dc-elo-bivariate-v1"
    assert "%(model_version)s" in captured["sql"]
    assert params["risk_tier"] == "HIGH_VARIANCE" and params["status"] == expected
    assert params["published"] == (expected == "ACTIVE")
    meta = params["model_metadata"].obj
    assert meta["model_source"] == "archive_elo"
    assert meta["policy_tier"] == expected_policy_tier
    assert params["ref_stake_u"] == 0.5
    assert (meta["rho"], meta["lam_3"]) == params_by_code[code]
    assert all(k in meta and meta[k] is not None for k in ("mu", "home_elo", "away_elo", "rho", "lam_3"))
    assert "sha256(convert_to(payload,'UTF8'))" in captured["sql"]