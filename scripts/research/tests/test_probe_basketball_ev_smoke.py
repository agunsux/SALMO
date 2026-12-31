"""Offline unit tests for Phase 13A (Stage 1) Basketball Smoke Probe (0 network calls)."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest

from pipelines.tennis.pricing import power_devig as tennis_power_devig
from scripts.research import probe_basketball_ev_smoke as probe


class _FakeResp:
    def __init__(self, status_code: int, payload, headers=None, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        self.text = text

    def json(self):
        return self._payload


def test_power_devig_two_way_parity_and_sum_to_one():
    for oa, ob in ((1.95, 1.95), (1.50, 2.75), (1.20, 4.90), (2.35, 1.66)):
        p_a, p_b = probe.power_devig(oa, ob)
        t_a, t_b = tennis_power_devig(oa, ob)
        assert p_a + p_b == pytest.approx(1.0, abs=1e-12)
        assert p_a == pytest.approx(t_a, abs=1e-12)
        assert p_b == pytest.approx(t_b, abs=1e-12)

    for bad in (0.5, 1.0, -2.0, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            probe.power_devig(bad, 2.0)


def test_spreads_exact_point_matching_blocks_mismatched_lines():
    events = [{
        "id": "nba-sp-1",
        "home_team": "Boston Celtics",
        "away_team": "Los Angeles Lakers",
        "bookmakers": [
            {
                "key": "pinnacle",
                "markets": [{
                    "key": "spreads",
                    "outcomes": [
                        {"name": "Boston Celtics", "point": -4.5, "price": 1.95},
                        {"name": "Los Angeles Lakers", "point": 4.5, "price": 1.95},
                    ],
                }],
            },
            # Wrong line (-5.0 / +5.0) with massive odds must NEVER match Pinnacle -4.5 / +4.5
            {
                "key": "draftkings",
                "markets": [{
                    "key": "spreads",
                    "outcomes": [
                        {"name": "Boston Celtics", "point": -5.0, "price": 2.80},
                        {"name": "Los Angeles Lakers", "point": 5.0, "price": 2.80},
                    ],
                }],
            },
            {
                "key": "fanduel",
                "markets": [{
                    "key": "spreads",
                    "outcomes": [
                        {"name": "Boston Celtics", "point": -4.0, "price": 2.60},
                        {"name": "Los Angeles Lakers", "point": 4.0, "price": 2.60},
                    ],
                }],
            },
        ],
    }]
    res = probe.analyze_sport_events("basketball_nba", events)
    sp = res["markets"]["spreads"]
    assert sp["events_with_pinnacle"] == 1
    assert sp["raw_ev_candidates"] == 0
    assert sp["clean_ev_candidates"] == 0
    assert sp["events_with_ge3_soft"] == 0


def test_ev_bounds_exchange_blocklist_and_stale_outlier_detection():
    p_home, p_away = probe.power_devig(2.00, 2.00)
    assert p_home == pytest.approx(0.5)

    # 1. EV +1.8% (< 2.5%) ignored
    assert probe._evaluate_side_quotes(
        event_id="e1", match_label="A vs B", market="h2h", selection="A", point=None,
        p_sharp=p_home, soft_quotes=[("draftkings", 2.036), ("fanduel", 2.00)],
    ) is None

    # 2. EV +4.5% across 3 aligned soft books -> CLEAN_CANDIDATE
    clean = probe._evaluate_side_quotes(
        event_id="e2", match_label="A vs B", market="h2h", selection="A", point=None,
        p_sharp=p_home, soft_quotes=[("draftkings", 2.09), ("fanduel", 2.04), ("bet365", 2.02)],
    )
    assert clean is not None and clean["flag"] == "CLEAN_CANDIDATE"
    assert clean["best_soft_book"] == "draftkings"
    assert clean["ev_pct"] == pytest.approx(4.5, abs=1e-3)

    # 3. EV +15.0% (> 12.0%) -> REJECT_OUTLIER_EV_GT_12
    high = probe._evaluate_side_quotes(
        event_id="e3", match_label="A vs B", market="h2h", selection="A", point=None,
        p_sharp=p_home, soft_quotes=[("draftkings", 2.30), ("fanduel", 2.20), ("bet365", 2.18)],
    )
    assert high is not None and high["flag"] == "REJECT_OUTLIER_EV_GT_12"

    # 4. Isolated single soft book -> FLAG_STALE_OUTLIER
    isolated = probe._evaluate_side_quotes(
        event_id="e4", match_label="A vs B", market="h2h", selection="A", point=None,
        p_sharp=p_home, soft_quotes=[("onexbet", 2.10)],
    )
    assert isolated is not None and isolated["flag"] == "FLAG_STALE_OUTLIER"
    assert isolated["reason"] == "ISOLATED_SINGLE_SOFT_BOOK"

    # 5. Best soft > +8% above median of >= 3 soft books -> FLAG_STALE_OUTLIER
    stale = probe._evaluate_side_quotes(
        event_id="e5", match_label="A vs B", market="h2h", selection="A", point=None,
        p_sharp=p_home, soft_quotes=[("onexbet", 2.22), ("bet365", 2.00), ("unibet_eu", 1.98)],
    )
    assert stale is not None and stale["flag"] == "FLAG_STALE_OUTLIER"
    assert stale["reason"] == "BEST_EXCEEDS_SOFT_MEDIAN_GT_8PCT"

    # 6. Blocked exchanges (betfair_ex_eu, matchbook, smarkets, betdaq) excluded from best_soft
    ev_ex = [{
        "id": "e-ex",
        "home_team": "Home",
        "away_team": "Away",
        "bookmakers": [
            {"key": "pinnacle", "markets": [{"key": "h2h", "outcomes": [{"name": "Home", "price": 2.00}, {"name": "Away", "price": 2.00}]}]},
            {"key": "betfair_ex_eu", "markets": [{"key": "h2h", "outcomes": [{"name": "Home", "price": 2.15}, {"name": "Away", "price": 2.15}]}]},
            {"key": "matchbook", "markets": [{"key": "h2h", "outcomes": [{"name": "Home", "price": 2.18}, {"name": "Away", "price": 2.18}]}]},
            {"key": "smarkets", "markets": [{"key": "h2h", "outcomes": [{"name": "Home", "price": 2.14}, {"name": "Away", "price": 2.14}]}]},
            {"key": "betdaq", "markets": [{"key": "h2h", "outcomes": [{"name": "Home", "price": 2.12}, {"name": "Away", "price": 2.12}]}]},
            {"key": "draftkings", "markets": [{"key": "h2h", "outcomes": [{"name": "Home", "price": 1.98}, {"name": "Away", "price": 1.98}]}]},
        ],
    }]
    res_ex = probe.analyze_sport_events("basketball_nba", ev_ex)
    assert res_ex["markets"]["h2h"]["raw_ev_candidates"] == 0
    assert res_ex["markets"]["h2h"]["clean_ev_candidates"] == 0


def test_hard_credit_cap_and_remaining_below_100_stops_execution(tmp_path):
    active_sports = [{"key": sk, "active": True} for sk in probe.TARGET_SPORTS]

    # Case A: x-requests-remaining == 99 after /sports -> 0 /odds calls
    calls_a: list[str] = []

    def fake_get_99(url, params=None, **_):
        calls_a.append(url)
        return _FakeResp(200, active_sports, headers={"x-requests-last": "0", "x-requests-remaining": "99"})

    res_a = probe.run_live_probe(api_key="mock", raw_out_dir=tmp_path / "a", http_get=fake_get_99)
    assert len(calls_a) == 1
    assert res_a["credits_spent"] == 0
    assert res_a["stopped_reason"] == "REMAINING_BELOW_100"
    assert res_a["oddspapi_requests"] == 0

    # Case B: remaining drops to 98 after 1st league -> stops before 2nd league
    calls_b: list[str] = []

    def fake_get_drop(url, params=None, **_):
        calls_b.append(url)
        if url.endswith("/sports"):
            return _FakeResp(200, active_sports, headers={"x-requests-last": "0", "x-requests-remaining": "100"})
        return _FakeResp(200, [], headers={"x-requests-last": "2", "x-requests-remaining": "98"})

    res_b = probe.run_live_probe(api_key="mock", raw_out_dir=tmp_path / "b", http_get=fake_get_drop)
    assert len(calls_b) == 2
    assert res_b["credits_spent"] == 2
    assert res_b["stopped_reason"] == "REMAINING_BELOW_100"

    # Case C: regions=eu,us (4 cr/league) under HARD_CREDIT_CAP=6 -> executes 1 league only (4 cr), stops before 2nd
    calls_c: list[str] = []

    def fake_get_regions(url, params=None, **_):
        calls_c.append(url)
        if url.endswith("/sports"):
            return _FakeResp(200, active_sports, headers={"x-requests-last": "0", "x-requests-remaining": "400"})
        return _FakeResp(200, [], headers={"x-requests-last": "4", "x-requests-remaining": "396"})

    res_c = probe.run_live_probe(
        api_key="mock", bookmakers=None, regions=("eu", "us"),
        raw_out_dir=tmp_path / "c", http_get=fake_get_regions,
    )
    assert len(calls_c) == 2
    assert res_c["credits_spent"] == 4
    assert res_c["stopped_reason"] == "HARD_CREDIT_CAP_REACHED"

    # Case D: default 10-bookmaker pack runs all 3 leagues at 2 cr each = exact 6 credits total
    calls_d: list[str] = []

    def fake_get_ok(url, params=None, **_):
        calls_d.append(url)
        if url.endswith("/sports"):
            return _FakeResp(200, active_sports, headers={"x-requests-last": "0", "x-requests-remaining": "400"})
        return _FakeResp(200, [], headers={"x-requests-last": "2", "x-requests-remaining": str(400 - 2 * (len(calls_d) - 1))})

    res_d = probe.run_live_probe(api_key="mock", raw_out_dir=tmp_path / "d", http_get=fake_get_ok)
    assert len(calls_d) == 4
    assert res_d["credits_spent"] == 6
    assert res_d["oddspapi_requests"] == 0
    assert res_d["stopped_reason"] is None


def test_no_pinnacle_event_rejected_and_coverage_reported_honestly():
    events = [
        {
            "id": "e1-pin",
            "home_team": "A",
            "away_team": "B",
            "bookmakers": [
                {"key": "pinnacle", "markets": [{"key": "h2h", "outcomes": [{"name": "A", "price": 1.90}, {"name": "B", "price": 2.00}]}]},
            ],
        },
        {
            "id": "e2-nopin",
            "home_team": "C",
            "away_team": "D",
            "bookmakers": [
                {"key": "draftkings", "markets": [{"key": "h2h", "outcomes": [{"name": "C", "price": 2.50}, {"name": "D", "price": 1.60}]}]},
            ],
        },
    ]
    res = probe.analyze_sport_events("basketball_euroleague", events)
    assert res["markets"]["h2h"]["total_events"] == 2
    assert res["markets"]["h2h"]["events_with_pinnacle"] == 1
    assert res["markets"]["h2h"]["pinnacle_coverage_pct"] == pytest.approx(50.0)
    assert res["markets"]["h2h"]["clean_ev_candidates"] == 0


def test_dry_run_exits_zero_with_zero_network_and_clean_lf_report(tmp_path):
    # Ensure zero DB / OddsPapi / scanner imports via AST
    src = Path(probe.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                assert not a.name.startswith(("psycopg", "pipelines"))
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(("psycopg", "pipelines"))
    assert "oddspapi.io" not in src.lower()

    report_path = tmp_path / "BASKETBALL_SMOKE_PROBE_202701.md"
    raw_dir = tmp_path / "raw"
    code = probe.main(["--dry-run", "--raw-out-dir", str(raw_dir), "--report-path", str(report_path)])
    assert code == 0

    raw_bytes = report_path.read_bytes()
    assert not raw_bytes.startswith(b"\xef\xbb\xbf")
    assert b"\r" not in raw_bytes
    text = raw_bytes.decode("utf-8")
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "SYNTHETIC MOCK DATA ONLY" in text
    assert "PENDING_LIVE_PROBE" in text
    assert ("shi" + "nerva") not in text.lower()
    assert ("[" + "cite:") not in text
