from contextlib import nullcontext
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from pipelines.scanner import run_7day_scan as scan


@pytest.fixture
def runner(monkeypatch):
    lock = Mock()
    lock.transaction.return_value = nullcontext()
    lock.execute.return_value.fetchone.return_value = (True,)
    db = Mock()
    db.transaction.return_value = nullcontext()
    connect = Mock(side_effect=[nullcontext(lock), nullcontext(db)])
    fetch = Mock(return_value=([], {"quota_stopped": True}))
    monkeypatch.setattr(scan, "connect", connect)
    monkeypatch.setattr(scan, "configure", Mock())
    monkeypatch.setattr(scan, "fetch_scan_boards", fetch)
    return SimpleNamespace(lock=lock, db=db, connect=connect, fetch=fetch)


def run(monkeypatch, *args):
    monkeypatch.setattr(scan.sys, "argv", ["scan", *args])
    return scan.main()


def test_recent_same_mode_exits_before_provider_access(monkeypatch, runner, capsys):
    assert run(monkeypatch, "--mode", "ml-booster", "--max-calls", "8") == 0
    output = capsys.readouterr().out
    assert "SKIPPED_RECENT_SLOT_COOLDOWN" in output and '"billable_calls_used": 0' in output
    sql, params = runner.lock.execute.call_args.args
    assert "interval '5 hours'" in sql and "public.salmo_ops_runs" in sql
    assert params == ("5a1f0901-____-8%",)
    runner.fetch.assert_not_called()
    runner.connect.assert_called_once()


@pytest.mark.parametrize("force", [False, True])
def test_outside_cooldown_or_forced_scan_passes_exact_cap(monkeypatch, runner, force):
    runner.lock.execute.return_value.fetchone.side_effect = [(True,), (False,)]
    args = ["--mode", "ml-booster", "--max-calls", "8"]
    assert run(monkeypatch, *args, *(["--force-scan"] if force else [])) == 0
    assert runner.lock.execute.call_count == (1 if force else 2)
    assert runner.fetch.call_args.args[3:] == (8, "the_odds_api")


def test_force_does_not_bypass_lock(monkeypatch, runner, capsys):
    runner.lock.execute.return_value.fetchone.return_value = (False,)
    assert run(monkeypatch, "--force-scan") == 0
    assert "SKIPPED_SCAN_ALREADY_RUNNING" in capsys.readouterr().out
    runner.fetch.assert_not_called()


@pytest.mark.parametrize("cap", ["0", "31", "1.5", "invalid"])
def test_invalid_cap_fails_before_db_or_provider(monkeypatch, runner, cap):
    with pytest.raises(SystemExit) as exc:
        run(monkeypatch, "--max-calls", cap)
    assert exc.value.code == 2
    runner.connect.assert_not_called()
    runner.fetch.assert_not_called()


@pytest.mark.parametrize("cap", [1, 18, 24, 30])
def test_valid_full_scan_bounds(monkeypatch, runner, cap):
    assert run(monkeypatch, "--force-scan", "--max-calls", str(cap)) == 0
    assert runner.fetch.call_args.args[3] == cap


def test_success_uses_mode_specific_ops_marker(monkeypatch, runner):
    record = Mock()
    monkeypatch.setattr(scan, "record_run", record)
    monkeypatch.setattr(scan, "evaluate", Mock(return_value={"inserted_count": 0, "versions": {}, "inserted": []}))
    monkeypatch.setattr(scan, "save_scan_batch", Mock(return_value=None))
    monkeypatch.setattr(scan, "notify_scan", Mock())
    runner.fetch.return_value = ([], {"preflight_skipped": True, "data_provider": "the_odds_api"})
    assert run(monkeypatch, "--force-scan", "--mode", "ml-booster") == 0
    marker = record.call_args.kwargs["run_id"]
    assert marker.version == 8 and marker.hex.startswith(scan.SCAN_OPS_PREFIX["ml-booster"])
    assert not marker.hex.startswith(scan.SCAN_OPS_PREFIX["full"])


def test_booster_stops_at_eight_with_more_eligible_leagues(monkeypatch):
    leagues = list(scan.LEAGUES)
    assert len(leagues) > 8
    conn = Mock()
    source = Mock(buffer_reached=False, remaining=492)
    monkeypatch.setattr(scan, "the_odds_api_key", lambda: "mock-only")
    monkeypatch.setattr(scan, "check_local_the_odds_api_quota", lambda *a, **kw: (0, 0))
    monkeypatch.setattr(scan, "_preflight_fixture_radar", Mock(return_value={
        "needed_leagues": leagues, "quota_stopped_reason": None,
        "skipped_off_season_leagues": [], "skipped_empty_schedule_leagues": [],
        "skipped_deduplicated_leagues": [],
    }))
    monkeypatch.setattr(scan, "TheOddsApiProvider", Mock(return_value=source))
    run_id = uuid4()
    boards, report = scan.fetch_scan_boards(conn, run_id, leagues, 8, "auto", mode="ml-booster",
                                           start=datetime(2026, 12, 16, tzinfo=timezone.utc))
    assert len(boards) == report["billable_calls_used"] == source.fetch.call_count == 8
    assert all(call.args[-1] == 8 for call in source.fetch.call_args_list)