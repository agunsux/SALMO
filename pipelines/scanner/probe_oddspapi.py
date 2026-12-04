"""OddsPapi v4 Free Account Capability Probe & Permanent Tournament Cache Guard."""
from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.scanner.league_registry import LEAGUES, TOURNAMENTS_CACHE_PATH, load_cached_tournaments, parse_tournaments
from pipelines.scanner.providers import OddsPapiQuotaStop, configure, connect, odds_key, odds_papi_quota_alert, request

SHARP_PRIORITY = ("pinnacle", "pinnacle+30", "singbet", "sbobet")
SOFT_ROSTER_PRIMARY = ("22bet", "unibet", "bet365", "betano", "betway")
SOFT_ROSTER_FALLBACKS = ("betsson", "williamhill", "bwin", "netbet")
LOGGER = logging.getLogger(__name__)


def resolve_bookmaker_roster(entitled: set[str]) -> dict:
    """Resolve exact 1 Sharp Anchor + 5 Non-Clone Soft Execution Books from active slugs."""
    sharp_slug = next((b for b in SHARP_PRIORITY if b in entitled), None)
    sharp_backups = [b for b in ("singbet", "sbobet", "betfair-ex", "matchbook") if b in entitled and b != sharp_slug]

    soft_slugs: list[str] = []
    for b in (*SOFT_ROSTER_PRIMARY, *SOFT_ROSTER_FALLBACKS):
        if b in entitled and b not in soft_slugs and b != sharp_slug:
            soft_slugs.append(b)
        if len(soft_slugs) == 5:
            break

    return {
        "sharp_slug": sharp_slug,
        "sharp_backups": sharp_backups,
        "soft_slugs": soft_slugs,
        "all_scan_slugs": ([sharp_slug] if sharp_slug else []) + soft_slugs,
    }


def probe(conn, run, cap: int = 12, ensure_tournament_cache: bool = True) -> dict:
    """Unmetered GET /v4/account probe (0 billable quota) + optional cached tournament check."""
    data, row = request(conn, "oddspapi", "/account", run, cap, {}, odds_key())
    current = data.get("current_subscription_id")
    subscriptions = [
        s
        for s in data.get("subscriptions", [])
        if s.get("is_active") and (not current or s.get("subscription_id") == current)
    ]
    if len(subscriptions) != 1:
        raise RuntimeError("No unambiguous active OddsPapi subscription")

    sub = subscriptions[0]
    used, limit = sub.get("request_count"), sub.get("request_limit")
    if type(used) is not int or type(limit) is not int or used < 0 or limit <= 0:
        raise RuntimeError("OddsPapi account response missing quota count")

    with conn.transaction():
        conn.execute(
            "UPDATE public.api_quota_ledger SET reported_count=%s, reported_limit=%s WHERE id=%s",
            (used, limit, row),
        )

    odds_papi_quota_alert(used, limit)
    if used >= min(230, limit - 20) and ensure_tournament_cache:
        raise OddsPapiQuotaStop("OddsPapi monthly safety cap reached", used, limit)

    books = sub.get("bookmakers") or {}
    if isinstance(books, dict):
        enabled = sorted(
            k
            for k, v in books.items()
            if v is not False
            and not (isinstance(v, dict) and any(v.get(flag) is False for flag in ("enabled", "active", "is_active")))
        )
    else:
        enabled = sorted(books)

    entitled_set = set(enabled)
    roster = resolve_bookmaker_roster(entitled_set)

    # Cache metadata is optional for scans; LEAGUES already contains the canonical IDs.
    try:
        cached_tournaments = load_cached_tournaments(TOURNAMENTS_CACHE_PATH)
    except (OSError, ValueError) as exc:
        LOGGER.warning("OddsPapi tournament cache is invalid or unreadable (%s); using built-in league registry",
                       type(exc).__name__)
        cached_tournaments = {}
        ensure_tournament_cache = False  # Do not retry against the API for a broken local cache.
    else:
        if not cached_tournaments:
            LOGGER.warning("OddsPapi tournament cache is %s; using built-in league registry",
                           "missing" if cached_tournaments is None else "empty")

    tournaments_fetched_now = False
    if ensure_tournament_cache and not cached_tournaments:  # Existing explicit cache bootstrap only.
        tdata, _ = request(conn, "oddspapi", "/tournaments", run, cap, {"sportId": 10}, odds_key())
        tournaments_fetched_now = True
        try:
            cached_tournaments = parse_tournaments(tdata)
        except ValueError:
            LOGGER.warning("Unexpected OddsPapi /tournaments payload; using built-in league registry without caching")
        else:
            if cached_tournaments:
                TOURNAMENTS_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
                TOURNAMENTS_CACHE_PATH.write_text(json.dumps(tdata, indent=2), encoding="utf-8")
            else:
                LOGGER.warning("Empty OddsPapi /tournaments payload; using built-in league registry without caching")

    cached_tournaments = cached_tournaments or {}
    verified_tournaments = {}
    for code, lg in LEAGUES.items():
        meta = cached_tournaments.get(lg.tournament)
        cached_name = meta.get("tournamentName") if meta is not None else None
        name = cached_name.strip() if isinstance(cached_name, str) else ""
        verified_tournaments[code] = {
            "tournament_id": lg.tournament,
            "name": name or lg.name,
            "verified_in_cache": meta is not None,
        }

    return {
        "plan": sub.get("plan"),
        "used": used,
        "limit": limit,
        "remaining": max(0, limit - used),
        "total_bookmakers": len(enabled),
        "bookmakers": enabled,
        "roster": roster,
        "pinnacle_active": roster["sharp_slug"] in ("pinnacle", "pinnacle+30"),
        "tournaments_cache_path": str(TOURNAMENTS_CACHE_PATH),
        "tournaments_fetched_now": tournaments_fetched_now,
        "tournaments_registry": verified_tournaments,
        "the_odds_api_configured": bool(os.getenv("THE_ODDS_API_KEY")),
    }


if __name__ == "__main__":
    configure()
    with connect() as conn:
        info = probe(conn, uuid4(), cap=12, ensure_tournament_cache=True)
        summary = {k: v for k, v in info.items() if k != "bookmakers"}
        summary["sample_bookmakers_count"] = len(info["bookmakers"])
        print(json.dumps(summary, indent=2, ensure_ascii=True))
