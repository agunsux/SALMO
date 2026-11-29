"""
SALMO / HandicapLab — Prematch Ledger Auto-Settlement & Zero-Quota Pinnacle CLV Engine.

- Match scores: Archive (`archive.matches_canonical`) first, then API-Football Free (0 OddsPapi billable calls).
- Closing Line Value (CLV %): OddsPapi `GET /v4/historical-odds` (0 billable quota, >= 5.2s sleep).
- Immutability: Updates ONLY settlement columns once from PENDING -> settled, honoring DB trigger.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from typing import Optional, Tuple
from uuid import uuid4

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from rapidfuzz import fuzz

from pipelines.scanner.league_registry import LEAGUES
from pipelines.scanner.pricing import SIDES, devig_market, pnl, status
from pipelines.scanner.providers import configure, connect, odds_key, request
from pipelines.scanner.run_7day_scan import MARKET_ID_LOOKUP, timestamp


def archive_result(conn, code: str, kickoff: datetime, home: str, away: str):
    rows = conn.execute(
        """
        SELECT home_goals, away_goals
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
          )
        """,
        (code, kickoff, kickoff, home, home, away, away),
    ).fetchall()
    return ("FT", int(rows[0][0]), int(rows[0][1])) if len(rows) == 1 else None


def football_result(records: list, code: str, kickoff: datetime, home: str, away: str, result_id: Optional[int]):
    matches = []
    target_lid = LEAGUES[code].api_football
    for r in records:
        f = r.get("fixture", {})
        t = r.get("teams", {})
        if r.get("league", {}).get("id") != target_lid:
            continue
        try:
            ko = timestamp(f["date"])
        except (KeyError, ValueError, TypeError):
            continue
        if abs((ko - kickoff).total_seconds()) > 3600:
            continue
        if result_id is not None and f.get("id") == result_id:
            matches.append(r)
            continue
        hn = str(t.get("home", {}).get("name", ""))
        an = str(t.get("away", {}).get("name", ""))
        if fuzz.token_sort_ratio(hn.casefold(), home.casefold()) >= 82 and fuzz.token_sort_ratio(
            an.casefold(), away.casefold()
        ) >= 82:
            matches.append(r)

    if len(matches) != 1:
        return None
    r = matches[0]
    s = r["fixture"]["status"]["short"]
    ft = r["score"]["fulltime"]
    if s in ("CANC", "ABD", "PST"):
        return ("VOID", None, None) if s == "CANC" else None
    if s in ("FT", "AET", "PEN") and type(ft.get("home")) is int and type(ft.get("away")) is int:
        return "FT", ft["home"], ft["away"]
    return None


def extract_closing_sharp_prob(
    hist_payload: dict,
    market: str,
    line: Optional[float],
    selection: str,
    kickoff: datetime,
    sharp_book: str = "pinnacle",
) -> Optional[float]:
    """Extract last active pre-kickoff Pinnacle closing odds and compute de-vigged closing probability."""
    if market == "AH" and line is not None:
        base_line = round(-float(line) if selection == "AWAY" else float(line), 2)
    elif line is not None:
        base_line = round(float(line), 2)
    else:
        base_line = None

    mid = MARKET_ID_LOOKUP.get((market, base_line))
    if mid is None:
        return None

    bms = hist_payload.get("bookmakers") or hist_payload.get("bookmakerOdds") or {}
    bm_board = bms.get(sharp_book) or bms.get("pinnacle") or bms.get("pinnacle+30")
    if not isinstance(bm_board, dict):
        return None

    m_data = (bm_board.get("markets") or {}).get(str(mid))
    if not isinstance(m_data, dict):
        return None

    sides = SIDES[market]
    closing_prices = []
    for idx in range(len(sides)):
        oid = str(mid + idx)
        ticks = (m_data.get("outcomes") or {}).get(oid, {}).get("players", {}).get("0")
        if not isinstance(ticks, list):
            return None
        best_tick: Optional[Tuple[datetime, float]] = None
        for tk in ticks:
            if not isinstance(tk, dict) or tk.get("active") is not True:
                continue
            try:
                ts = timestamp(tk["createdAt"])
                pr = float(tk["price"])
            except (KeyError, ValueError, TypeError):
                continue
            if ts < kickoff and pr > 1.0:
                if best_tick is None or ts > best_tick[0]:
                    best_tick = (ts, pr)
        if best_tick is None:
            return None
        closing_prices.append(best_tick[1])

    try:
        fair_probs = devig_market(market, closing_prices)
    except ValueError:
        return None
    side_idx = sides.index(selection)
    return float(fair_probs[side_idx])


def main() -> int:
    parser = argparse.ArgumentParser(description="SALMO Auto-Settlement & Zero-Quota Pinnacle CLV Engine")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--archive-only", action="store_true", help="Skip API-Football calls")
    parser.add_argument("--skip-clv", action="store_true", help="Skip zero-quota OddsPapi /v4/historical-odds CLV fetch")
    args = parser.parse_args()

    configure()
    af_key = os.getenv("API_FOOTBALL_KEY")
    allow_football = bool(af_key) and not args.archive_only
    try:
        op_key = None if args.skip_clv else odds_key()
    except RuntimeError:
        op_key = None

    run = uuid4()
    by_date: dict = {}
    hist_cache: dict = {}
    stats = defaultdict(int)

    with connect() as conn:
        with conn.transaction():
            rows = conn.execute(
                """
                SELECT pick_id, provider_fixture_id, league_code, kickoff_utc, home_team, away_team,
                       market, line, selection, best_odds, api_football_fixture_id
                FROM public.salmo_picks_ledger
                WHERE settlement_status = 'PENDING' AND kickoff_utc < NOW() - INTERVAL '130 minutes'
                ORDER BY kickoff_utc
                """
            ).fetchall()

        for pid, provider_fid, code, ko, h, a, market, line, side, odds, result_id in rows:
            if code not in LEAGUES:
                stats["unmapped"] += 1
                continue

            with conn.transaction():
                res = archive_result(conn, code, ko, h, a)

            if res is None and allow_football and not args.dry_run:
                day = ko.date()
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
                    if data.get("errors"):
                        raise RuntimeError(f"API-Football error: {data.get('errors')}")
                    by_date[day] = data.get("response", [])
                res = football_result(by_date[day], code, ko, h, a, result_id)

            if not res:
                stats["unresolved"] += 1
                continue

            outcome, hg, ag = res
            line_f = float(line) if line is not None else None
            settled = "VOID" if outcome == "VOID" else status(hg, ag, market, line_f, side)

            # Zero-quota Pinnacle closing CLV lookup via GET /v4/historical-odds (>= 5.2s sleep)
            closing_prob = None
            clv_pct = None
            if settled != "VOID" and op_key and not args.dry_run and provider_fid:
                if provider_fid not in hist_cache:
                    try:
                        hist_data, _ = request(
                            conn,
                            "oddspapi",
                            "/historical-odds",
                            run,
                            200,
                            {"fixtureId": provider_fid, "bookmakers": "pinnacle"},
                            op_key,
                        )
                        hist_cache[provider_fid] = hist_data
                        stats["clv_fetches"] += 1
                    except RuntimeError:
                        hist_cache[provider_fid] = None
                    time.sleep(5.25)

                if hist_cache.get(provider_fid):
                    closing_prob = extract_closing_sharp_prob(
                        hist_cache[provider_fid], market, line_f, side, ko
                    )
                    if closing_prob is not None:
                        clv_pct = round((closing_prob * float(odds) - 1.0) * 100.0, 4)

            if args.dry_run:
                stats["would_settle"] += 1
                continue

            with conn.transaction():
                updated = conn.execute(
                    """
                    UPDATE public.salmo_picks_ledger
                    SET settlement_status = %s,
                        final_home_goals = %s,
                        final_away_goals = %s,
                        pnl_units = %s,
                        closing_sharp_prob = %s,
                        clv_pct = %s,
                        settled_at = clock_timestamp()
                    WHERE pick_id = %s AND settlement_status = 'PENDING'
                    """,
                    (settled, hg, ag, pnl(settled, odds), closing_prob, clv_pct, pid),
                ).rowcount
                stats["settled"] += updated

    print(json.dumps({"eligible": len(rows), **stats}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
