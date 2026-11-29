"""Quota-guarded external API transport and Supabase DB connectivity for SALMO scanner."""
from __future__ import annotations

import os
import re

import httpx
from dotenv import load_dotenv

from pipelines.archive.config import REPO_ROOT
from pipelines.archive.db import get_connection

ODDSPAPI_ALLOWED_ENDPOINTS = frozenset(
    {"/account", "/tournaments", "/odds-by-tournaments", "/historical-odds"}
)
ODDSPAPI_ZERO_COST_ENDPOINTS = frozenset({"/account", "/historical-odds"})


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


def quota_available(usage, since, consumed, held, monthly, limit, safe_limit, cost) -> bool:
    """Hard monthly guard: refuse OddsPapi billable calls past 230/250 (20-req safety buffer)."""
    hard_cap = min(230, limit - 20, safe_limit)
    return max(usage + since + held, consumed + held, monthly) + cost <= hard_cap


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
        elif provider == "api_football":
            calls = conn.execute(
                "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s",
                (provider, run),
            ).fetchone()[0]
            if calls >= cap:
                raise RuntimeError("Per-run request cap reached")
            daily_count = conn.execute(
                """SELECT COUNT(*) FROM public.api_quota_ledger
                   WHERE provider=%s AND created_at >= %s::date::timestamp AT TIME ZONE 'UTC'""",
                (provider, now.date()),
            ).fetchone()[0]
            if daily_count >= 90:
                raise RuntimeError("API-Football daily safety cap reached")

        return conn.execute(
            """INSERT INTO public.api_quota_ledger(provider, endpoint, month_key, scan_id, cost_units)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (provider, endpoint, month, run, cost),
        ).fetchone()[0]


def _redact_error_body(text: str) -> str:
    cleaned = re.sub(r"apiKey=[^&\s\"']+", "apiKey=REDACTED", text or "")
    return cleaned[:220]


def request(conn, provider: str, endpoint: str, run, cap: int, params: dict, key: str):
    if provider == "oddspapi":
        if endpoint not in ODDSPAPI_ALLOWED_ENDPOINTS:
            raise ValueError(f"OddsPapi endpoint is not permitted: {endpoint}")
        base, headers = "https://api.oddspapi.io/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 0 if endpoint in ODDSPAPI_ZERO_COST_ENDPOINTS else 1
    elif provider == "api_football" and endpoint == "/fixtures":
        base, headers = "https://v3.football.api-sports.io", {"x-apisports-key": key, "Accept": "application/json"}
        req_params = dict(params)
        cost = 1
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

    with conn.transaction():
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
