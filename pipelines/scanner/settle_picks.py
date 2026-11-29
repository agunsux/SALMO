"""SALMO Auto-Settlement & Zero-Quota Pinnacle Closing CLV Verifier."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
from math import isfinite
import os
from pathlib import Path
import sys
import time
from typing import Optional, Tuple
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.scanner.league_registry import LEAGUES
from pipelines.scanner.pricing import SIDES, devig_market, pnl, status
from pipelines.scanner.providers import configure, connect, odds_key, request
from pipelines.scanner.run_7day_scan import MARKET_TO_ID, timestamp


def archive_result(conn, code: str, kickoff: datetime, home: str, away: str):
    """Resolve final score from `archive.matches_canonical` (0 external API calls)."""
    rows = conn.execute(
        """SELECT home_goals, away_goals
           FROM archive.matches_canonical m
           WHERE m.league_code = %s
             AND m.match_date BETWEEN (%s::date - 1) AND (%s::date + 1)
             AND (
               lower(m.home_team_name) = lower(%s)
               OR EXISTS (
                 SELECT 1 FROM archive.team_aliases a
                 WHERE a.league_code = m.league_code AND a.canonical_team_id = m.home_team_id
                   AND lower(a.source_team_name) = lower(%s)
               )
             )
             AND (
               lower(m.away_team_name) = lower(%s)
               OR EXISTS (
                 SELECT 1 FROM archive.team_aliases a
                 WHERE a.league_code = m.league_code AND a.canonical_team_id = m.away_team_id
                   AND lower(a.source_team_name) = lower(%s)
               )
             )""",
        (code, kickoff, kickoff, home, home, away, away),
    ).fetchall()
    return ("FT", rows[0][0], rows[0][1]) if len(rows) == 1 else None


def football_result(records: list, code: str, kickoff: datetime, home: str, away: str, result_id: Optional[int]):
    """Resolve final score from API-Football `/fixtures` daily payload (0 OddsPapi quota)."""
    matches = []
    for r in records:
        f = r.get("fixture") or {}
        t = r.get("teams") or {}
        if (r.get("league") or {}).get("id") != LEAGUES[code].api_football:
            continue
        try:
            f_ko = timestamp(f["date"])
        except (KeyError, ValueError, TypeError):
            continue
        if abs((f_ko - kickoff).total_seconds()) > 7200:
            continue
        if (result_id is not None and f.get("id") == result_id) or (
            result_id is None
            and (
                (t.get("home", {}).get("name", "").casefold(), t.get("away", {}).get("name", "").casefold())
                == (home.casefold(), away.casefold())
            )
        ):
            matches.append(r)
    if len(matches) != 1:
        return None
    r = matches[0]
    short = (r.get("fixture") or {}).get("status", {}).get("short")
    ft = (r.get("score") or {}).get("fulltime") or {}
    if short in ("CANC", "ABD", "AWD"):
        return ("VOID", None, None)
    if short == "FT" and type(ft.get("home")) is int and type(ft.get("away")) is int:
        return ("FT", ft["home"], ft["away"])
    return None


def extract_closing_sharp_prob(
    hist_payload: dict,
    kickoff: datetime,
    market: str,
    line: Optional[float],
    side: str,
    bookmaker: str = "pinnacle",
) -> Optional[float]:
    """
    Extract Pinnacle's last active pre-kickoff odds tick from `/v4/historical-odds` (0 quota cost)
    and return the de-vigged closing fair probability for `(market, line, side)`.
    """
    lookup_line = (-float(line) if (market == "AH" and side == "AWAY" and line is not None) else (float(line) if line is not None else None))
    mid = MARKET_TO_ID.get((market, lookup_line))
    if mid is None:
        return None

    bms = hist_payload.get("bookmakers") or hist_payload.get("bookmakerOdds") or {}
    bm_data = bms.get(bookmaker) or {}
    m_data = (bm_data.get("markets") or {}).get(str(mid)) or {}
    outcomes = m_data.get("outcomes") or {}

    sides = SIDES[market]
    closing_prices = []
    for i in range(len(sides)):
        ticks = ((outcomes.get(str(mid + i)) or {}).get("players") or {}).get("0") or []
        if not isinstance(ticks, list):
            return None
        best_tick: Optional[Tuple[datetime, float]] = None
        for tk in ticks:
            if not isinstance(tk, dict) or tk.get("active") is not True:
                continue
            try:
                ts = timestamp(tk["createdAt"])
                price = float(tk["price"])
            except (KeyError, ValueError, TypeError):
                continue
            if ts < kickoff and isfinite(price) and price > 1.0:
                if best_tick is None or ts >= best_tick[0]:
                    best_tick = (ts, price)
        if best_tick is None:
            return None
        closing_prices.append(best_tick[1])

    if len(closing_prices) != len(sides):
        return None
    fair_probs = devig_market(market, closing_prices)
    return fair_probs[sides.index(side)]


def fetch_zero_quota_closing_clv(
    conn,
    run,
    provider_fixture_id: str,
    kickoff: datetime,
    market: str,
    line: Optional[float],
    side: str,
    best_odds: float,
    hist_cache: dict,
    last_hist_call_ts: list[float],
) -> Tuple[Optional[float], Optional[float]]:
    """
    Pull Pinnacle closing price via GET /v4/historical-odds (0 billable quota on OddsPapi v4,
    enforcing >= 5.2s cooldown between calls) and return `(closing_sharp_prob, clv_pct)`.
    """
    if provider_fixture_id not in hist_cache:
        elapsed = time.monotonic() - last_hist_call_ts[0]
        if last_hist_call_ts[0] > 0 and elapsed < 5.2:
            time.sleep(5.2 - elapsed)
        try:
            payload, _ = request(
                conn,
                "oddspapi",
                "/historical-odds",
                run,
                200,
                {"fixtureId": provider_fixture_id, "bookmakers": "pinnacle"},
                odds_key(),
            )
            hist_cache[provider_fixture_id] = payload
        except RuntimeError:
            hist_cache[provider_fixture_id] = None
        finally:
            last_hist_call_ts[0] = time.monotonic()

    payload = hist_cache.get(provider_fixture_id)
    if not isinstance(payload, dict):
        return None, None
    closing_prob = extract_closing_sharp_prob(payload, kickoff, market, line, side, bookmaker="pinnacle")
    if closing_prob is None or not (0.0 < closing_prob < 1.0):
        return None, None
    clv_pct = round((closing_prob * float(best_odds) - 1.0) * 100.0, 4)
    return round(closing_prob, 10), clv_pct


def main() -> int:
    parser = argparse.ArgumentParser(description="SALMO Prematch Ledger Auto-Settler & Zero-Quota CLV Updater")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--archive-only", action="store_true", help="Do not call API-Football for scores")
    parser.add_argument("--skip-clv", action="store_true", help="Skip zero-quota /v4/historical-odds CLV fetch")
    args = parser.parse_args()

    configure()
    af_key = os.getenv("API_FOOTBALL_KEY") or os.getenv("APIFOOTBALL_KEY")
    allow_football = bool(af_key) and not args.archive_only
    allow_clv = not args.skip_clv and not args.dry_run
    run = uuid4()
    by_date: dict = {}
    hist_cache: dict = {}
    last_hist_call_ts = [0.0]
    stats = defaultdict(int)

    with connect() as conn:
        with conn.transaction():
            rows = conn.execute(
                """SELECT pick_id, provider_fixture_id, league_code, kickoff_utc, home_team, away_team,
                          market, line, selection, best_odds, api_football_fixture_id
                   FROM public.salmo_picks_ledger
                   WHERE settlement_status = 'PENDING'
                     AND kickoff_utc < now() - interval '130 min'
                   ORDER BY kickoff_utc"""
            ).fetchall()

        for pid, pfid, code, ko, h, a, market, line, side, odds, result_id in rows:
            if code not in LEAGUES:
                stats["unmapped"] += 1
                continue
            with conn.transaction():
                res = archive_result(conn, code, ko, h, a)
            if res is None and allow_football and not args.dry_run:
                day = ko.astimezone(timezone.utc).date()
                if day not in by_date:
                    data, _ = request(
                        conn,
                        "api_football",
                        "/fixtures",
                        run,
                        90,
                        {"date": day.isoformat(), "timezone": "UTC"},
                        af_key,
                    )
                    if data.get("errors") or data.get("paging", {}).get("total", 1) > 1:
                        raise RuntimeError("API-Football returned an error or incomplete result page")
                    by_date[day] = data.get("response", [])
                res = football_result(by_date[day], code, ko, h, a, result_id)
            if not res:
                stats["unresolved"] += 1
                continue

            outcome, hg, ag = res
            settled = "VOID" if outcome == "VOID" else status(hg, ag, market, float(line) if line is not None else None, side)
            if args.dry_run:
                stats["would_settle"] += 1
                continue

            closing_prob, clv_pct = (None, None)
            if allow_clv and settled != "VOID" and pfid:
                closing_prob, clv_pct = fetch_zero_quota_closing_clv(
                    conn, run, pfid, ko, market, float(line) if line is not None else None, side, float(odds), hist_cache, last_hist_call_ts
                )
                if clv_pct is not None:
                    stats["clv_verified"] += 1

            with conn.transaction():
                updated = conn.execute(
                    """UPDATE public.salmo_picks_ledger
                       SET settlement_status = %s,
                           final_home_goals = %s,
                           final_away_goals = %s,
                           pnl_units = %s,
                           closing_sharp_prob = %s,
                           clv_pct = %s,
                           settled_at = clock_timestamp()
                       WHERE pick_id = %s AND settlement_status = 'PENDING'""",
                    (settled, hg, ag, pnl(settled, odds), closing_prob, clv_pct, pid),
                ).rowcount
                stats["settled"] += updated

    print(json.dumps({"eligible": len(rows), **stats}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
