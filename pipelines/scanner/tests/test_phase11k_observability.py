"""Offline tests: no database, external requests, or paid API calls."""
from datetime import datetime, timedelta, timezone
import logging

import pytest

from pipelines.scanner import run_7day_scan as scanner


class ReadOnlyStub:
    def execute(self, sql, params=None):
        assert sql.lstrip().upper().startswith('SELECT')
        return []


@pytest.mark.parametrize(('publish', 'provider', 'mode', 'event'), [
    (True, 'oddspapi', 'full', 'PHASE11K_MATRIX_SUMMARY'),
    (False, 'oddspapi', 'full', 'PHASE11K_MATRIX_SKIP'),
    (True, 'the_odds_api', 'full', 'PHASE11K_MATRIX_SKIP'),
    (True, 'oddspapi', 'ml-booster', 'PHASE11K_MATRIX_SKIP'),
])
def test_empty_run_logs_once_without_db_writes(monkeypatch, caplog, publish, provider, mode, event):
    monkeypatch.setattr(scanner, '_resolve_git_sha', lambda: 'a' * 40)
    now = datetime.now(timezone.utc)
    with caplog.at_level(logging.WARNING, logger=scanner.__name__):
        scanner.evaluate(ReadOnlyStub(), [], ['E0'], now, now + timedelta(days=1), publish, provider, mode)
    matches = [record.message for record in caplog.records if record.message.startswith('PHASE11K_MATRIX_')]
    assert len(matches) == 1
    assert event in matches[0]
    if event.endswith('SUMMARY'):
        assert 'signals=0' in matches[0]


def test_errors_are_redacted_located_and_single_line(caplog):
    try:
        raise RuntimeError('postgresql://user:secret@host/db key=one token=two password=three apikey=four Bearer five\nunsafe')
    except RuntimeError as exc:
        with caplog.at_level(logging.WARNING, logger=scanner.__name__):
            scanner._phase11k_error('collection', exc)
    message = caplog.records[-1].message
    assert 'PHASE11K_MATRIX_ERROR' in message
    assert 'error_type=RuntimeError' in message
    assert 'test_phase11k_observability.py:' in message
    assert 'message=[redacted]' in message
    assert '\n' not in message
    assert all(secret not in message for secret in ('postgres', 'secret', 'one', 'two', 'three', 'four', 'five'))
    assert len('[redacted]') <= 240


def test_logging_failure_is_nonblocking(monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('logging unavailable')
    monkeypatch.setattr(scanner.logger, 'warning', fail)
    scanner._phase11k_log('PHASE11K_MATRIX_SKIP', reason='guard_not_eligible')
    scanner._phase11k_error('write', RuntimeError('secret'))
