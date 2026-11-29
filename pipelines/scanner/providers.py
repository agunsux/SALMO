"""Quota-guarded external API transport and Supabase DB connectivity for SALMO scanner."""
from __future__ import annotations

import os
import re

import httpx
from dotenv import load_dotenv

from pipelines.archive.config import REPO_ROOT
from pipelines.archive.db import get_connection

ODDSPAPI_ALLOWED_ENDPOINTS = frozenset(
    {"/account", "/tournaments", "/odds-by-tournaments", "/historical-odds", "/scores"}
)
ODDSPAPI_ZERO_COST_ENDPOINTS = frozenset({"/account", "/historical-odds"})

THE_ODDS_API_SCORES_RE = re.compile(r"^/sports/[a-z0-9_]+/scores/?$")
THE_ODDS_API_MONTHLY_LIMIT = 500
THE_ODDS_API_SAFE_MONTHLY_CAP = 450


def configure() -> None:
    load_dotenv(REPO_ROOT / ".env.local", override=False)
    load_dotenv(REPO_ROOT / ".env", override=False)


def connect():
    return get_connection(os.environ["SUPABASE_DB_URL"])


def odds_key() -> str:
    if any(
        os.getenv(name, "false").lower() not in ("false", "0", "")
        for name in ("ODDSPAPI_PAUSED", "PAUSE_ODDSPAPI", "ODDS_PAPI_PAUSED")
    ):
        raise RuntimeError("OddsPapi is paused")
    key = os.getenv("ODDSPAPI_API_KEY") or os.getenv("ODDS_PAPI_KEY")
    if not key:
        raise RuntimeError("OddsPapi key not configured")
    return key


def the_odds_api_key() -> str | None:
    """Return configured The Odds API key if present, else None (never hard-fails)."""
    key = (os.getenv("THE_ODDS_API_KEY") or "").strip()
    return key or None


def quota_available(usage, since, consumed, held, monthly, limit, safe_limit, cost) -> bool:
    """Hard monthly guard: refuse OddsPapi billable calls past 230/250 (20-req safety buffer)."""
    hard_cap = min(230, limit - 20, safe_limit)
    return max(usage + since + held, consumed + held, monthly) + cost <= hard_cap


def the_odds_api_quota_available(monthly_used: int, reported_used: int, cost: int = 2) -> bool:
    """Hard monthly guard: refuse The Odds API calls past 450/500 credits."""
    return max(monthly_used, reported_used) + cost <= THE_ODDS_API_SAFE_MONTHLY_CAP


def reserve(conn, provider: str, endpoint: str, run, cap: int, cost: int = 1):
    """Atomically reserve quota in `public.api_quota_ledger` (and `public.quota_state`) before dispatch."""
    with conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("salmo-forward:" + provider,))
        now = conn.execute("SELECT clock_timestamp() AT TIME ZONE 'UTC'").fetchone()[0]
        month = now.date().replace(day=1)

        if provider == "oddspapi":
            if cost > 0:
                billable_calls = conn.execute(
                    """SELECT COUNT(*) FROM public.api_quota_ledger
                       WHERE provider=%s AND scan_id=%s AND cost_units > 0""",
                    (provider, run),
                ).fetchone()[0]
                if billable_calls >= min(cap, 12):
                    raise RuntimeError("Per-run request cap reached")

                snapshot = conn.execute(
                    """SELECT reported_count, reported_limit, created_at
                       FROM public.api_quota_ledger
                       WHERE provider=%s AND scan_id=%s AND endpoint=%s AND reported_count IS NOT NULL
                       ORDER BY created_at DESC LIMIT 1""",
                    (provider, run, "/account"),
                ).fetchone()
                if not snapshot:
                    raise RuntimeError("No provider quota snapshot in this scan")
                usage, limit, timestamp = snapshot

                legacy = conn.execute(
                    """SELECT consumed, reserved, safe_limit FROM public.quota_state
                       WHERE provider=%s AND quota_type='MONTHLY' AND %s BETWEEN period_start AND period_end
                       ORDER BY period_start DESC LIMIT 1 FOR UPDATE""",
                    (provider, now.date()),
                ).fetchone()
                if legacy:
                    consumed, held, safe_limit = legacy
                else:
                    consumed, held, safe_limit = 0, 0, 230

                since = conn.execute(
                    """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
                       WHERE provider=%s AND created_at >= %s""",
                    (provider, timestamp),
                ).fetchone()[0]
                monthly = conn.execute(
                    """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
                       WHERE provider=%s AND month_key=%s""",
                    (provider, month),
                ).fetchone()[0]

                if not quota_available(usage, since, consumed, held, monthly, limit, safe_limit, cost):
                    raise RuntimeError("OddsPapi monthly safety cap reached")

                if legacy:
                    conn.execute(
                        """UPDATE public.quota_state
                           SET consumed = GREATEST(consumed, %s) + %s, updated_at = clock_timestamp()
                           WHERE provider=%s AND quota_type='MONTHLY'
                             AND period_start = (
                               SELECT MAX(period_start) FROM public.quota_state
                               WHERE provider=%s AND quota_type='MONTHLY' AND %s BETWEEN period_start AND period_end
                             )""",
                        (usage + since, cost, provider, provider, now.date()),
                    )
        elif provider == "the_odds_api":
            calls = conn.execute(
                "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s",
                (provider, run),
            ).fetchone()[0]
            if calls >= cap:
                raise RuntimeError("The Odds API per-run request cap reached")

            monthly_used = conn.execute(
                """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
                   WHERE provider=%s AND month_key=%s""",
                (provider, month),
            ).fetchone()[0]
            latest_reported = conn.execute(
                """SELECT reported_count FROM public.api_quota_ledger
                   WHERE provider=%s AND month_key=%s AND reported_count IS NOT NULL
                   ORDER BY created_at DESC LIMIT 1""",
                (provider, month),
            ).fetchone()
            reported_used = int(latest_reported[0]) if latest_reported else 0

            if not the_odds_api_quota_available(int(monthly_used), reported_used, cost):
                raise RuntimeError("The Odds API monthly safety cap reached (450/500)")
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        return conn.execute(
            """INSERT INTO public.api_quota_ledger(provider, endpoint, month_key, scan_id, cost_units)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (provider, endpoint, month, run, cost),
        ).fetchone()[0]


def _redact_error_body(text: str) -> str:
    cleaned = re.sub(r"apiKey=[^&\s\"']+", "apiKey=REDACTED", text or "")
    return cleaned[:220]


def _parse_int_header(headers: httpx.Headers, name: str) -> int | None:
    raw = headers.get(name)
    if raw is None:
        return None
    try:
        val = int(str(raw).strip())
        return val if val >= 0 else None
    except ValueError:
        return None


def request(conn, provider: str, endpoint: str, run, cap: int, params: dict, key: str):
    if provider == "oddspapi":
        if endpoint not in ODDSPAPI_ALLOWED_ENDPOINTS:
            raise ValueError(f"OddsPapi endpoint is not permitted: {endpoint}")
        base, headers = "https://api.oddspapi.io/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 0 if endpoint in ODDSPAPI_ZERO_COST_ENDPOINTS else 1
    elif provider == "the_odds_api" and THE_ODDS_API_SCORES_RE.fullmatch(endpoint):
        base, headers = "https://api.the-odds-api.com/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 2
    else:
        raise ValueError(f"Provider endpoint is not permitted: {provider} {endpoint}")

    reservation = reserve(conn, provider, endpoint, run, cap, cost)
    try:
        response = httpx.get(
            base + endpoint,
            params=req_params,
            headers=headers,
            timeout=httpx.Timeout(45, connect=8),
            follow_redirects=False,
        )
    except httpx.HTTPError:
        raise RuntimeError(f"{provider} {endpoint} transport failure; reservation retained") from None

    reported_count = None
    reported_limit = None
    if provider == "the_odds_api":
        used_hdr = _parse_int_header(response.headers, "x-requests-used")
        rem_hdr = _parse_int_header(response.headers, "x-requests-remaining")
        if used_hdr is not None:
            reported_count = used_hdr
            if rem_hdr is not None and (used_hdr + rem_hdr) > 0:
                reported_limit = used_hdr + rem_hdr
            else:
                reported_limit = THE_ODDS_API_MONTHLY_LIMIT

    with conn.transaction():
        if reported_count is not None and reported_limit is not None:
            conn.execute(
                """UPDATE public.api_quota_ledger
                   SET http_status=%s, reported_count=%s, reported_limit=%s
                   WHERE id=%s""",
                (response.status_code, reported_count, reported_limit, reservation),
            )
        else:
            conn.execute(
                "UPDATE public.api_quota_ledger SET http_status=%s WHERE id=%s",
                (response.status_code, reservation),
            )
    if response.status_code != 200:
        snippet = _redact_error_body(response.text)
        raise RuntimeError(f"{provider} {endpoint} HTTP {response.status_code}: {snippet}")
    try:
        return response.json(), reservation
    except ValueError:
        raise RuntimeError(f"{provider} {endpoint} returned invalid JSON") from None
