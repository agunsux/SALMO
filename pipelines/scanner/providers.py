"""Quota-guarded external API transport and Supabase DB connectivity for SALMO scanner."""
from __future__ import annotations

from datetime import datetime, timezone
import os
import re
from math import isfinite

import httpx
from dotenv import load_dotenv

from pipelines.archive.config import REPO_ROOT
from pipelines.archive.db import get_connection
from pipelines.scanner.admin_alert import send_admin_alert
from pipelines.scanner.league_registry import LEAGUES

ODDSPAPI_ALLOWED_ENDPOINTS = frozenset(
    {"/account", "/tournaments", "/odds-by-tournaments", "/historical-odds", "/scores"}
)
ODDSPAPI_ZERO_COST_ENDPOINTS = frozenset({"/account", "/historical-odds"})
ODDSPAPI_MONTHLY_LIMIT = 250
ODDSPAPI_SAFE_MONTHLY_CAP = 230

THE_ODDS_API_SCORES_RE = re.compile(r"^/sports/[a-z0-9_]+/scores/?$")
THE_ODDS_API_EVENTS_RE = re.compile(r"^/sports/[a-z0-9_]+/events/?$")
THE_ODDS_API_ZERO_COST_ENDPOINTS = frozenset({"/sports"})
THE_ODDS_API_ODDS_ENDPOINTS = frozenset(f"/sports/{league.sport_key}/odds" for league in LEAGUES.values())
THE_ODDS_API_ODDS_PARAMS = {"regions": "eu", "markets": "h2h", "oddsFormat": "decimal"}
THE_ODDS_API_MIN_REMAINING = 15
THE_ODDS_API_MONTHLY_LIMIT = 500
THE_ODDS_API_BOOSTER_MONTHLY_CAP = 380
THE_ODDS_API_SAFE_MONTHLY_CAP = 460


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


class OddsPapiQuotaStop(RuntimeError):
    """Billable OddsPapi work stopped by the monthly guard."""


class OddsPapiUnavailable(RuntimeError):
    """OddsPapi cannot serve the requested scan (safe to fall back)."""


class TheOddsApiQuotaStop(RuntimeError):
    """The Odds API quota or request guard stopped further requests."""


def odds_papi_quota_alert(used, limit):
    if used * 100 >= limit * 80:
        level = "hard stop" if used * 100 >= limit * 90 else "warning"
        send_admin_alert(f"OddsPapi monthly quota {level}", f"Recorded/projected usage: {used} / {limit}.")


def quota_available(usage, since, consumed, held, monthly, limit, safe_limit, cost) -> bool:
    """Hard monthly guard: refuse OddsPapi billable calls past 230/250 (20-req safety buffer)."""
    hard_cap = min(ODDSPAPI_SAFE_MONTHLY_CAP, limit - 20, safe_limit)
    return max(usage + since + held, consumed + held, monthly) + cost <= hard_cap


def check_local_oddspapi_quota(conn):
    """Skip even /account if the current local ledger already blocks billable work."""
    with conn.transaction():
        monthly, limit, usage, since, consumed, held, safe_limit = conn.execute(
            """WITH utc AS (SELECT (statement_timestamp() AT TIME ZONE 'UTC')::date AS today),
                      ledger AS (SELECT endpoint, cost_units, reported_count, reported_limit, created_at
                                 FROM public.api_quota_ledger, utc
                                 WHERE provider='oddspapi' AND month_key=date_trunc('month', today)::date),
                      account AS (SELECT reported_count, reported_limit, created_at FROM ledger
                                  WHERE endpoint='/account' AND reported_count IS NOT NULL AND reported_limit > 0
                                  ORDER BY created_at DESC LIMIT 1)
               SELECT COALESCE((SELECT SUM(cost_units) FROM ledger), 0),
                      COALESCE((SELECT reported_limit FROM account), 250),
                      COALESCE((SELECT reported_count FROM account), 0),
                      COALESCE((SELECT SUM(cost_units) FROM ledger, account
                                WHERE ledger.created_at >= account.created_at), 0),
                      COALESCE(q.consumed, 0), COALESCE(q.reserved, 0), COALESCE(q.safe_limit, 230)
               FROM utc LEFT JOIN LATERAL (
                   SELECT consumed, reserved, safe_limit FROM public.quota_state
                   WHERE provider='oddspapi' AND quota_type='MONTHLY' AND today BETWEEN period_start AND period_end
                   ORDER BY period_start DESC LIMIT 1
               ) q ON true"""
        ).fetchone()
    if not quota_available(usage, since, consumed, held, monthly, limit, safe_limit, 1):
        raise OddsPapiQuotaStop("OddsPapi local monthly safety cap reached",
                               max(usage + since + held, monthly, consumed + held), limit)


def the_odds_api_quota_available(
    monthly_used: int,
    reported_used: int,
    cost: int = 2,
    *,
    monthly_cap: int = THE_ODDS_API_SAFE_MONTHLY_CAP,
) -> bool:
    """Hard monthly guard: refuse The Odds API calls past monthly_cap (460/500 hard cap, 380/500 booster)."""
    return max(monthly_used, reported_used) + cost <= monthly_cap


def the_odds_api_booster_quota_available(monthly_used: int, reported_used: int, cost: int = 1) -> bool:
    """ML booster guard: allow /odds only while usage < 380/500 (reserves >= 120 credits for daily settlement)."""
    return the_odds_api_quota_available(
        monthly_used, reported_used, cost, monthly_cap=THE_ODDS_API_BOOSTER_MONTHLY_CAP
    )


def check_local_the_odds_api_quota(
    conn,
    *,
    monthly_cap: int = THE_ODDS_API_BOOSTER_MONTHLY_CAP,
    cost: int = 1,
) -> tuple[int, int]:
    """Check UTC YYYY-MM The Odds API usage before any network calls; raise TheOddsApiQuotaStop if capped."""
    with conn.transaction():
        row = conn.execute(
            """WITH utc AS (SELECT (statement_timestamp() AT TIME ZONE 'UTC')::date AS today),
                    ledger AS (SELECT cost_units, reported_count, reported_limit, created_at
                               FROM public.api_quota_ledger, utc
                               WHERE provider='the_odds_api' AND month_key=date_trunc('month', today)::date),
                    latest AS (SELECT reported_count, reported_limit FROM ledger
                               WHERE reported_count IS NOT NULL
                               ORDER BY created_at DESC LIMIT 1)
               SELECT COALESCE((SELECT SUM(cost_units) FROM ledger), 0),
                      COALESCE((SELECT reported_count FROM latest), 0),
                      (SELECT reported_limit FROM latest)"""
        ).fetchone()
    monthly_used, reported_used, reported_limit = int(row[0]), int(row[1]), row[2]
    if reported_limit is not None and (int(reported_limit) - reported_used < THE_ODDS_API_MIN_REMAINING):
        raise TheOddsApiQuotaStop("The Odds API remaining credits below 15")
    if not the_odds_api_quota_available(monthly_used, reported_used, cost, monthly_cap=monthly_cap):
        raise TheOddsApiQuotaStop(
            f"The Odds API monthly safety cap reached ({monthly_cap}/{THE_ODDS_API_MONTHLY_LIMIT})"
        )
    return monthly_used, reported_used


def reserve(conn, provider: str, endpoint: str, run, cap: int, cost: int = 1, *, monthly_cap: int | None = None):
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
                    effective_used = max(usage + since + held, consumed + held, monthly)
                    raise OddsPapiQuotaStop("OddsPapi monthly safety cap reached", effective_used, limit)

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
            effective_cap = (
                monthly_cap
                if monthly_cap is not None
                else (
                    THE_ODDS_API_BOOSTER_MONTHLY_CAP
                    if endpoint in THE_ODDS_API_ODDS_ENDPOINTS
                    else THE_ODDS_API_SAFE_MONTHLY_CAP
                )
            )
            if cost > 0:
                calls = conn.execute(
                    "SELECT COUNT(*) FROM public.api_quota_ledger WHERE provider=%s AND scan_id=%s AND cost_units > 0",
                    (provider, run),
                ).fetchone()[0]
                if calls >= cap:
                    raise TheOddsApiQuotaStop("The Odds API per-run request cap reached")

                monthly_used = conn.execute(
                    """SELECT COALESCE(SUM(cost_units), 0) FROM public.api_quota_ledger
                       WHERE provider=%s AND month_key=%s""",
                    (provider, month),
                ).fetchone()[0]
                latest_reported = conn.execute(
                    """SELECT reported_count, reported_limit FROM public.api_quota_ledger
                       WHERE provider=%s AND month_key=%s AND reported_count IS NOT NULL
                       ORDER BY created_at DESC LIMIT 1""",
                    (provider, month),
                ).fetchone()
                reported_used = int(latest_reported[0]) if latest_reported else 0

                if latest_reported and latest_reported[1] is not None and (
                    latest_reported[1] - reported_used < THE_ODDS_API_MIN_REMAINING
                ):
                    raise TheOddsApiQuotaStop("The Odds API remaining credits below 15")
                if not the_odds_api_quota_available(int(monthly_used), reported_used, cost, monthly_cap=effective_cap):
                    raise TheOddsApiQuotaStop(
                        f"The Odds API monthly safety cap reached ({effective_cap}/{THE_ODDS_API_MONTHLY_LIMIT})"
                    )
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        reservation = conn.execute(
            """INSERT INTO public.api_quota_ledger(provider, endpoint, month_key, scan_id, cost_units)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (provider, endpoint, month, run, cost),
        ).fetchone()[0]
    if provider == "oddspapi" and cost > 0:
        before = max(usage + since + held, consumed + held, monthly)
        after = before + cost
        if any(before * 100 < limit * threshold <= after * 100 for threshold in (80, 90)):
            odds_papi_quota_alert(after, limit)
    return reservation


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


def request(
    conn,
    provider: str,
    endpoint: str,
    run,
    cap: int,
    params: dict,
    key: str,
    *,
    include_remaining=False,
    monthly_cap: int | None = None,
):
    if provider == "oddspapi":
        if endpoint not in ODDSPAPI_ALLOWED_ENDPOINTS:
            raise ValueError(f"OddsPapi endpoint is not permitted: {endpoint}")
        base, headers = "https://api.oddspapi.io/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 0 if endpoint in ODDSPAPI_ZERO_COST_ENDPOINTS else 1
    elif provider == "the_odds_api" and endpoint in THE_ODDS_API_ODDS_ENDPOINTS:
        if params != THE_ODDS_API_ODDS_PARAMS:
            raise ValueError("The Odds API scanner requires one EU h2h market in decimal format")
        base, headers = "https://api.the-odds-api.com/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 1
    elif provider == "the_odds_api" and THE_ODDS_API_SCORES_RE.fullmatch(endpoint):
        base, headers = "https://api.the-odds-api.com/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 2
    elif provider == "the_odds_api" and (
        endpoint in THE_ODDS_API_ZERO_COST_ENDPOINTS or THE_ODDS_API_EVENTS_RE.fullmatch(endpoint)
    ):
        base, headers = "https://api.the-odds-api.com/v4", {"Accept": "application/json"}
        req_params = {**params, "apiKey": key}
        cost = 0
    else:
        raise ValueError(f"Provider endpoint is not permitted: {provider} {endpoint}")

    try:
        reservation = reserve(conn, provider, endpoint, run, cap, cost, monthly_cap=monthly_cap)
    except OddsPapiQuotaStop as exc:
        odds_papi_quota_alert(*exc.args[1:])
        raise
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
    rem_hdr = None
    if provider == "the_odds_api":
        used_hdr = _parse_int_header(response.headers, "x-requests-used")
        rem_hdr = _parse_int_header(response.headers, "x-requests-remaining")
        if rem_hdr is not None:
            # Persist a remaining-only response too, so subsequent jobs share the buffer.
            reported_count = used_hdr if used_hdr is not None else max(0, THE_ODDS_API_MONTHLY_LIMIT - rem_hdr)
            reported_limit = reported_count + rem_hdr or None
            if reported_limit is None:  # Both headers can be zero on an exhausted account.
                reported_count = reported_limit = THE_ODDS_API_MONTHLY_LIMIT
        elif used_hdr is not None:
            reported_count, reported_limit = used_hdr, THE_ODDS_API_MONTHLY_LIMIT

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
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if provider == "oddspapi":
        error = response.text.casefold() if response.status_code != 200 or isinstance(payload, dict) else ""
        if response.status_code in (402, 429) or re.search(
            r"request_limit_exceeded|(?:quota|request.limit).{0,40}(?:exceed|exhaust|reach)|(?:exhaust|exceed).{0,20}quota",
            error,
        ):
            raise OddsPapiUnavailable(f"OddsPapi quota/rate limit response (HTTP {response.status_code})")
        if endpoint == "/odds-by-tournaments" and response.status_code in (400, 422):
            raise OddsPapiUnavailable(f"OddsPapi rejected the configured tournament batch (HTTP {response.status_code})")
    if provider == "the_odds_api" and (response.status_code in (402, 429) or (
        isinstance(payload, dict) and payload.get("error_code") == "OUT_OF_USAGE_CREDITS"
    )):
        raise TheOddsApiQuotaStop(f"The Odds API quota/rate limit response (HTTP {response.status_code})")
    if response.status_code != 200:
        snippet = _redact_error_body(response.text)
        raise RuntimeError(f"{provider} {endpoint} HTTP {response.status_code}: {snippet}")
    if payload is None:
        raise RuntimeError(f"{provider} {endpoint} returned invalid JSON") from None
    return (payload, reservation, rem_hdr) if include_remaining else (payload, reservation)


class TheOddsApiProvider:
    """Adapt v4 EU h2h to the scanner's existing fixture and raw quote schema."""

    def __init__(self, key):
        self.key = key
        self.remaining = None

    def active_sport_keys(self, conn, run, cap) -> set[str] | None:
        """Zero-credit GET /v4/sports lookup to skip off-season / inactive leagues before spending credits."""
        payload, _ = request(conn, "the_odds_api", "/sports", run, cap, {}, self.key)
        if not isinstance(payload, list):
            return None
        return {
            item["key"]
            for item in payload
            if isinstance(item, dict) and item.get("active") is True and isinstance(item.get("key"), str)
        }

    def has_upcoming_events(
        self,
        conn,
        code: str,
        run,
        cap: int,
        *,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> bool:
        """Zero-credit GET /v4/sports/{sport_key}/events check to avoid spending 1 credit on idle leagues."""
        payload, _ = request(
            conn, "the_odds_api", f"/sports/{LEAGUES[code].sport_key}/events", run, cap, {}, self.key
        )
        if not isinstance(payload, list) or not payload:
            return False
        if start is None and end is None:
            return True
        for event in payload:
            if not isinstance(event, dict):
                continue
            raw_ts = event.get("commence_time")
            if not isinstance(raw_ts, str):
                continue
            try:
                ko = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                if ko.tzinfo is None:
                    ko = ko.replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            if (start is None or ko >= start) and (end is None or ko < end):
                return True
        return False

    def fetch(self, conn, code, run, cap):
        if self.buffer_reached:
            raise TheOddsApiQuotaStop("The Odds API remaining credits below 15")
        payload, _, self.remaining = request(
            conn, "the_odds_api", f"/sports/{LEAGUES[code].sport_key}/odds", run, cap,
            THE_ODDS_API_ODDS_PARAMS, self.key, include_remaining=True,
            monthly_cap=THE_ODDS_API_BOOSTER_MONTHLY_CAP,
        )
        return self.normalize(code, payload)

    @property
    def buffer_reached(self):
        return self.remaining is not None and self.remaining < THE_ODDS_API_MIN_REMAINING

    @staticmethod
    def normalize(code, payload):
        if not isinstance(payload, list):
            raise RuntimeError("Unexpected The Odds API odds schema (expected list of fixtures)")
        league = LEAGUES[code]
        fixtures = []
        for event in payload:
            if not isinstance(event, dict) or event.get("sport_key") != league.sport_key:
                continue
            fid, start, home, away = (event.get(k) for k in ("id", "commence_time", "home_team", "away_team"))
            if not all(isinstance(v, str) and v.strip() for v in (fid, start, home, away)):
                continue
            sides = (home, "Draw", away)  # ML outcome IDs 101, 102, 103
            books = {}
            for book in event.get("bookmakers") or []:
                if not isinstance(book, dict):
                    continue
                raw_key = book.get("key")
                if not isinstance(raw_key, str) or not re.fullmatch(r"[a-z0-9_-]+", raw_key):
                    continue
                key = "betfair_exchange" if raw_key in ("betfair_ex_eu", "betfair_ex_uk") else raw_key
                for market in book.get("markets") or []:
                    if not isinstance(market, dict) or market.get("key") != "h2h":  # Never ingest lay odds.
                        continue
                    outcomes = {}
                    updated = market.get("last_update") or book.get("last_update")
                    for outcome in market.get("outcomes") or []:
                        if not isinstance(outcome, dict):
                            continue
                        name, price = outcome.get("name"), outcome.get("price")
                        if name not in sides or type(price) not in (int, float) or not isfinite(price) or price <= 1:
                            continue
                        outcomes[str(101 + sides.index(name))] = {"players": {"0": {
                            "price": price, "active": True, "bookmakerChangedAt": updated,
                        }}}
                    if outcomes:
                        books[key] = {"bookmakerIsActive": True, "suspended": False, "markets": {
                            "101": {"marketActive": True, "outcomes": outcomes},
                        }}
            fixtures.append(dict(fixtureId=fid, startTime=start, participant1Name=home, participant2Name=away,
                                 sportId=10, tournamentId=league.tournament, statusId=0, bookmakerOdds=books))
        return fixtures
