import json
from contextlib import nullcontext
from unittest.mock import Mock
from uuid import uuid4

import pytest

from pipelines.scanner import probe_oddspapi as odds


@pytest.fixture
def probe_setup(monkeypatch, tmp_path):
    cache = tmp_path / "tournaments.json"
    monkeypatch.setattr(odds, "TOURNAMENTS_CACHE_PATH", cache)
    monkeypatch.setattr(odds, "odds_key", lambda: "mock-key")
    monkeypatch.setattr(odds, "odds_papi_quota_alert", Mock())
    conn = Mock()
    conn.transaction.return_value = nullcontext()
    account = {
        "subscriptions": [{"is_active": True, "request_count": 0, "request_limit": 250,
                           "bookmakers": {"pinnacle": True, "22bet": True}}],
    }

    def mock_request(_conn, provider, endpoint, *_args):
        assert (provider, endpoint) == ("oddspapi", "/account"), "Scan must not fetch /tournaments"
        return account, "quota-row"

    request = Mock(side_effect=mock_request)
    monkeypatch.setattr(odds, "request", request)
    return conn, cache, request, account


@pytest.mark.parametrize("content,reason", [
    (None, "missing"), ("[]", "empty"), ("null", "invalid"),
    ("{}", "invalid"), ("{broken", "invalid"),
    ('[{"tournamentId": "not-an-id"}]', "invalid"),
])
def test_scan_uses_built_in_tournaments_without_fetching_metadata(probe_setup, caplog, content, reason):
    conn, cache, request, _ = probe_setup
    if content is not None:
        cache.write_text(content, encoding="utf-8")

    info = odds.probe(conn, uuid4(), ensure_tournament_cache=False)

    assert request.call_count == 1
    assert not info["tournaments_fetched_now"]
    assert info["roster"]["all_scan_slugs"] == ["pinnacle", "22bet"]
    assert info["tournaments_registry"] == {
        code: {"tournament_id": league.tournament, "name": league.name, "verified_in_cache": False}
        for code, league in odds.LEAGUES.items()
    }
    assert f"OddsPapi tournament cache is {reason}" in caplog.text


def test_scan_uses_valid_cache_without_fetching_metadata(probe_setup):
    conn, cache, request, _ = probe_setup
    league = odds.LEAGUES["I1"]
    cache.write_text(json.dumps([{"tournamentId": str(league.tournament), "tournamentName": "Serie A"}]),
                     encoding="utf-8")

    info = odds.probe(conn, uuid4(), ensure_tournament_cache=False)

    assert request.call_count == 1
    assert info["tournaments_registry"]["I1"] == {
        "tournament_id": league.tournament, "name": "Serie A", "verified_in_cache": True,
    }
    assert not info["tournaments_registry"]["E0"]["verified_in_cache"]


def test_broken_cache_does_not_trigger_a_new_bootstrap_call(probe_setup):
    conn, cache, request, _ = probe_setup
    cache.write_text("null", encoding="utf-8")

    info = odds.probe(conn, uuid4(), ensure_tournament_cache=True)

    assert request.call_count == 1
    assert not info["tournaments_fetched_now"]
    assert not info["tournaments_registry"]["I1"]["verified_in_cache"]


@pytest.mark.parametrize("name", [None, "  ", {"unexpected": "object"}])
def test_scan_falls_back_to_canonical_name_without_fetching_metadata(probe_setup, name):
    conn, cache, request, _ = probe_setup
    league = odds.LEAGUES["I1"]
    cache.write_text(json.dumps([{"tournamentId": league.tournament, "tournamentName": name}]),
                     encoding="utf-8")

    info = odds.probe(conn, uuid4(), ensure_tournament_cache=False)

    assert [call.args[2] for call in request.call_args_list] == ["/account"]
    assert not info["tournaments_fetched_now"]
    assert info["tournaments_registry"]["I1"] == {
        "tournament_id": league.tournament, "name": league.name, "verified_in_cache": True,
    }


@pytest.mark.parametrize("payload,message", [(None, "Unexpected"), ([], "Empty")])
def test_explicit_cache_bootstrap_does_not_save_bad_response(probe_setup, caplog, payload, message):
    conn, cache, request, account = probe_setup
    request.side_effect = [(account, "quota-row"), (payload, "tournament-row")]

    info = odds.probe(conn, uuid4(), ensure_tournament_cache=True)

    assert [call.args[2] for call in request.call_args_list] == ["/account", "/tournaments"]
    assert not cache.exists()
    assert not info["tournaments_registry"]["I1"]["verified_in_cache"]
    assert f"{message} OddsPapi /tournaments payload" in caplog.text