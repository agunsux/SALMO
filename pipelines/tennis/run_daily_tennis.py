"""Daily residual-quota runner for SALMO Tennis Beta (The Odds API EU h2h + Organic Cold-Start Elo)."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import json
import logging
from math import isfinite
import os
from pathlib import Path
import re
import sys
from typing import Any, Callable, Mapping, Sequence
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse
from uuid import uuid4

import httpx
from dotenv import load_dotenv

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.tennis import VERSION
from pipelines.tennis.elo import Fixture, Player, SurfaceElo, k_factor
from pipelines.tennis.guards import COLD_START_MIN_MATCHES, PlayerHistory, evaluate_tennis_signal
from pipelines.tennis.pricing import expected_value, power_devig, sharp_fair_odds
from pipelines.tennis.seal import canonical_payload, seal_hash
from pipelines.tennis.settlement import RetirementRule, settle

logger = logging.getLogger(__name__)
REPO_ROOT = Path(__file__).resolve().parents[2]

THE_ODDS_API_BASE = "https://api.the-odds-api.com/v4"
THE_ODDS_API_MONTHLY_LIMIT = 500
FOOTBALL_RESERVE_CREDITS = 125
TENNIS_MONTHLY_CREDIT_CAP = 85
MAX_TOURNAMENTS_PER_DAY = 4
MIN_PREMATCH_LEAD_MINUTES = 15
DEFAULT_HORIZON_DAYS = 4
SETTLE_LOOKBACK_HOURS = 2
COMMISSION_RATE = 0.02

TENNIS_SPORT_KEY_RE = re.compile(r"^tennis_(atp|wta)_[a-z0-9_]+$")
EXCLUDED_TENNIS_TOKENS = frozenset({
    "doubles",
    "mixed",
    "challenger",
    "itf",
    "futures",
    "exhibition",
    "qualifying",
    "qualifier",
    "qualifiers",
    "junior",
    "juniors",
    "wheelchair",
    "utr",
    "wta125",
})
EXCLUDED_TENNIS_TITLE_RE = re.compile(
    r"\b(doubles|mixed|challenger|itf|futures|exhibition|qualifying|qualifiers?|juniors?|wheelchair|utr|wta[\s_-]*125)\b",
    re.IGNORECASE,
)
GRAND_SLAM_TOKENS = ("aus_open", "australian_open", "french_open", "roland_garros", "wimbledon", "us_open")
CLAY_TOKENS = (
    "french_open", "roland_garros", "monte_carlo", "madrid", "rome", "italian_open",
    "barcelona", "hamburg", "rio", "buenos_aires", "geneva", "lyon", "munich",
    "estoril", "marrakech", "bucharest", "bastad", "gstaad", "kitzbuhel", "umag", "clay",
)
GRASS_TOKENS = (
    "wimbledon", "halle", "queens", "stuttgart", "s_hertogenbosch", "eastbourne",
    "mallorca", "newport", "nottingham", "birmingham", "berlin", "bad_homburg", "grass",
)

EXCHANGE_BOOKS = frozenset({"betfair", "betfair_ex_eu", "betfair_ex_uk", "betfair_exchange", "matchbook"})

# Verified ONE_SET_COMPLETED EU sportsbooks/exchanges matching Pinnacle's retirement rule.
PHASE9B_BOOK_RULES: dict[str, RetirementRule] = {
    "pinnacle": RetirementRule.ONE_SET_COMPLETED,
    "marathonbet": RetirementRule.ONE_SET_COMPLETED,
    "unibet": RetirementRule.ONE_SET_COMPLETED,
    "unibet_eu": RetirementRule.ONE_SET_COMPLETED,
    "unibet_fr": RetirementRule.ONE_SET_COMPLETED,
    "unibet_nl": RetirementRule.ONE_SET_COMPLETED,
    "unibet_se": RetirementRule.ONE_SET_COMPLETED,
    "betfair": RetirementRule.ONE_SET_COMPLETED,
    "betfair_ex_eu": RetirementRule.ONE_SET_COMPLETED,
    "betfair_ex_uk": RetirementRule.ONE_SET_COMPLETED,
    "betfair_exchange": RetirementRule.ONE_SET_COMPLETED,
    "matchbook": RetirementRule.ONE_SET_COMPLETED,
}


@dataclass(frozen=True)
class PlayerRatingState:
    tour: str
    player_name: str
    elo_rating: float = 1500.0
    matches_played: int = 0
    last_match_at: datetime | None = None
    last_match_retired: bool = False


@dataclass(frozen=True)
class QuotaAllowance:
    allowed_calls: int
    allowed_credits: int
    reported_remaining: int | None
    reported_used: int | None
    football_ledger_used: int
    tennis_monthly_used: int
    monthly_limit: int
    football_reserve_credits: int
    tennis_monthly_cap: int
    reason: str


def configure_env() -> None:
    load_dotenv(REPO_ROOT / ".env.local", override=False)
    load_dotenv(REPO_ROOT / ".env", override=False)


def _is_local_host(hostname: str | None) -> bool:
    return (hostname or "").strip().lower() in {"localhost", "127.0.0.1", "::1"}


def _enforce_sslmode(db_url: str) -> str:
    parsed = urlparse(db_url)
    if _is_local_host(parsed.hostname):
        return db_url
    params = dict(parse_qsl(parsed.query, keep_blank_values=True))
    if "sslmode" not in params:
        params["sslmode"] = "require"
    return urlunparse(parsed._replace(query=urlencode(params)))


def connect_db(db_url: str | None = None):
    import psycopg

    raw = (db_url or os.getenv("SUPABASE_DB_URL") or "").strip()
    if not raw:
        raise RuntimeError("SUPABASE_DB_URL is not configured")
    return psycopg.connect(_enforce_sslmode(raw), autocommit=False, prepare_threshold=None)


def _quantize(value: float, decimals: int) -> Decimal:
    fmt = "1." + ("0" * decimals)
    return Decimal(str(value)).quantize(Decimal(fmt), rounding=ROUND_HALF_UP)


def parse_utc_timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing UTC timestamp")
    dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_int_header(headers: Mapping[str, str], name: str) -> int | None:
    for key, raw in headers.items():
        if key.lower() == name.lower():
            try:
                val = int(str(raw).strip())
                return val if val >= 0 else None
            except ValueError:
                return None
    return None


def _resolve_tennis_quota_config(env: Mapping[str, str] | None = None) -> tuple[int, int]:
    """Resolve TOA monthly budget & tennis credit cap (capped at <=85 on TOA Free 500)."""
    source = os.environ if env is None else env
    raw_budget = (source.get("THE_ODDS_API_MONTHLY_BUDGET") or "").strip()
    raw_cap = (source.get("TENNIS_MONTHLY_CREDIT_CAP") or "").strip()
    try:
        monthly_limit = int(raw_budget) if raw_budget else THE_ODDS_API_MONTHLY_LIMIT
        if monthly_limit < 50:
            monthly_limit = THE_ODDS_API_MONTHLY_LIMIT
    except ValueError:
        monthly_limit = THE_ODDS_API_MONTHLY_LIMIT
    try:
        tennis_cap = int(raw_cap) if raw_cap else TENNIS_MONTHLY_CREDIT_CAP
        if tennis_cap < 0:
            tennis_cap = TENNIS_MONTHLY_CREDIT_CAP
    except ValueError:
        tennis_cap = TENNIS_MONTHLY_CREDIT_CAP
    if monthly_limit <= THE_ODDS_API_MONTHLY_LIMIT:
        tennis_cap = min(tennis_cap, TENNIS_MONTHLY_CREDIT_CAP)
    return monthly_limit, tennis_cap


def is_supported_tennis_sport(sport_key: str, title: str = "", description: str = "") -> bool:
    """Allow ATP/WTA main-tour singles keys (with or without `_singles`) while blocking doubles/ITF/Challenger/WTA125."""
    if not isinstance(sport_key, str) or not TENNIS_SPORT_KEY_RE.fullmatch(sport_key):
        return False
    lower_key = sport_key.lower()
    if re.search(r"(?:^|_)wta_?125(?:_|$)", lower_key):
        return False
    tokens = set(lower_key.split("_"))
    if tokens & EXCLUDED_TENNIS_TOKENS:
        return False
    if title and EXCLUDED_TENNIS_TITLE_RE.search(title):
        return False
    if description and EXCLUDED_TENNIS_TITLE_RE.search(description):
        return False
    return True


def infer_tour_from_sport_key(sport_key: str) -> str:
    if not is_supported_tennis_sport(sport_key):
        raise ValueError(f"Unsupported tennis sport_key: {sport_key}")
    m = TENNIS_SPORT_KEY_RE.fullmatch(sport_key)
    assert m is not None
    return m.group(1).upper()


def infer_surface(sport_key: str, title: str = "") -> str:
    haystack = f"{sport_key} {title}".lower()
    if any(tok in haystack for tok in CLAY_TOKENS):
        return "Clay"
    if any(tok in haystack for tok in GRASS_TOKENS):
        return "Grass"
    return "Hard"


def infer_best_of(tour: str, sport_key: str) -> int:
    if tour == "ATP" and any(tok in sport_key.lower() for tok in GRAND_SLAM_TOKENS):
        return 5
    return 3


def compute_residual_quota_budget(
    *,
    reported_remaining: int | None,
    reported_used: int | None = None,
    football_ledger_used: int = 0,
    tennis_monthly_used: int = 0,
    monthly_limit: int | None = None,
    cost_per_call: int = 1,
    max_calls_today: int = MAX_TOURNAMENTS_PER_DAY,
    football_reserve_credits: int = FOOTBALL_RESERVE_CREDITS,
    tennis_monthly_cap: int = TENNIS_MONTHLY_CREDIT_CAP,
) -> QuotaAllowance:
    """Fail-closed residual-quota admission preserving football reserve and tennis monthly cap."""
    if cost_per_call <= 0:
        raise ValueError("cost_per_call must be positive")

    effective_limit = (
        monthly_limit
        if monthly_limit is not None and monthly_limit > 0
        else (
            reported_used + reported_remaining
            if reported_used is not None and reported_remaining is not None and (reported_used + reported_remaining) > 0
            else max(THE_ODDS_API_MONTHLY_LIMIT, reported_remaining or 0)
        )
    )

    if reported_remaining is None:
        return QuotaAllowance(
            allowed_calls=0,
            allowed_credits=0,
            reported_remaining=None,
            reported_used=reported_used,
            football_ledger_used=football_ledger_used,
            tennis_monthly_used=tennis_monthly_used,
            monthly_limit=effective_limit,
            football_reserve_credits=football_reserve_credits,
            tennis_monthly_cap=tennis_monthly_cap,
            reason="MISSING_REMAINING_CREDITS",
        )

    tennis_headroom = max(0, tennis_monthly_cap - max(0, tennis_monthly_used))
    live_reserve_headroom = max(0, reported_remaining - football_reserve_credits)
    local_remaining = max(0, effective_limit - max(0, football_ledger_used) - max(0, tennis_monthly_used))
    local_reserve_headroom = max(0, local_remaining - football_reserve_credits)
    reserve_headroom = min(live_reserve_headroom, local_reserve_headroom)
    allowed_credits = min(tennis_headroom, reserve_headroom)
    allowed_calls = min(max(0, max_calls_today), allowed_credits // cost_per_call)

    if tennis_headroom < cost_per_call:
        reason = "TENNIS_MONTHLY_CAP_REACHED"
    elif reserve_headroom < cost_per_call:
        reason = "FOOTBALL_RESERVE_REACHED"
    elif allowed_calls == 0:
        reason = "DAILY_CAP_ZERO"
    else:
        reason = "ALLOWED"

    return QuotaAllowance(
        allowed_calls=allowed_calls,
        allowed_credits=allowed_credits,
        reported_remaining=reported_remaining,
        reported_used=reported_used,
        football_ledger_used=football_ledger_used,
        tennis_monthly_used=tennis_monthly_used,
        monthly_limit=effective_limit,
        football_reserve_credits=football_reserve_credits,
        tennis_monthly_cap=tennis_monthly_cap,
        reason=reason,
    )


def _read_monthly_quota_usage(conn) -> tuple[int, int, int | None]:
    """Read football usage (SELECT only) and tennis usage for the current UTC month."""
    with conn.transaction():
        row = conn.execute(
            """
            WITH utc AS (SELECT date_trunc('month', clock_timestamp() AT TIME ZONE 'UTC')::date AS m)
            SELECT
              COALESCE((SELECT SUM(cost_units) FROM public.api_quota_ledger, utc
                        WHERE provider = 'the_odds_api' AND month_key = utc.m), 0),
              COALESCE((SELECT SUM(cost_units) FROM public.salmo_tennis_quota_ledger, utc
                        WHERE provider = 'the_odds_api' AND month_key = utc.m), 0),
              (SELECT reported_limit FROM public.api_quota_ledger, utc
               WHERE provider = 'the_odds_api' AND month_key = utc.m AND reported_limit IS NOT NULL
               ORDER BY created_at DESC LIMIT 1)
            """
        ).fetchone()
    return int(row[0]), int(row[1]), (int(row[2]) if row[2] is not None else None)


def _record_tennis_quota(
    conn,
    *,
    endpoint: str,
    run_id: str,
    cost_units: int,
    http_status: int | None,
    reported_used: int | None,
    reported_remaining: int | None,
) -> None:
    if conn is None:
        return
    with conn.transaction():
        conn.execute(
            """
            INSERT INTO public.salmo_tennis_quota_ledger (
              provider, endpoint, month_key, run_id, cost_units, http_status, reported_used, reported_remaining
            )
            VALUES (
              'the_odds_api',
              %s,
              date_trunc('month', clock_timestamp() AT TIME ZONE 'UTC')::date,
              %s::uuid,
              %s,
              %s,
              %s,
              %s
            )
            """,
            (endpoint, run_id, cost_units, http_status, reported_used, reported_remaining),
        )


def _http_get_the_odds_api(
    endpoint: str,
    api_key: str,
    params: dict[str, Any] | None = None,
    *,
    http_get: Callable[..., Any] = httpx.get,
) -> tuple[Any, int, int | None, int | None]:
    req_params = {**(params or {}), "apiKey": api_key}
    resp = http_get(
        f"{THE_ODDS_API_BASE}{endpoint}",
        params=req_params,
        headers={"Accept": "application/json"},
        timeout=httpx.Timeout(30, connect=8),
        follow_redirects=False,
    )
    reported_used = _parse_int_header(resp.headers, "x-requests-used")
    reported_remaining = _parse_int_header(resp.headers, "x-requests-remaining")
    if resp.status_code != 200:
        snippet = re.sub(r"apiKey=[^&\s\"']+", "apiKey=REDACTED", resp.text or "")[:200]
        raise RuntimeError(f"The Odds API {endpoint} HTTP {resp.status_code}: {snippet}")
    return resp.json(), resp.status_code, reported_used, reported_remaining


def discover_tennis_tournaments(
    api_key: str,
    *,
    http_get: Callable[..., Any] = httpx.get,
    conn=None,
    run_id: str | None = None,
    record_zero_cost: bool = True,
) -> tuple[list[dict[str, str]], int | None, int | None]:
    """Zero-credit GET /v4/sports discovery for active ATP & WTA main-tour singles."""
    payload, status_code, rep_used, rep_rem = _http_get_the_odds_api("/sports", api_key, http_get=http_get)
    if record_zero_cost and conn is not None and run_id:
        _record_tennis_quota(
            conn,
            endpoint="/sports",
            run_id=run_id,
            cost_units=0,
            http_status=status_code,
            reported_used=rep_used,
            reported_remaining=rep_rem,
        )
    if not isinstance(payload, list):
        raise RuntimeError("Unexpected /v4/sports schema")

    tournaments: list[dict[str, str]] = []
    for item in payload:
        if not isinstance(item, dict) or item.get("active") is not True:
            continue
        key = item.get("key")
        raw_title = str(item.get("title") or "").strip()
        raw_desc = str(item.get("description") or "").strip()
        if not isinstance(key, str) or not is_supported_tennis_sport(key, raw_title, raw_desc):
            continue
        tour = infer_tour_from_sport_key(key)
        title = raw_title or raw_desc or key
        tournaments.append(
            {
                "sport_key": key,
                "tour": tour,
                "title": title,
                "surface": infer_surface(key, title),
                "best_of": str(infer_best_of(tour, key)),
            }
        )

    tournaments.sort(
        key=lambda t: (
            0 if any(gs in t["sport_key"] for gs in GRAND_SLAM_TOKENS) else 1,
            t["tour"],
            t["sport_key"],
        )
    )
    return tournaments, rep_used, rep_rem


def fetch_tournament_events_zero_credit(
    sport_key: str,
    api_key: str,
    *,
    http_get: Callable[..., Any] = httpx.get,
) -> tuple[list[dict[str, Any]], int | None, int | None]:
    """Zero-credit GET /v4/sports/{sport_key}/events pre-flight filter."""
    payload, _, rep_used, rep_rem = _http_get_the_odds_api(f"/sports/{sport_key}/events", api_key, http_get=http_get)
    if not isinstance(payload, list):
        return [], rep_used, rep_rem
    return [e for e in payload if isinstance(e, dict)], rep_used, rep_rem


def _net_odds_for_book(book_key: str, raw_price: float) -> float:
    if book_key in EXCHANGE_BOOKS:
        return 1.0 + (raw_price - 1.0) * (1.0 - COMMISSION_RATE)
    return raw_price


def _extract_two_way_h2h(bookmaker: dict[str, Any], player_a: str, player_b: str) -> tuple[float, float, str | None] | None:
    markets = bookmaker.get("markets")
    if not isinstance(markets, list):
        return None
    for mkt in markets:
        if not isinstance(mkt, dict) or mkt.get("key") != "h2h":
            continue
        outcomes = mkt.get("outcomes")
        if not isinstance(outcomes, list):
            continue
        prices: dict[str, float] = {}
        for out in outcomes:
            if not isinstance(out, dict):
                continue
            name = str(out.get("name") or "").strip()
            price = out.get("price")
            if isinstance(price, bool) or not isinstance(price, (int, float)) or not isfinite(price) or price <= 1.0:
                continue
            prices[name.casefold()] = float(price)
        pa = prices.get(player_a.casefold())
        pb = prices.get(player_b.casefold())
        if pa is not None and pb is not None:
            ts = mkt.get("last_update") or bookmaker.get("last_update")
            return pa, pb, (str(ts) if isinstance(ts, str) else None)
    return None


def _load_player_ratings(conn, pairs: Sequence[tuple[str, str]]) -> dict[tuple[str, str], PlayerRatingState]:
    if conn is None or not pairs:
        return {}
    tours = sorted({t for t, _ in pairs})
    names = sorted({n for _, n in pairs})
    with conn.transaction():
        rows = conn.execute(
            """
            SELECT tour, player_name, elo_rating, matches_played, last_match_at, last_match_retired
            FROM public.salmo_tennis_player_ratings
            WHERE tour = ANY(%s) AND player_name = ANY(%s)
            """,
            (tours, names),
        ).fetchall()
    out: dict[tuple[str, str], PlayerRatingState] = {}
    for tour, name, elo, played, last_at, retired in rows:
        last_utc = None
        if last_at is not None:
            last_utc = last_at.replace(tzinfo=timezone.utc) if last_at.tzinfo is None else last_at.astimezone(timezone.utc)
        out[(str(tour), str(name))] = PlayerRatingState(
            tour=str(tour),
            player_name=str(name),
            elo_rating=float(elo),
            matches_played=int(played),
            last_match_at=last_utc,
            last_match_retired=bool(retired),
        )
    return out


def _player_history(state: PlayerRatingState) -> PlayerHistory:
    return PlayerHistory(
        last_retired_at=state.last_match_at if state.last_match_retired else None,
        last_completed_at=state.last_match_at if (state.last_match_at and not state.last_match_retired) else None,
        last_completed_minutes=None,
    )


def evaluate_tournament_events(
    events: Sequence[dict[str, Any]],
    *,
    tour: str,
    sport_key: str,
    tournament_name: str,
    surface: str,
    best_of: int,
    ratings_map: Mapping[tuple[str, str], PlayerRatingState],
    now_utc: datetime,
    horizon_days: int = DEFAULT_HORIZON_DAYS,
    existing_pending_events: set[str] | frozenset[str] = frozenset(),
    book_rules: Mapping[str, RetirementRule] = PHASE9B_BOOK_RULES,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Evaluate raw The Odds API events with Pinnacle Power De-Vig and Cold-Start Elo Guard."""
    stats: dict[str, int] = {
        "events_seen": 0,
        "skipped_window": 0,
        "skipped_existing_pending": 0,
        "skipped_no_pinnacle": 0,
        "rejected_guards": 0,
        "selected": 0,
        "warming_up": 0,
        "active_elo": 0,
    }
    candidates: list[dict[str, Any]] = []
    min_start = now_utc + timedelta(minutes=MIN_PREMATCH_LEAD_MINUTES)
    max_start = now_utc + timedelta(days=horizon_days)
    max_quote_age = now_utc - timedelta(days=14)
    max_future_skew = now_utc + timedelta(minutes=5)

    for ev in events:
        if not isinstance(ev, dict):
            continue
        stats["events_seen"] += 1
        event_id = str(ev.get("id") or "").strip()
        player_a = str(ev.get("home_team") or "").strip()
        player_b = str(ev.get("away_team") or "").strip()
        raw_start = ev.get("commence_time")
        if not event_id or not player_a or not player_b or player_a == player_b or not isinstance(raw_start, str):
            continue
        try:
            starts_at = parse_utc_timestamp(raw_start)
        except ValueError:
            continue
        if not (min_start < starts_at < max_start):
            stats["skipped_window"] += 1
            continue
        if event_id in existing_pending_events:
            stats["skipped_existing_pending"] += 1
            continue

        bookmakers = ev.get("bookmakers")
        if not isinstance(bookmakers, list) or not bookmakers:
            stats["skipped_no_pinnacle"] += 1
            continue

        pin_pair: tuple[float, float, str | None] | None = None
        for bm in bookmakers:
            if isinstance(bm, dict) and str(bm.get("key") or "").strip().lower() == "pinnacle":
                pin_pair = _extract_two_way_h2h(bm, player_a, player_b)
                break
        if pin_pair is None:
            stats["skipped_no_pinnacle"] += 1
            continue

        pin_a, pin_b, _ = pin_pair
        try:
            p_sharp_a, p_sharp_b = power_devig(pin_a, pin_b)
        except ValueError:
            stats["skipped_no_pinnacle"] += 1
            continue

        ra = ratings_map.get((tour, player_a), PlayerRatingState(tour=tour, player_name=player_a))
        rb = ratings_map.get((tour, player_b), PlayerRatingState(tour=tour, player_name=player_b))

        elo_engine = SurfaceElo(tour, blend=False, rust_points=0.0, convert_bo5=False)
        elo_engine.players[player_a] = Player(overall=ra.elo_rating, n=ra.matches_played)
        elo_engine.players[player_b] = Player(overall=rb.elo_rating, n=rb.matches_played)
        forecast = elo_engine.forecast(
            Fixture(
                tour=tour,
                day=starts_at.date(),
                surface=surface,
                best_of=best_of,
                a=player_a,
                b=player_b,
                event=sport_key,
                round="R32",
                match_id=event_id,
            )
        )
        p_elo_a = forecast.p
        p_elo_b = 1.0 - p_elo_a

        hist_a = _player_history(ra)
        hist_b = _player_history(rb)

        best_pick: dict[str, Any] | None = None
        saw_candidate_quote = False

        for bm in bookmakers:
            if not isinstance(bm, dict):
                continue
            book_key = str(bm.get("key") or "").strip().lower()
            if not book_key or book_key == "pinnacle":
                continue
            parsed_quote = _extract_two_way_h2h(bm, player_a, player_b)
            if parsed_quote is None:
                continue
            raw_a, raw_b, raw_quoted_at = parsed_quote
            try:
                quoted_at = parse_utc_timestamp(raw_quoted_at) if raw_quoted_at else now_utc
            except ValueError:
                quoted_at = now_utc
            if quoted_at >= starts_at or quoted_at < max_quote_age or quoted_at > max_future_skew:
                continue

            saw_candidate_quote = True
            for side_name, raw_price, p_elo_side, p_sharp_side in (
                (player_a, raw_a, p_elo_a, p_sharp_a),
                (player_b, raw_b, p_elo_b, p_sharp_b),
            ):
                net_price = _net_odds_for_book(book_key, raw_price)
                if net_price <= 1.0:
                    continue
                ev_raw = expected_value(p_sharp_side, net_price)

                q_soft_odds = _quantize(net_price, 6)
                q_elo_prob = _quantize(p_elo_side, 12)
                q_sharp_prob = _quantize(p_sharp_side, 12)
                q_ev_pct = _quantize(ev_raw, 8)
                q_sharp_fair_odds = _quantize(sharp_fair_odds(float(q_sharp_prob)), 6)

                passed, reasons, meta = evaluate_tennis_signal(
                    ev_pct=float(q_ev_pct),
                    best_soft_odds=float(q_soft_odds),
                    p_elo=float(q_elo_prob),
                    p_sharp=float(q_sharp_prob),
                    soft_book=book_key,
                    match_at=starts_at,
                    a=hist_a,
                    b=hist_b,
                    book_rules=book_rules,
                    matches_played_a=ra.matches_played,
                    matches_played_b=rb.matches_played,
                )
                if not passed:
                    continue

                rule_enum = RetirementRule(meta["soft_rule"])
                payload_str = canonical_payload(
                    tour=tour,
                    surface=surface,
                    best_of=best_of,
                    retirement_rule=rule_enum,
                    event_id=event_id,
                    player_a=player_a,
                    player_b=player_b,
                    selection=side_name,
                    soft_book=book_key,
                    soft_odds=q_soft_odds,
                    elo_prob=q_elo_prob,
                    sharp_prob=q_sharp_prob,
                    ev_pct=q_ev_pct,
                    quoted_at=quoted_at,
                    starts_at=starts_at,
                )
                digest_hex = seal_hash(
                    tour=tour,
                    surface=surface,
                    best_of=best_of,
                    retirement_rule=rule_enum,
                    event_id=event_id,
                    player_a=player_a,
                    player_b=player_b,
                    selection=side_name,
                    soft_book=book_key,
                    soft_odds=q_soft_odds,
                    elo_prob=q_elo_prob,
                    sharp_prob=q_sharp_prob,
                    ev_pct=q_ev_pct,
                    quoted_at=quoted_at,
                    starts_at=starts_at,
                )

                candidate = {
                    "tour": tour,
                    "sport_key": sport_key,
                    "tournament_name": tournament_name,
                    "event_id": event_id,
                    "player_a": player_a,
                    "player_b": player_b,
                    "selection": side_name,
                    "surface": surface,
                    "best_of": best_of,
                    "market": "h2h",
                    "retirement_rule": rule_enum.value,
                    "soft_book": book_key,
                    "soft_odds": q_soft_odds,
                    "sharp_book": "pinnacle",
                    "elo_prob": q_elo_prob,
                    "sharp_prob": q_sharp_prob,
                    "sharp_fair_odds": q_sharp_fair_odds,
                    "ev_pct": q_ev_pct,
                    "elo_status": meta["elo_status"],
                    "player_a_matches": ra.matches_played,
                    "player_b_matches": rb.matches_played,
                    "quoted_at": quoted_at,
                    "starts_at": starts_at,
                    "model_version": VERSION,
                    "seal_payload": payload_str,
                    "seal_hash": digest_hex,
                }
                if best_pick is None or (candidate["ev_pct"], candidate["soft_odds"]) > (
                    best_pick["ev_pct"],
                    best_pick["soft_odds"],
                ):
                    best_pick = candidate

        if best_pick is not None:
            candidates.append(best_pick)
            stats["selected"] += 1
            if best_pick["elo_status"] == "WARMING_UP":
                stats["warming_up"] += 1
            else:
                stats["active_elo"] += 1
        elif saw_candidate_quote:
            stats["rejected_guards"] += 1

    return candidates, stats


def _insert_tennis_pick(conn, pick: Mapping[str, Any]) -> tuple[str, str] | None:
    with conn.transaction():
        row = conn.execute(
            """
            INSERT INTO public.salmo_tennis_picks_ledger (
              tour, sport_key, tournament_name, event_id, player_a, player_b, selection,
              surface, best_of, market, retirement_rule, soft_book, soft_odds, sharp_book,
              elo_prob, sharp_prob, sharp_fair_odds, ev_pct, elo_status,
              player_a_matches, player_b_matches, quoted_at, starts_at, model_version,
              seal_payload, seal_hash
            )
            VALUES (
              %(tour)s, %(sport_key)s, %(tournament_name)s, %(event_id)s, %(player_a)s, %(player_b)s, %(selection)s,
              %(surface)s, %(best_of)s, %(market)s, %(retirement_rule)s, %(soft_book)s, %(soft_odds)s, %(sharp_book)s,
              %(elo_prob)s, %(sharp_prob)s, %(sharp_fair_odds)s, %(ev_pct)s, %(elo_status)s,
              %(player_a_matches)s, %(player_b_matches)s, %(quoted_at)s, %(starts_at)s, %(model_version)s,
              %(seal_payload)s, %(seal_hash)s
            )
            ON CONFLICT DO NOTHING
            RETURNING pick_id::text, seal_hash
            """,
            pick,
        ).fetchone()
    return (row[0], row[1]) if row else None


def parse_the_odds_api_tennis_score(
    records: Sequence[dict[str, Any]],
    *,
    event_id: str,
    player_a: str,
    player_b: str,
    starts_at: datetime,
) -> dict[str, Any] | None:
    """Strictly parse completed tennis match winner & sets from The Odds API /scores."""
    matched_rec: dict[str, Any] | None = None
    for rec in records:
        if not isinstance(rec, dict):
            continue
        if str(rec.get("id") or "").strip() == event_id:
            matched_rec = rec
            break

    if matched_rec is None:
        for rec in records:
            if not isinstance(rec, dict):
                continue
            rh = str(rec.get("home_team") or "").strip().casefold()
            ra = str(rec.get("away_team") or "").strip().casefold()
            raw_ts = rec.get("commence_time")
            if rh != player_a.casefold() or ra != player_b.casefold() or not isinstance(raw_ts, str):
                continue
            try:
                ko = parse_utc_timestamp(raw_ts)
            except ValueError:
                continue
            if abs((ko - starts_at).total_seconds()) <= 6 * 3600:
                matched_rec = rec
                break

    if matched_rec is None:
        return None

    status_hint = str(matched_rec.get("status") or matched_rec.get("match_status") or "").strip().upper()
    if status_hint in {"W/O", "WALKOVER", "CANCELLED", "CANCELED", "VOID"}:
        return {"match_status": "W/O", "winner": None, "sets_completed": 0, "score_summary": "W/O", "retired": None}

    if matched_rec.get("completed") is not True:
        return None

    raw_scores = matched_rec.get("scores")
    if not isinstance(raw_scores, list) or len(raw_scores) < 2:
        return None

    score_a: int | None = None
    score_b: int | None = None
    for entry in raw_scores:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip().casefold()
        val_raw = entry.get("score")
        if isinstance(val_raw, bool) or val_raw is None:
            continue
        try:
            score_val = int(str(val_raw).strip())
        except ValueError:
            continue
        if score_val < 0:
            continue
        if name == player_a.casefold():
            score_a = score_val
        elif name == player_b.casefold():
            score_b = score_val

    if score_a is not None and score_b is not None and status_hint in {"RET", "RETIRED"} and score_a == 0 and score_b == 0:
        return {
            "match_status": "RET",
            "winner": None,
            "sets_completed": 0,
            "score_summary": "0-0 RET",
            "retired": None,
        }

    if score_a is None or score_b is None or score_a == score_b:
        return None

    winner = player_a if score_a > score_b else player_b
    loser = player_b if winner == player_a else player_a
    sets_completed = score_a + score_b
    if status_hint in {"RET", "RETIRED"}:
        return {
            "match_status": "RET",
            "winner": winner,
            "sets_completed": sets_completed,
            "score_summary": f"{score_a}-{score_b} RET",
            "retired": loser,
        }
    return {
        "match_status": "COMPLETED",
        "winner": winner,
        "sets_completed": sets_completed,
        "score_summary": f"{score_a}-{score_b}",
        "retired": None,
    }


def apply_organic_elo_update(
    conn,
    *,
    tour: str,
    player_a: str,
    player_b: str,
    winner: str | None,
    match_status: str,
    retired: str | None,
    match_at: datetime,
) -> dict[str, Any]:
    """Update `salmo_tennis_player_ratings` organically with Plain Overall Elo (Phase 9A default)."""
    if match_status == "W/O":
        return {"updated": False, "reason": "WALKOVER"}
    if match_status not in {"COMPLETED", "RET"} or winner not in {player_a, player_b}:
        raise ValueError("Invalid organic Elo settlement inputs")

    rows = conn.execute(
        """
        SELECT player_name, elo_rating, matches_played
        FROM public.salmo_tennis_player_ratings
        WHERE tour = %s AND player_name = ANY(%s)
        FOR UPDATE
        """,
        (tour, [player_a, player_b]),
    ).fetchall()
    existing = {str(name): (float(elo), int(n)) for name, elo, n in rows}

    elo_a, n_a = existing.get(player_a, (1500.0, 0))
    elo_b, n_b = existing.get(player_b, (1500.0, 0))

    p_a = 1.0 / (1.0 + 10.0 ** (-(elo_a - elo_b) / 400.0))
    p_b = 1.0 - p_a
    k_a = k_factor(n_a)
    k_b = k_factor(n_b)

    if match_status == "COMPLETED":
        new_elo_a = round(elo_a + k_a * ((1.0 if winner == player_a else 0.0) - p_a), 4)
        new_elo_b = round(elo_b + k_b * ((1.0 if winner == player_b else 0.0) - p_b), 4)
    else:
        # Phase 9A rule: RET counts as played and moves neither rating.
        new_elo_a = round(elo_a, 4)
        new_elo_b = round(elo_b, 4)

    for pname, new_elo, new_n in (
        (player_a, new_elo_a, n_a + 1),
        (player_b, new_elo_b, n_b + 1),
    ):
        conn.execute(
            """
            INSERT INTO public.salmo_tennis_player_ratings (
              tour, player_name, elo_rating, matches_played, last_match_at, last_match_retired, updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, clock_timestamp())
            ON CONFLICT (tour, player_name) DO UPDATE SET
              elo_rating = EXCLUDED.elo_rating,
              matches_played = EXCLUDED.matches_played,
              last_match_retired = CASE
                WHEN public.salmo_tennis_player_ratings.last_match_at IS NULL
                  OR EXCLUDED.last_match_at >= public.salmo_tennis_player_ratings.last_match_at
                THEN EXCLUDED.last_match_retired
                ELSE public.salmo_tennis_player_ratings.last_match_retired
              END,
              last_match_at = GREATEST(COALESCE(public.salmo_tennis_player_ratings.last_match_at, EXCLUDED.last_match_at), EXCLUDED.last_match_at),
              updated_at = clock_timestamp()
            """,
            (tour, pname, new_elo, new_n, match_at, pname == retired),
        )

    return {
        "updated": True,
        "player_a": {"name": player_a, "elo": new_elo_a, "matches_played": n_a + 1},
        "player_b": {"name": player_b, "elo": new_elo_b, "matches_played": n_b + 1},
    }


def run_tennis_scan(
    conn,
    *,
    api_key: str | None,
    dry_run: bool = False,
    days: int = DEFAULT_HORIZON_DAYS,
    max_tournaments: int = MAX_TOURNAMENTS_PER_DAY,
    http_get: Callable[..., Any] = httpx.get,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or datetime.now(timezone.utc)
    run_id = str(uuid4())
    report: dict[str, Any] = {
        "mode": "scan",
        "dry_run": dry_run,
        "run_id": run_id,
        "oddspapi_requests": 0,
        "tournaments_discovered": [],
        "tournaments_scanned": [],
        "credits_spent": 0,
        "inserted_count": 0,
        "inserted": [],
        "candidate_count": 0,
        "quota": None,
        "status": "ok",
    }

    if not api_key:
        report["status"] = "dry_run_no_api_key" if dry_run else "no_api_key"
        return report

    tournaments, rep_used, rep_rem = discover_tennis_tournaments(
        api_key,
        http_get=http_get,
        conn=(None if dry_run else conn),
        run_id=run_id,
        record_zero_cost=not dry_run,
    )
    report["tournaments_discovered"] = [t["sport_key"] for t in tournaments]

    if conn is not None:
        fb_used, tn_used, db_limit = _read_monthly_quota_usage(conn)
    else:
        fb_used, tn_used, db_limit = 0, 0, None

    monthly_limit_cfg, tennis_cap_cfg = _resolve_tennis_quota_config()
    allowance = compute_residual_quota_budget(
        reported_remaining=rep_rem,
        reported_used=rep_used,
        football_ledger_used=fb_used,
        tennis_monthly_used=tn_used,
        monthly_limit=db_limit or monthly_limit_cfg,
        cost_per_call=1,
        max_calls_today=min(max_tournaments, MAX_TOURNAMENTS_PER_DAY),
        tennis_monthly_cap=tennis_cap_cfg,
    )
    report["quota"] = {
        "allowed_calls": allowance.allowed_calls,
        "reported_remaining": allowance.reported_remaining,
        "football_ledger_used": allowance.football_ledger_used,
        "tennis_monthly_used": allowance.tennis_monthly_used,
        "football_reserve_credits": FOOTBALL_RESERVE_CREDITS,
        "tennis_monthly_cap": tennis_cap_cfg,
        "reason": allowance.reason,
    }

    if not tournaments or allowance.allowed_calls <= 0:
        report["status"] = "no_active_tournaments" if not tournaments else f"quota_guarded:{allowance.reason}"
        return report

    existing_pending: set[str] = set()
    if conn is not None:
        with conn.transaction():
            pending_rows = conn.execute(
                "SELECT event_id FROM public.salmo_tennis_picks_ledger WHERE settlement_status = 'PENDING'"
            ).fetchall()
            existing_pending = {str(r[0]) for r in pending_rows}

    min_start = now + timedelta(minutes=MIN_PREMATCH_LEAD_MINUTES)
    max_start = now + timedelta(days=days)
    tournaments_needed: list[dict[str, str]] = []
    for t in tournaments:
        try:
            events_meta, rep_used, rep_rem = fetch_tournament_events_zero_credit(
                t["sport_key"], api_key, http_get=http_get
            )
        except RuntimeError:
            continue
        has_unsealed = False
        for ev in events_meta:
            eid = str(ev.get("id") or "").strip()
            raw_ts = ev.get("commence_time")
            if not eid or eid in existing_pending or not isinstance(raw_ts, str):
                continue
            try:
                starts_at = parse_utc_timestamp(raw_ts)
            except ValueError:
                continue
            if min_start < starts_at < max_start:
                has_unsealed = True
                break
        if has_unsealed:
            tournaments_needed.append(t)
        if len(tournaments_needed) >= allowance.allowed_calls:
            break

    report["tournaments_eligible"] = [t["sport_key"] for t in tournaments_needed]

    if dry_run:
        report["status"] = "dry_run_0_credits"
        return report

    for t in tournaments_needed:
        if conn is not None:
            fb_used, tn_used, db_limit = _read_monthly_quota_usage(conn)
        else:
            fb_used, tn_used, db_limit = 0, report["credits_spent"], None

        step_allowance = compute_residual_quota_budget(
            reported_remaining=rep_rem,
            reported_used=rep_used,
            football_ledger_used=fb_used,
            tennis_monthly_used=tn_used,
            monthly_limit=db_limit or monthly_limit_cfg,
            cost_per_call=1,
            max_calls_today=1,
            tennis_monthly_cap=tennis_cap_cfg,
        )
        if step_allowance.allowed_calls < 1:
            report["status"] = f"stopped_mid_scan:{step_allowance.reason}"
            break

        endpoint = f"/sports/{t['sport_key']}/odds"
        payload, status_code, rep_used, rep_rem = _http_get_the_odds_api(
            endpoint,
            api_key,
            {"regions": "eu", "markets": "h2h", "oddsFormat": "decimal"},
            http_get=http_get,
        )
        report["credits_spent"] += 1
        report["tournaments_scanned"].append(t["sport_key"])
        _record_tennis_quota(
            conn,
            endpoint=endpoint,
            run_id=run_id,
            cost_units=1,
            http_status=status_code,
            reported_used=rep_used,
            reported_remaining=rep_rem,
        )
        if not isinstance(payload, list):
            continue

        pairs: list[tuple[str, str]] = []
        for ev in payload:
            if isinstance(ev, dict):
                pa = str(ev.get("home_team") or "").strip()
                pb = str(ev.get("away_team") or "").strip()
                if pa:
                    pairs.append((t["tour"], pa))
                if pb:
                    pairs.append((t["tour"], pb))
        ratings_map = _load_player_ratings(conn, pairs)

        picks, ev_stats = evaluate_tournament_events(
            payload,
            tour=t["tour"],
            sport_key=t["sport_key"],
            tournament_name=t["title"],
            surface=t["surface"],
            best_of=int(t["best_of"]),
            ratings_map=ratings_map,
            now_utc=now,
            horizon_days=days,
            existing_pending_events=existing_pending,
        )
        report["candidate_count"] += len(picks)
        for pick in picks:
            saved = _insert_tennis_pick(conn, pick) if conn is not None else None
            if saved:
                existing_pending.add(pick["event_id"])
                report["inserted_count"] += 1
                report["inserted"].append(
                    {
                        "pick_id": saved[0],
                        "seal_hash": saved[1],
                        "tour": pick["tour"],
                        "event_id": pick["event_id"],
                        "match": f"{pick['player_a']} vs {pick['player_b']}",
                        "selection": pick["selection"],
                        "soft_book": pick["soft_book"],
                        "soft_odds": float(pick["soft_odds"]),
                        "ev_pct": float(pick["ev_pct"]),
                        "elo_status": pick["elo_status"],
                    }
                )

    return report


def run_tennis_settlement(
    conn,
    *,
    api_key: str | None,
    dry_run: bool = False,
    http_get: Callable[..., Any] = httpx.get,
    now_utc: datetime | None = None,
) -> dict[str, Any]:
    now = now_utc or datetime.now(timezone.utc)
    run_id = str(uuid4())
    report: dict[str, Any] = {
        "mode": "settle",
        "dry_run": dry_run,
        "run_id": run_id,
        "oddspapi_requests": 0,
        "eligible_pending": 0,
        "settled_count": 0,
        "elo_updates": 0,
        "credits_spent": 0,
        "status": "ok",
    }
    if conn is None:
        report["status"] = "dry_run_no_db" if dry_run else "no_db"
        return report

    with conn.transaction():
        overdue = conn.execute(
            """
            SELECT pick_id::text, tour, sport_key, event_id, player_a, player_b, selection,
                   retirement_rule, soft_odds, starts_at
            FROM public.salmo_tennis_picks_ledger
            WHERE settlement_status = 'PENDING'
              AND starts_at <= LEAST(%s::timestamptz, clock_timestamp()) - interval '2 hours'
            ORDER BY starts_at, pick_id
            """,
            (now,),
        ).fetchall()

    report["eligible_pending"] = len(overdue)
    if not overdue:
        report["status"] = "zero_overdue_pending"
        return report

    if dry_run or not api_key:
        report["status"] = "dry_run_0_credits" if dry_run else "no_api_key"
        return report

    # Zero-credit /sports gives live x-requests-remaining header before /scores calls.
    _, rep_used, rep_rem = discover_tennis_tournaments(
        api_key,
        http_get=http_get,
        conn=conn,
        run_id=run_id,
        record_zero_cost=True,
    )

    by_sport: dict[str, list[tuple[Any, ...]]] = {}
    for row in overdue:
        by_sport.setdefault(str(row[2]), []).append(row)

    monthly_limit_cfg, tennis_cap_cfg = _resolve_tennis_quota_config()
    for sport_key, sport_rows in by_sport.items():
        fb_used, tn_used, db_limit = _read_monthly_quota_usage(conn)
        allowance = compute_residual_quota_budget(
            reported_remaining=rep_rem,
            reported_used=rep_used,
            football_ledger_used=fb_used,
            tennis_monthly_used=tn_used,
            monthly_limit=db_limit or monthly_limit_cfg,
            cost_per_call=2,
            max_calls_today=1,
            tennis_monthly_cap=tennis_cap_cfg,
        )
        if allowance.allowed_calls < 1:
            report["status"] = f"stopped_settle_quota:{allowance.reason}"
            break

        endpoint = f"/sports/{sport_key}/scores/"
        records, status_code, rep_used, rep_rem = _http_get_the_odds_api(
            endpoint,
            api_key,
            {"daysFrom": 3},
            http_get=http_get,
        )
        report["credits_spent"] += 2
        _record_tennis_quota(
            conn,
            endpoint=endpoint,
            run_id=run_id,
            cost_units=2,
            http_status=status_code,
            reported_used=rep_used,
            reported_remaining=rep_rem,
        )
        if not isinstance(records, list):
            continue

        for pick_id, tour, _, event_id, player_a, player_b, selection, rule_str, soft_odds, starts_at in sport_rows:
            starts_utc = starts_at.replace(tzinfo=timezone.utc) if starts_at.tzinfo is None else starts_at.astimezone(timezone.utc)
            parsed = parse_the_odds_api_tennis_score(
                records,
                event_id=str(event_id),
                player_a=str(player_a),
                player_b=str(player_b),
                starts_at=starts_utc,
            )
            if parsed is None:
                continue

            try:
                outcome = settle(
                    str(selection),
                    str(player_a),
                    str(player_b),
                    parsed["winner"],
                    status=parsed["match_status"],
                    retirement_rule=RetirementRule(str(rule_str)),
                    sets_completed=parsed["sets_completed"],
                )
            except ValueError as exc:
                logger.warning("Skipping ambiguous tennis settlement %s: %s", pick_id, exc)
                continue

            soft_odds_d = Decimal(str(soft_odds))
            if outcome == "WIN":
                pnl_d = (soft_odds_d - Decimal("1")).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
            elif outcome == "LOSS":
                pnl_d = Decimal("-1.000000")
            else:
                pnl_d = Decimal("0.000000")

            with conn.transaction():
                will_update_elo = outcome in {"WIN", "LOSS"} or (
                    parsed["match_status"] == "RET" and parsed["winner"] in {str(player_a), str(player_b)}
                )
                updated = conn.execute(
                    """
                    UPDATE public.salmo_tennis_picks_ledger
                    SET settlement_status = %s,
                        match_status = %s,
                        winner = %s,
                        score_summary = %s,
                        sets_completed = %s,
                        pnl_units = %s,
                        settled_at = clock_timestamp(),
                        elo_updated = %s
                    WHERE pick_id = %s::uuid
                      AND settlement_status = 'PENDING'
                    """,
                    (
                        outcome,
                        parsed["match_status"],
                        parsed["winner"],
                        parsed["score_summary"],
                        parsed["sets_completed"],
                        pnl_d,
                        will_update_elo,
                        pick_id,
                    ),
                ).rowcount
                if updated == 1:
                    report["settled_count"] += 1
                    if will_update_elo:
                        elo_res = apply_organic_elo_update(
                            conn,
                            tour=str(tour),
                            player_a=str(player_a),
                            player_b=str(player_b),
                            winner=parsed["winner"],
                            match_status=parsed["match_status"],
                            retired=parsed["retired"],
                            match_at=starts_utc,
                        )
                        if elo_res.get("updated"):
                            report["elo_updates"] += 1

    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SALMO Tennis Beta Daily Residual-Quota Runner")
    parser.add_argument("--mode", choices=("scan", "settle", "both"), default="both")
    parser.add_argument("--dry-run", action="store_true", help="Zero paid API credits and zero DB writes")
    parser.add_argument("--days", type=int, default=DEFAULT_HORIZON_DAYS, help="Prematch scan horizon (1-7 days)")
    parser.add_argument(
        "--max-tournaments",
        type=int,
        default=MAX_TOURNAMENTS_PER_DAY,
        help="Max tournaments per day (capped at 4)",
    )
    args = parser.parse_args(argv)

    configure_env()
    api_key = (os.getenv("THE_ODDS_API_KEY") or "").strip() or None
    days = min(7, max(1, args.days))
    max_tournaments = min(MAX_TOURNAMENTS_PER_DAY, max(1, args.max_tournaments))

    conn = None
    has_db_url = bool((os.getenv("SUPABASE_DB_URL") or "").strip())
    if has_db_url:
        try:
            conn = connect_db()
        except Exception as exc:
            if not args.dry_run:
                raise
            logger.warning("Dry-run proceeding without DB connection: %s", exc)
            conn = None
    elif not args.dry_run:
        raise RuntimeError("SUPABASE_DB_URL is required unless --dry-run is set")

    monthly_limit_cfg, tennis_cap_cfg = _resolve_tennis_quota_config()
    output: dict[str, Any] = {
        "mode": args.mode,
        "dry_run": args.dry_run,
        "oddspapi_requests": 0,
        "football_reserve_credits": FOOTBALL_RESERVE_CREDITS,
        "the_odds_api_monthly_budget": monthly_limit_cfg,
        "tennis_monthly_credit_cap": tennis_cap_cfg,
        "max_tournaments_per_day": max_tournaments,
    }
    try:
        if args.mode in ("settle", "both"):
            output["settlement"] = run_tennis_settlement(conn, api_key=api_key, dry_run=args.dry_run)
        if args.mode in ("scan", "both"):
            output["scan"] = run_tennis_scan(
                conn,
                api_key=api_key,
                dry_run=args.dry_run,
                days=days,
                max_tournaments=max_tournaments,
            )
    finally:
        if conn is not None:
            conn.close()

    print(json.dumps(output, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
