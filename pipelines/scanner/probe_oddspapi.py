"""OddsPapi Free Account capability probe & permanent tournament ID cache validator."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.scanner.league_registry import (
    LEAGUES,
    TOURNAMENTS_CACHE_PATH,
    load_cached_tournaments,
)
from pipelines.scanner.providers import configure, connect, odds_key, request

# Addendum #2 exact 6-bookmaker roster (1 sharp anchor + 5 non-clone independent soft feeds)
SHARP_SLUGS_PRIORITY: Tuple[str, ...] = ("pinnacle", "pinnacle+30", "singbet", "sbobet")
SOFT_SLUGS_PRIMARY: Tuple[str, ...] = ("22bet", "unibet", "bet365", "betano", "betway")
SOFT_SLUGS_FALLBACK: Tuple[str, ...] = ("betsson", "williamhill", "bwin", "netbet")


def resolve_bookmaker_roster(entitled: set[str]) -> Tuple[Optional[str], List[str]]:
    """Select exact sharp anchor slug and up to 5 non-clone soft execution bookmakers."""
    sharp = next((slug for slug in SHARP_SLUGS_PRIORITY if slug in entitled), None)
    soft: List[str] = []
    for slug in SOFT_SLUGS_PRIMARY:
        if slug in entitled and slug not in soft:
            soft.append(slug)
    for slug in SOFT_SLUGS_FALLBACK:
        if len(soft) >= 5:
            break
        if slug in entitled and slug not in soft:
            soft.append(slug)
    return sharp, soft[:5]


def ensure_tournaments_cache(conn, run, cap: int) -> Dict[int, dict]:
    cached = load_cached_tournaments(TOURNAMENTS_CACHE_PATH)
    if cached is not None:
        return cached
    data, _ = request(conn, "oddspapi", "/tournaments", run, cap, {"sportId": 10}, odds_key())
    TOURNAMENTS_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    TOURNAMENTS_CACHE_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return {int(t["tournamentId"]): t for t in data if isinstance(t, dict) and "tournamentId" in t}


def probe(conn, run, cap: int = 12, ensure_cache: bool = False) -> dict:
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
    sharp_slug, soft_slugs = resolve_bookmaker_roster(entitled_set)
    cached_tournaments = ensure_tournaments_cache(conn, run, cap) if ensure_cache else load_cached_tournaments()

    return {
        "plan": sub.get("plan"),
        "used": used,
        "limit": limit,
        "remaining": limit - used,
        "total_bookmakers": len(enabled),
        "sharp_anchor": sharp_slug,
        "sharp_availability": {s: (s in entitled_set) for s in ("pinnacle", "pinnacle+30", "betfair-ex", "singbet", "sbobet", "matchbook")},
        "soft_roster": soft_slugs,
        "bookmakers": enabled,
        "tournaments_cached": cached_tournaments is not None,
        "tournaments_registry": {code: lg.tournament for code, lg in LEAGUES.items()},
        "the_odds_api_configured": bool(os.getenv("THE_ODDS_API_KEY")),
        "api_football_configured": bool(os.getenv("API_FOOTBALL_KEY")),
    }


if __name__ == "__main__":
    configure()
    with connect() as conn:
        info = probe(conn, uuid4(), 12, ensure_cache=False)
        # Print concise summary without dumping all 348 bookmakers twice
        summary = {k: v for k, v in info.items() if k != "bookmakers"}
        summary["sample_bookmakers"] = info["bookmakers"][:25]
        print(json.dumps(summary, indent=2, ensure_ascii=True))
