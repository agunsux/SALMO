from unittest.mock import MagicMock, patch

import pytest

from pipelines.scanner.admin_alert import alert_on_failure, send_admin_alert
from pipelines.scanner.providers import odds_papi_quota_alert


def test_unconfigured_smtp_is_a_logged_noop(monkeypatch, caplog):
    monkeypatch.delenv("ADMIN_SMTP_HOST", raising=False)
    with patch("smtplib.SMTP") as smtp, patch("smtplib.SMTP_SSL") as smtp_ssl:
        assert not send_admin_alert("test", "test")
        smtp.assert_not_called()
        smtp_ssl.assert_not_called()
    assert "SMTP configuration is incomplete" in caplog.text


def test_dispatch_uses_tls_and_only_configured_recipient(monkeypatch):
    for key, value in dict(SMTP_HOST="smtp.example.test", SMTP_PORT="587", SMTP_USER="ops@example.test",
                           SMTP_PASS="test-only", ALERT_TO="admin@example.test").items():
        monkeypatch.setenv(f"ADMIN_{key}", value)
    smtp = MagicMock()
    with patch("smtplib.SMTP") as transport:
        transport.return_value.__enter__.return_value = smtp
        assert send_admin_alert("Scanner failed", "Check the logs")
    assert [call[0] for call in smtp.method_calls] == ["starttls", "login", "send_message"]
    assert smtp.send_message.call_args.args[0]["To"] == "admin@example.test"


def test_dispatch_uses_implicit_ssl_on_port_465_and_alerts_on_failure_and_quota(monkeypatch):
    for key, value in dict(SMTP_HOST="mailserver.purelymail.com", SMTP_PORT="465", SMTP_USER="ops@example.test",
                           SMTP_PASS="test-only", ALERT_TO="admin@example.test").items():
        monkeypatch.setenv(f"ADMIN_{key}", value)
    smtp_ssl = MagicMock()
    with patch("smtplib.SMTP_SSL") as transport:
        transport.return_value.__enter__.return_value = smtp_ssl
        @alert_on_failure("scanner")
        def boom():
            raise RuntimeError("secret-url")
        with pytest.raises(RuntimeError):
            boom()
        odds_papi_quota_alert(199, 250)  # 79.6% -> no alert
        odds_papi_quota_alert(200, 250)  # 80.0% -> warning
        odds_papi_quota_alert(225, 250)  # 90.0% -> hard stop
    assert smtp_ssl.send_message.call_count == 3
    subjects = [c.args[0]["Subject"] for c in smtp_ssl.send_message.call_args_list]
    assert "RuntimeError" in smtp_ssl.send_message.call_args_list[0].args[0].get_content()
    assert "secret-url" not in smtp_ssl.send_message.call_args_list[0].args[0].get_content()
    assert subjects == [
        "SALMO ops: scanner failed",
        "SALMO ops: OddsPapi monthly quota warning",
        "SALMO ops: OddsPapi monthly quota hard stop",
    ]