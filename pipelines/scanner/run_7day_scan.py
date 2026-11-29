"""SALMO Quota-Guarded 7-Day Prematch +EV Scanner (2x5 Batching, Dynamic Asian Lines, SHA-256 Sealing)."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from math import isfinite
from pathlib import Path
from statistics import median
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4
from zoneinfo import ZoneInfo

from rapidfuzz import fuzz, process

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.archive.config import DEFAULT_CACHE_DIR, LEAGUE_REGISTRY, REPO_ROOT
from pipelines.quant.features import classify_regime
from pipelines.quant.score_matrix import dixon_coles_matrix
from pipelines.scanner.league_registry import LEAGUES, POPULAR, build_league_batches
from pipelines.scanner.pricing import (
    SIDES,
    anchor,
    devig_market,
    distribution,
    exact_ev,
    score_matrix_from_sharp_odds,
)
from pipelines.scanner.probe_oddspapi import (
    SOFT_SLUGS_FALLBACK,
    SOFT_SLUGS_PRIMARY,
    probe,
)
from pipelines.scanner.providers import configure, connect, odds_key, request
from pipelines.scanner.seal import insert_pick

SHARPS: Dict[str, str] = {
    "pinnacle": "pinnacle",
    "pinnacle+30": "pinnacle",
    "singbet": "singbet",
    "sbobet": "sbobet",
    "betfair-ex": "betfair_exchange",
}
SOFT_ALL: Tuple[str, ...] = SOFT_SLUGS_PRIMARY + SOFT_SLUGS_FALLBACK

# Verified directly against data/research/oddspapi_cache/oddspapi_markets_dictionary.json (sportId=10, period='fulltime')
MARKETS: Dict[int, Tuple[str, Optional[float]]] = {
    101: ("ML", None),
    104: ("BTTS", None),
    **{k: ("OU", 0.5 + i) for i, k in enumerate((106, 108, 1010, 1012, 1014))},
    **{
        10160 + 2 * i: ("OU", line)
        for i, line in enumerate((0.75, 1.0, 1.25, 1.75, 2.0, 2.25, 2.75, 3.0, 3.25, 3.75, 4.0, 4.25))
    },
    **{1024 + 2 * i: ("AH", -6.0 + i / 4.0) for i in range(38)},
    **{10100 + 2 * i: ("AH", 3.5 + i / 4.0) for i in range(11)},
}

# Reverse lookup (market, home_or_total_line) -> marketId for zero-quota historical CLV lookups
MARKET_TO_ID: Dict[Tuple[str, Optional[float]], int] = {v: k for k, v in MARKETS.items()}

WIB = ZoneInfo("Asia/Jakarta")


def timestamp(value: str) -> datetime:
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if d.tzinfo is None:
        raise ValueError("Missing timestamp offset")
    return d.astimezone(timezone.utc)


def parse_boards(item: dict, now: datetime, kickoff: datetime):
    """
    Parse OddsPapi fixture bookmakerOdds applying strict Addendum #4 stale-odds filters:
    reject bookmakerIsActive != True, suspended != False, marketActive != True, active != True.
    """
    for book, board in (item.get("bookmakerOdds") or {}).items():
        if not isinstance(board, dict):
            continue
        if board.get("bookmakerIsActive") is not True or board.get("suspended") is not False:
            continue
        for raw_id, raw in (board.get("markets") or {}).items():
            if not str(raw_id).isdigit():
                continue
            mid = int(raw_id)
            if mid not in MARKETS or raw.get("marketActive") is not True:
                continue
            market, line = MARKETS[mid]
            n_sides = len(SIDES[market])
            prices: List[float] = []
            outcomes = raw.get("outcomes") or {}
            for i in range(n_sides):
                p = ((outcomes.get(str(mid + i)) or {}).get("players") or {}).get("0") or {}
                if p.get("active") is not True:
                    break
                try:
                    raw_ts = p.get("bookmakerChangedAt") or p.get("changedAt")
                    ts = timestamp(raw_ts) if raw_ts else now
                    price = float(p["price"])
                except (ValueError, KeyError, TypeError, AttributeError):
                    break
                if not (
                    isfinite(price)
                    and price > 1.0
                    and (now - timedelta(days=14)) <= ts < kickoff
                    and ts <= now + timedelta(minutes=5)
                ):
                    break
                prices.append(price)
            if len(prices) == n_sides:
                yield (market, line), book, prices


def read_policy():
    source = (REPO_ROOT / "src/lib/archive/edgePolicyConfig.ts").read_text(encoding="utf-8")
    decode = json.JSONDecoder().raw_decode
    pockets = decode(source.split("LEAGUE_MARKET_EDGE_POLICIES: LeagueMarketEdgePolicy[] =", 1)[1].lstrip())[0]
    weights = decode(source.split("HYBRID_BLEND_WEIGHTS: Record<string, number> =", 1)[1].lstrip())[0]
    return {(p["leagueCode"], p["market"]): p for p in pockets}, weights


def _norm_name(text: str) -> str:
    return "".join(c for c in text.casefold() if c.isalnum())


def _calendar_regime(kickoff: datetime) -> str:
    """Fallback regime classifier for European autumn-spring leagues when a club has cold-start history."""
    m = kickoff.month
    if m in (7, 8) or (m == 9 and kickoff.day <= 20):
        return "EARLY_SEASON"
    if m in (4, 5, 6):
        return "LATE_SEASON"
    return "MID_SEASON"


def _match_team_id(raw_name: str, exact_aliases: Dict[str, set[str]], clean_choices: Dict[str, str]) -> Optional[str]:
    key = _norm_name(raw_name)
    if len(exact_aliases.get(key, ())) == 1:
        return next(iter(exact_aliases[key]))
    if not clean_choices:
        return None
    hit = process.extractOne(raw_name.casefold(), list(clean_choices.keys()), scorer=fuzz.token_sort_ratio)
    if hit and hit[1] >= 84:
        return clean_choices[hit[0]]
    return None


def archive_anchor(history, team_aliases, code: str, kickoff: datetime, teams: Tuple[str, str], asof: datetime):
    """
    Build strictly point-in-time Elo + Dixon-Coles score matrix and season regime from `archive.matches_canonical`.
    Never uses match rows on or after `min(asof.date(), kickoff.date())`.
    """
    cutoff = min(asof.date(), kickoff.date())
    rows = [r[:-1] for r in history if r[-1] < cutoff]
    season_start = kickoff.year - (kickoff.month < 7)
    season = f"{season_start % 100:02}{(season_start + 1) % 100:02}"

    if len(rows) < 60:
        return None, _calendar_regime(kickoff)

    exact_aliases: Dict[str, set[str]] = defaultdict(set)
    clean_choices: Dict[str, str] = {}
    for h_id, a_id, _, __, hn, an, ___ in rows:
        exact_aliases[_norm_name(hn)].add(h_id)
        exact_aliases[_norm_name(an)].add(a_id)
        clean_choices[hn.casefold()] = h_id
        clean_choices[an.casefold()] = a_id
    for name, team in team_aliases:
        exact_aliases[_norm_name(name)].add(team)
        clean_choices[name.casefold()] = team

    games = Counter(t for x, y, _, __, ___, ____, s in rows if s == season for t in (x, y))
    median_games = int(median(games.values())) if games else 0
    league_regime = classify_regime(median_games + 1, code) if median_games > 0 else _calendar_regime(kickoff)

    h = _match_team_id(teams[0], exact_aliases, clean_choices)
    a = _match_team_id(teams[1], exact_aliases, clean_choices)
    if not h or not a or h == a:
        return None, league_regime

    elo = defaultdict(lambda: 1500.0)
    for x, y, hg, ag, *_ in rows:
        expect = 1.0 / (1.0 + 10.0 ** ((elo[y] - elo[x] - 65.0) / 400.0))
        change = 20.0 * ((1.0 if hg > ag else 0.5 if hg == ag else 0.0) - expect)
        elo[x] += change
        elo[y] -= change

    recent = rows[-400:]
    mu = sum(r[2] + r[3] for r in recent) / len(recent)
    share = min(0.75, max(0.25, 1.0 / (1.0 + 10.0 ** ((elo[a] - elo[h] - 65.0) / 700.0))))
    team_min_games = min(games[h], games[a])
    regime = classify_regime(team_min_games + 1, code) if team_min_games > 0 else league_regime
    return dixon_coles_matrix(mu * share, mu * (1.0 - share)), regime


def _derive_sharp_fallback_grid(boards: dict):
    """Derive a zero-leakage prematch Dixon-Coles grid from the fixture's own sharp ML + OU2.5 odds."""
    ml_books = boards.get(("ML", None)) or {}
    sharp_ml = next((b for b in ("pinnacle", "pinnacle+30", "singbet", "sbobet") if b in ml_books), None)
    if not sharp_ml:
        return None
    ml_probs = devig_market("ML", ml_books[sharp_ml])
    ou25_books = boards.get(("OU", 2.5)) or {}
    ou25_over = None
    if sharp_ml in ou25_books:
        ou25_over = devig_market("OU", ou25_books[sharp_ml])[0]
    return score_matrix_from_sharp_odds(ml_probs, ou25_over)


def prices_for_fixture(boards, grid, code: str, regime: str, pockets: dict, weights: dict, metrics: Counter):
    """
    Evaluate all markets & Asian lines for a single prematch fixture.
    Enforces:
      - 1.50 <= best_odds <= 4.50
      - FeedOutlierGuard: EV <= +15.0%
      - Fixed OU 2.5 stricter floor: EV >= +4.0%
      - Full Asian Goal Lines (0.75..4.25) & AH quarter lines with exact 5-outcome split EV
      - Dynamic Line Selection: single highest-+EV line per (fixture, market)
      - BTTS locked to SHADOW (RESEARCH_ONLY)
      - HIGH_CONFIDENCE: direct sharp benchmark, regime != LATE_SEASON,
        EV >= +3.0% (Group A HIGH_DISPARITY) / >= +3.5% (Group B POPULAR)
      - STANDARD_VALUE: direct sharp benchmark, regime != LATE_SEASON,
        EV in [+2.5%, +3.0%) for Group A / [+2.0%, +3.5%) for Group B
    """
    is_popular = LEAGUES[code].group == POPULAR
    hc_floor = 3.5 if is_popular else 3.0
    std_floor = 2.0 if is_popular else 2.5

    effective_grid = grid if grid is not None else _derive_sharp_fallback_grid(boards)
    best: Dict[str, Dict[str, Any]] = {}

    for (market, line), books in boards.items():
        candidates = [b for b in SOFT_ALL if b in books]
        if not candidates:
            continue

        sharp = next((b for b in ("pinnacle", "pinnacle+30", "singbet", "sbobet") if b in books), None)
        if not sharp and len(candidates) < 4:
            continue

        policy_market = "OU25" if market == "OU" else market

        for i, side in enumerate(SIDES[market]):
            signed = -line if (market == "AH" and side == "AWAY" and line is not None) else line
            is_split_line = (market == "AH") or (market == "OU" and line is not None and abs((line % 1.0) - 0.5) > 1e-6)
            dist = distribution(effective_grid, market, signed, side) if effective_grid is not None else None
            if dist is None and is_split_line:
                metrics["split_boards_without_grid"] += 1
                continue

            risk = (1.0 - dist["PUSH"] - 0.5 * (dist["HALF_WIN"] + dist["HALF_LOSS"])) if dist else 1.0
            model_prob = ((dist["WIN"] + 0.5 * dist["HALF_WIN"]) / risk) if (dist and risk > 1e-9) else None

            for book in candidates:
                odds = books[book][i]
                if not (1.50 <= odds <= 4.50):
                    continue

                if sharp:
                    fair = devig_market(market, books[sharp])[i]
                    strategy_tag = "M4_TOPDOWN_SHARP"
                    sharp_source = SHARPS[sharp]
                else:
                    # Priority 2 fallback: leave-one-out >=4-book consensus blended with archive quant model
                    pool = [devig_market(market, books[b]) for b in candidates if b != book]
                    if len(pool) < 3:
                        continue
                    m = [median(p[j] for p in pool) for j in range(len(SIDES[market]))]
                    m_sum = sum(m)
                    m = [v / m_sum for v in m]
                    w = weights.get(f"tier{LEAGUE_REGISTRY[code].tier}_{policy_market}_{regime}", 0.0)
                    if model_prob is not None and 0.0 < model_prob < 1.0 and w > 0.0:
                        if market == "ML" and effective_grid is not None:
                            blend = [
                                v ** (1.0 - w) * max(1e-6, distribution(effective_grid, market, None, s)["WIN"]) ** w
                                for v, s in zip(m, SIDES[market])
                            ]
                            fair = blend[i] / sum(blend)
                        else:
                            p_b = (m[i] ** (1.0 - w)) * (model_prob ** w)
                            q_b = ((1.0 - m[i]) ** (1.0 - w)) * ((1.0 - model_prob) ** w)
                            fair = p_b / (p_b + q_b)
                        strategy_tag = "M3_HYBRID_ASIAN"
                    else:
                        fair = m[i]
                        strategy_tag = "M4_TOPDOWN_CONSENSUS"
                    sharp_source = "sharp_consensus_devig"

                if not (0.01 < fair < 0.99):
                    continue

                if is_split_line and dist is not None:
                    ev = 100.0 * exact_ev(anchor(dist, fair), odds)
                else:
                    ev = 100.0 * (fair * odds - 1.0)

                if ev > 15.0:
                    metrics["outlier_rejections"] += 1
                    continue

                # Fixed OU 2.5 requires stricter >= +4.0% EV; Asian Goal Lines use standard league floor
                min_ev_required = max(std_floor, 4.0 if (market == "OU" and line == 2.5) else 0.0)
                if ev < min_ev_required:
                    continue

                direct_sharp = bool(sharp)
                publishable_market = market in ("ML", "AH", "OU")
                is_high_conf = (
                    direct_sharp
                    and publishable_market
                    and regime != "LATE_SEASON"
                    and ev >= hc_floor
                )
                is_standard = (
                    direct_sharp
                    and publishable_market
                    and regime != "LATE_SEASON"
                    and not is_high_conf
                    and ev >= std_floor
                    and ev < hc_floor
                )

                if is_high_conf:
                    tier = "HIGH_CONFIDENCE"
                    published = True
                elif is_standard:
                    tier = "STANDARD_VALUE"
                    published = True
                else:
                    tier = "SHADOW"
                    published = False

                metrics[tier] += 1
                row = dict(
                    market=market,
                    line=signed,
                    side=side,
                    odds=round(odds, 6),
                    book=book,
                    ev=round(ev, 6),
                    prob=round(fair, 10),
                    model=round(model_prob, 10) if (model_prob is not None and 0.0 < model_prob < 1.0) else None,
                    tier=tier,
                    published=published,
                    sharp=sharp_source,
                    strategy=strategy_tag,
                )

                # Dynamic Line Selection: single highest-+EV qualifying line per (fixture, market)
                # Always prefer published (HIGH_CONFIDENCE > STANDARD_VALUE) over SHADOW
                tier_rank = {"HIGH_CONFIDENCE": 2, "STANDARD_VALUE": 1, "SHADOW": 0}
                if market not in best or (tier_rank[tier], ev) > (tier_rank[best[market]["tier"]], best[market]["ev"]):
                    best[market] = row

    return list(best.values())


def evaluate(
    conn,
    boards: List[Any],
    leagues: List[str],
    start: datetime,
    end: datetime,
    publish: bool,
    store_shadow: bool = False,
) -> dict:
    now = datetime.now(timezone.utc)
    desks = {LEAGUES[c].tournament: c for c in leagues}
    fixtures: Dict[str, Any] = {}
    book_counts: Dict[str, set[str]] = defaultdict(set)
    counts: Counter = Counter()
    pockets, weights = read_policy()

    for page in boards:
        if not isinstance(page, list):
            raise RuntimeError("Unexpected OddsPapi batch schema (expected list of fixtures)")
        for item in page:
            code = desks.get(item.get("tournamentId"))
            if not code:
                continue
            try:
                kickoff = timestamp(item["startTime"])
            except (KeyError, ValueError, TypeError):
                continue
            if not (max(now + timedelta(minutes=15), start) <= kickoff < end):
                continue
            if item.get("sportId") != 10 or item.get("statusId") != 0 or item.get("trueStartTime"):
                continue
            fid = str(item["fixtureId"])
            sig = (code, kickoff, str(item["participant1Name"]), str(item["participant2Name"]))
            fixture, quotes = fixtures.setdefault(fid, (sig, defaultdict(dict)))
            if fixture != sig:
                raise RuntimeError(f"Conflicting provider fixture identity for {fid}")
            for key, book, prices in parse_boards(item, now, kickoff):
                quotes[key][book] = prices
                book_counts[book].add(fid)

    inserted: List[Dict[str, Any]] = []
    candidates_summary: List[Dict[str, Any]] = []
    league_counts: Counter = Counter()
    histories: Dict[str, list] = defaultdict(list)
    aliases: Dict[str, list] = defaultdict(list)

    for code, *r in conn.execute(
        """SELECT league_code, home_team_id, away_team_id, home_goals, away_goals,
                  home_team_name, away_team_name, season_code, match_date
           FROM archive.matches_canonical
           WHERE league_code = ANY(%s) AND match_date < %s
           ORDER BY match_date, kickoff_utc, home_team_id, away_team_id""",
        (leagues, now.date()),
    ):
        histories[code].append(r)

    for code, name, team in conn.execute(
        "SELECT league_code, source_team_name, canonical_team_id FROM archive.team_aliases WHERE league_code = ANY(%s)",
        (leagues,),
    ):
        aliases[code].append((name, team))

    for fid, ((code, kickoff, home, away), quotes) in sorted(fixtures.items(), key=lambda kv: (kv[1][0][1], kv[0])):
        league_counts[code] += 1
        if not quotes:
            continue
        grid, regime = archive_anchor(histories[code], aliases[code], code, kickoff, (home, away), now)
        for row in prices_for_fixture(quotes, grid, code, regime, pockets, weights, counts):
            counts["selected_" + row["tier"]] += 1
            lg = LEAGUES[code]
            row.update(
                fixture_key="oddspapi:" + fid,
                provider_id=fid,
                result_id=None,
                league_code=code,
                league_name=lg.name,
                group=lg.group,
                home=home,
                away=away,
                kickoff=kickoff,
                regime=regime,
            )
            pick_preview = {
                "fixture_id": fid,
                "kickoff_utc": kickoff.isoformat(),
                "kickoff_wib": kickoff.astimezone(WIB).strftime("%Y-%m-%d %H:%M WIB"),
                "league_code": code,
                "league_name": lg.name,
                "league_group": lg.group,
                "match": f"{home} vs {away}",
                "market": row["market"],
                "line": row["line"],
                "selection": row["side"],
                "best_odds": row["odds"],
                "best_bookmaker": row["book"],
                "sharp_fair_odds": round(1.0 / row["prob"], 4),
                "sharp_source": row["sharp"],
                "ev_pct": round(row["ev"], 2),
                "confidence_tier": row["tier"],
                "is_published": row["published"],
            }
            if row["published"] or store_shadow:
                candidates_summary.append(pick_preview)
            if publish and (row["published"] or store_shadow):
                saved = insert_pick(conn, row)
                if saved:
                    pick_preview["pick_id"] = str(saved[0])
                    pick_preview["seal_hash"] = saved[1]
                    inserted.append(pick_preview)

    return {
        "total_fixtures_in_window": len(fixtures),
        "fixtures_by_league": {c: league_counts[c] for c in leagues},
        "active_quotes_by_book": {b: len(f) for b, f in sorted(book_counts.items())},
        "counts": dict(counts),
        "candidates": candidates_summary,
        "inserted_count": len(inserted),
        "inserted": inserted,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="SALMO Quota-Guarded 7-Day Prematch +EV Scanner")
    parser.add_argument("--days", type=int, default=7, choices=range(1, 8))
    parser.add_argument("--leagues", default=",".join(LEAGUES))
    parser.add_argument("--max-calls", type=int, default=12, choices=range(1, 13))
    parser.add_argument("--start-date", type=date.fromisoformat, help="Window start date in WIB; end is exclusive")
    parser.add_argument("--dry-run", action="store_true", help="No provider calls and no DB writes")
    parser.add_argument("--snapshot-dir", type=Path, help="Evaluate saved JSON snapshots (dry-run only)")
    parser.add_argument("--store-shadow", action="store_true", help="Also seal SHADOW picks with is_published=FALSE")
    args = parser.parse_args()

    if args.snapshot_dir and not args.dry_run:
        parser.error("Local snapshot replay is dry-run only")

    leagues = list(dict.fromkeys(args.leagues.upper().split(",")))
    if set(leagues) - LEAGUES.keys():
        parser.error(f"Unknown league code(s): {sorted(set(leagues) - LEAGUES.keys())}")

    configure()
    now = datetime.now(timezone.utc)
    start = datetime.combine(args.start_date, datetime.min.time(), WIB).astimezone(timezone.utc) if args.start_date else now
    end = start + timedelta(days=args.days)
    if end <= now:
        parser.error("Scan horizon has expired")

    run = uuid4()
    boards: List[Any] = []
    probe_info: Optional[dict] = None
    billable_used = 0
    snapshot_out_dir: Optional[Path] = None
    fetch_errors: List[Dict[str, Any]] = []

    with connect() as conn:
        if args.dry_run:
            if args.snapshot_dir:
                boards = [json.loads(f.read_bytes()) for f in sorted(args.snapshot_dir.glob("*.json"))]
        else:
            probe_info = probe(conn, run, args.max_calls, ensure_cache=False)
            sharp_slug = probe_info["sharp_anchor"]
            soft_slugs = probe_info["soft_roster"]
            batches = build_league_batches(leagues, batch_size=5)

            # Addendum #3: 2 batches x 6 bookmakers (1 sharp + 5 independent soft books) = 12 billable calls total
            max_books_per_batch = args.max_calls // len(batches)
            books = ([sharp_slug] if sharp_slug else []) + soft_slugs
            selected_books = books[:max_books_per_batch]
            if not sharp_slug or len(selected_books) < 2:
                raise RuntimeError(
                    f"Insufficient bookmaker roster for sharp-vs-soft scan: sharp={sharp_slug}, soft={soft_slugs}"
                )

            snapshot_out_dir = DEFAULT_CACHE_DIR / "oddspapi_scans" / f"{now.strftime('%Y%m%d_%H%M%S')}_{str(run)[:8]}"
            snapshot_out_dir.mkdir(parents=True, exist_ok=True)

            call_idx = 0
            fetch_errors: List[Dict[str, Any]] = []
            for b_idx, batch_codes in enumerate(batches, start=1):
                t_ids = ",".join(str(LEAGUES[c].tournament) for c in batch_codes)
                for book in selected_books:
                    if call_idx > 0:
                        time.sleep(1.15)
                    try:
                        data, _ = request(
                            conn,
                            "oddspapi",
                            "/odds-by-tournaments",
                            run,
                            args.max_calls,
                            {
                                "tournamentIds": t_ids,
                                "bookmaker": book,
                                "language": "en",
                                "verbosity": 3,
                            },
                            odds_key(),
                        )
                        call_idx += 1
                        billable_used += 1
                        boards.append(data)
                        (snapshot_out_dir / f"batch{b_idx}_{book.replace('+', '_plus_')}.json").write_text(
                            json.dumps(data), encoding="utf-8"
                        )
                    except RuntimeError as exc:
                        call_idx += 1
                        billable_used += 1
                        fetch_errors.append({"batch": b_idx, "leagues": batch_codes, "bookmaker": book, "error": str(exc)})
                        if book == sharp_slug and not boards:
                            raise

        with conn.transaction():
            if args.dry_run:
                conn.execute("SET TRANSACTION READ ONLY")
            result = evaluate(conn, boards, leagues, start, end, publish=(not args.dry_run), store_shadow=args.store_shadow)

    output = {
        "scan_id": str(run),
        "window_utc": {"start": start.isoformat(), "end": end.isoformat()},
        "billable_oddspapi_calls": billable_used,
        "fetch_errors": fetch_errors,
        "snapshot_dir": str(snapshot_out_dir) if snapshot_out_dir else None,
        "probe_summary": (
            {
                "plan": probe_info["plan"],
                "used_before_scan": probe_info["used"],
                "limit": probe_info["limit"],
                "used_after_scan_est": probe_info["used"] + billable_used,
                "remaining_after_scan_est": probe_info["limit"] - (probe_info["used"] + billable_used),
                "total_bookmakers": probe_info["total_bookmakers"],
                "sharp_anchor": probe_info["sharp_anchor"],
                "soft_roster": probe_info["soft_roster"],
            }
            if probe_info
            else None
        ),
        **result,
    }
    print(json.dumps(output, indent=2, ensure_ascii=True), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
