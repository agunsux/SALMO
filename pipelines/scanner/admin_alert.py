"""Best-effort operational mail. Never include exception text, tokens or URLs."""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from functools import wraps

logger = logging.getLogger(__name__)


def send_admin_alert(subject: str, body: str) -> bool:
    host, port, user, password, recipient = (
        os.getenv(f"ADMIN_{key}") for key in ("SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASS", "ALERT_TO")
    )
    if not all((host, port, user, password, recipient)):
        logger.warning("Admin alert not sent: SMTP configuration is incomplete (%s)", subject)
        return False
    try:
        port_number = int(port)
        if port_number not in (465, 587):
            raise ValueError("Unsupported SMTP port")
        message = EmailMessage()
        message["From"] = user
        message["To"] = recipient
        message["Subject"] = f"SALMO ops: {subject}"
        message.set_content(body)
        context = ssl.create_default_context()
        if port_number == 465:
            transport = smtplib.SMTP_SSL(host, port_number, timeout=10, context=context)
        else:
            transport = smtplib.SMTP(host, port_number, timeout=10)
        with transport as smtp:
            if port_number == 587:
                smtp.starttls(context=context)
            smtp.login(user, password)
            smtp.send_message(message)
        return True
    except Exception as exc:
        logger.warning("Admin alert not sent (%s): %s", subject, type(exc).__name__)
        return False


def record_run(conn, job, row_count, *, versions=None, run_id=None):
    versions = versions or {}
    conn.execute(
        """INSERT INTO public.salmo_ops_runs (run_id, job, row_count, model_version, policy_version)
           VALUES (COALESCE(%s::uuid, gen_random_uuid()), %s, %s, %s, %s)""",
        (run_id, job, row_count, versions.get("model_version"), versions.get("policy_version")),
    )


def alert_on_failure(job):
    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:
                send_admin_alert(f"{job} failed", f"{type(exc).__name__}; check the job logs.")
                raise
        return wrapped
    return decorate