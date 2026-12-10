"""
SALMO / HandicapLab — Canonical Match Assembler (Football-Data + Understat).

Joins `archive.raw_football_data` with `archive.raw_understat` on
`(league_code, home_team_id, away_team_id)` within +/- 1 day tolerance, computes
deterministic SHA-256 `match_uid`, pre-computes settlement labels, de-vigs Pinnacle
opening & closing odds (Shin 3-way, Power 2-way), and tracks unmatched fixtures/aliases.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pipelines.archive.config import UNDERSTAT_DATE_TOLERANCE_DAYS
from pipelines.archive.db import (
    batch_upsert_canonical_matches,
    batch_upsert_unmapped_aliases,
)
from pipelines.archive.transform.devig import devig_power_2way, devig_shin_3way
from pipelines.archive.transform.team_matcher import TeamMatcher

logger = logging.getLogger(__name__)


def _resolve_fixture(matcher, source, league, fixture_date, home, away):
    resolutions = [matcher.resolve(source, str(name), league) for name in (home, away)]
    for name, resolution in zip((home, away), resolutions):
        if resolution.match_method == "unresolved_fallback":
            logger.warning(
                "Unresolved team alias: source=%s league=%s date=%s fixture=%r vs %r "
                "team=%r provisional_id=%s; retaining the fixture for audit",
                source, league, fixture_date, home, away, name, resolution.canonical_team_id,
            )
    return resolutions


@dataclass
class CanonicalizeSummary:
    raw_football_data_rows: int
    raw_understat_rows: int
    canonical_rows_built: int
    canonical_rows_upserted: int
    understat_matched: int
    understat_unmatched: int
    pinnacle_close_count: int
    sharp_close_count: int
    unresolved_aliases: List[Dict[str, Any]]
    unmatched_understat_samples: List[Dict[str, Any]]


def _resolve_sharp_3way(
    candidates: Sequence[Tuple[str, Optional[float], Optional[float], Optional[float]]],
) -> Tuple[Optional[str], Optional[Any]]:
    """Resolve 3-way sharp probabilities with strict precedence: Pinnacle -> Betfair Exchange -> Market Avg."""
    for source, oh, od, oa in candidates:
        res = devig_shin_3way(oh, od, oa)
        if res is not None:
            return source, res
    return None, None


def _resolve_sharp_2way(
    candidates: Sequence[Tuple[str, Optional[float], Optional[float]]],
) -> Tuple[Optional[str], Optional[Any]]:
    """Resolve 2-way sharp probabilities with strict precedence: Pinnacle -> Betfair Exchange -> Market Avg."""
    for source, o1, o2 in candidates:
        res = devig_power_2way(o1, o2)
        if res is not None:
            return source, res
    return None, None


def compute_match_uid(
    league_code: str,
    season_code: str,
    match_date: date,
    home_team_id: str,
    away_team_id: str,
) -> str:
    """Deterministic SHA-256 primary key for `archive.matches_canonical`."""
    payload = f"{league_code.upper()}|{season_code}|{match_date.isoformat()}|{home_team_id}|{away_team_id}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _to_float(val: Any) -> Optional[float]:
    return float(val) if val is not None else None


def _combine_utc_kickoff(
    match_date: date,
    match_time: Optional[dt_time],
    understat_kickoff: Optional[datetime],
) -> Optional[datetime]:
    """Prefer Understat's exact UTC kickoff timestamp; fall back to Football-Data Date+Time (UTC)."""
    if understat_kickoff is not None:
        if understat_kickoff.tzinfo is None:
            return understat_kickoff.replace(tzinfo=timezone.utc)
        return understat_kickoff.astimezone(timezone.utc)
    if match_time is not None:
        return datetime.combine(match_date, match_time, tzinfo=timezone.utc)
    return None


def build_canonical_records(
    fd_rows: Sequence[Dict[str, Any]],
    us_rows: Sequence[Dict[str, Any]],
    matcher: TeamMatcher,
    date_tolerance_days: int = UNDERSTAT_DATE_TOLERANCE_DAYS,
) -> Tuple[List[Dict[str, Any]], CanonicalizeSummary]:
    """
    Pure transformation merging Football-Data rows + Understat rows into canonical records.
    Safe to run in unit tests and `--dry-run` mode without a database connection.
    """
    # Index Understat rows by (league_code, home_team_id, away_team_id)
    us_index: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    us_resolved_list: List[Tuple[Dict[str, Any], str, str]] = []

    for us in us_rows:
        lg = str(us["league_code"]).upper()
        h_res, a_res = _resolve_fixture(
            matcher, "understat", lg, us["kickoff_utc"], us["home_team_raw"], us["away_team_raw"],
        )
        key = (lg, h_res.canonical_team_id, a_res.canonical_team_id)
        us_index.setdefault(key, []).append(us)
        us_resolved_list.append((us, h_res.canonical_team_id, a_res.canonical_team_id))

    matched_us_ids = set()
    canonical_rows: List[Dict[str, Any]] = []
    seen_uids: set[str] = set()
    pinnacle_close_count = 0
    sharp_close_count = 0

    for fd in fd_rows:
        fthg = fd.get("fthg")
        ftag = fd.get("ftag")
        if fthg is None or ftag is None:
            # Only completed fixtures are canonical; a partial score is not normal.
            if fthg is not None or ftag is not None or fd.get("ftr") is not None:
                logger.warning(
                    "Skipping incomplete score: Football-Data %s %s %s %r vs %r (%r:%r)",
                    fd["league_code"], fd["season_code"], fd["match_date"],
                    fd["home_team_raw"], fd["away_team_raw"], fthg, ftag,
                )
            continue

        lg = str(fd["league_code"]).upper()
        season_code = str(fd["season_code"])
        match_date: date = fd["match_date"]

        h_res, a_res = _resolve_fixture(
            matcher, "football_data", lg, match_date, fd["home_team_raw"], fd["away_team_raw"],
        )

        # Find matching Understat fixture within +/- 1 day tolerance
        us_match: Optional[Dict[str, Any]] = None
        candidates = us_index.get((lg, h_res.canonical_team_id, a_res.canonical_team_id), [])
        best_delta = date_tolerance_days + 1
        for cand in candidates:
            us_id = cand["understat_match_id"]
            if us_id in matched_us_ids:
                continue
            ko = cand["kickoff_utc"]
            us_date = ko.date() if isinstance(ko, datetime) else ko
            delta = abs((match_date - us_date).days)
            if delta <= date_tolerance_days and delta < best_delta:
                best_delta = delta
                us_match = cand

        if us_match is not None:
            matched_us_ids.add(us_match["understat_match_id"])

        home_goals = int(fthg)
        away_goals = int(ftag)
        goal_diff = home_goals - away_goals
        outcome_1x2 = "H" if goal_diff > 0 else ("A" if goal_diff < 0 else "D")
        btts_yes = (home_goals > 0) and (away_goals > 0)
        over_25 = (home_goals + away_goals) > 2

        # De-vig Pinnacle Opening & Closing odds
        pin_open_1x2 = devig_shin_3way(_to_float(fd.get("psh")), _to_float(fd.get("psd")), _to_float(fd.get("psa")))
        pin_close_1x2 = devig_shin_3way(_to_float(fd.get("psch")), _to_float(fd.get("pscd")), _to_float(fd.get("psca")))

        pin_open_ou = devig_power_2way(_to_float(fd.get("p_over_25")), _to_float(fd.get("p_under_25")))
        pin_close_ou = devig_power_2way(_to_float(fd.get("pc_over_25")), _to_float(fd.get("pc_under_25")))

        pin_open_ah = devig_power_2way(_to_float(fd.get("pahh")), _to_float(fd.get("paha")))
        pin_close_ah = devig_power_2way(_to_float(fd.get("pcahh")), _to_float(fd.get("pcaha")))

        # Unified Sharp Benchmarks (Precedence: Pinnacle -> Betfair Exchange -> Market Avg)
        sharp_open_src_1x2, sharp_open_1x2 = _resolve_sharp_3way([
            ("pinnacle", _to_float(fd.get("psh")), _to_float(fd.get("psd")), _to_float(fd.get("psa"))),
            ("betfair_exchange", _to_float(fd.get("bfeh")), _to_float(fd.get("bfed")), _to_float(fd.get("bfea"))),
            ("market_avg", _to_float(fd.get("avg_h")), _to_float(fd.get("avg_d")), _to_float(fd.get("avg_a"))),
        ])
        sharp_close_src_1x2, sharp_close_1x2 = _resolve_sharp_3way([
            ("pinnacle", _to_float(fd.get("psch")), _to_float(fd.get("pscd")), _to_float(fd.get("psca"))),
            ("betfair_exchange", _to_float(fd.get("bfech")), _to_float(fd.get("bfecd")), _to_float(fd.get("bfeca"))),
            ("market_avg", _to_float(fd.get("avg_ch")), _to_float(fd.get("avg_cd")), _to_float(fd.get("avg_ca"))),
        ])
        sharp_open_src_ou, sharp_open_ou = _resolve_sharp_2way([
            ("pinnacle", _to_float(fd.get("p_over_25")), _to_float(fd.get("p_under_25"))),
            ("betfair_exchange", _to_float(fd.get("bfe_over_25")), _to_float(fd.get("bfe_under_25"))),
            ("market_avg", _to_float(fd.get("avg_over_25")), _to_float(fd.get("avg_under_25"))),
        ])
        sharp_close_src_ou, sharp_close_ou = _resolve_sharp_2way([
            ("pinnacle", _to_float(fd.get("pc_over_25")), _to_float(fd.get("pc_under_25"))),
            ("betfair_exchange", _to_float(fd.get("bfec_over_25")), _to_float(fd.get("bfec_under_25"))),
            ("market_avg", _to_float(fd.get("avg_c_over_25")), _to_float(fd.get("avg_c_under_25"))),
        ])
        sharp_open_src_ah, sharp_open_ah = _resolve_sharp_2way([
            ("pinnacle", _to_float(fd.get("pahh")), _to_float(fd.get("paha"))),
            ("betfair_exchange", _to_float(fd.get("bfeahh")), _to_float(fd.get("bfeaha"))),
            ("market_avg", _to_float(fd.get("avg_ahh")), _to_float(fd.get("avg_aha"))),
        ])
        sharp_close_src_ah, sharp_close_ah = _resolve_sharp_2way([
            ("pinnacle", _to_float(fd.get("pcahh")), _to_float(fd.get("pcaha"))),
            ("betfair_exchange", _to_float(fd.get("bfecahh")), _to_float(fd.get("bfecaha"))),
            ("market_avg", _to_float(fd.get("avg_cahh")), _to_float(fd.get("avg_caha"))),
        ])

        has_pinnacle_close = pin_close_1x2 is not None
        if has_pinnacle_close:
            pinnacle_close_count += 1

        has_sharp_close = sharp_close_1x2 is not None
        if has_sharp_close:
            sharp_close_count += 1

        # Real xG from Understat first, else optional Football-Data 2627+ HxG/AxG
        home_xg_val = _to_float(us_match.get("home_xg")) if us_match else _to_float(fd.get("fd_hxg"))
        away_xg_val = _to_float(us_match.get("away_xg")) if us_match else _to_float(fd.get("fd_axg"))
        has_xg = (home_xg_val is not None) and (away_xg_val is not None)

        match_uid = compute_match_uid(
            lg,
            season_code,
            match_date,
            h_res.canonical_team_id,
            a_res.canonical_team_id,
        )
        if match_uid in seen_uids or h_res.canonical_team_id == a_res.canonical_team_id:
            raise ValueError(
                f"Canonical fixture identity collision: {lg} {season_code} {match_date} "
                f"{fd['home_team_raw']!r} vs {fd['away_team_raw']!r} ({match_uid})"
            )
        seen_uids.add(match_uid)

        canonical_rows.append(
            {
                "match_uid": match_uid,
                "league_code": lg,
                "season_code": season_code,
                "match_date": match_date,
                "kickoff_utc": _combine_utc_kickoff(
                    match_date,
                    fd.get("match_time"),
                    us_match.get("kickoff_utc") if us_match else None,
                ),
                "home_team_id": h_res.canonical_team_id,
                "away_team_id": a_res.canonical_team_id,
                "home_team_name": h_res.canonical_name,
                "away_team_name": a_res.canonical_name,
                "home_goals": home_goals,
                "away_goals": away_goals,
                "ht_home_goals": fd.get("hthg"),
                "ht_away_goals": fd.get("htag"),
                "outcome_1x2": outcome_1x2,
                "btts_yes": btts_yes,
                "over_25": over_25,
                "goal_diff": goal_diff,
                # Joined xG & match stats
                "home_xg": home_xg_val,
                "away_xg": away_xg_val,
                "home_npxg": _to_float(us_match.get("home_npxg")) if us_match else None,
                "away_npxg": _to_float(us_match.get("away_npxg")) if us_match else None,
                "home_shots": fd.get("hs") if fd.get("hs") is not None else (us_match.get("home_shots") if us_match else None),
                "away_shots": fd.get("as_shots") if fd.get("as_shots") is not None else (us_match.get("away_shots") if us_match else None),
                "home_sot": fd.get("hst"),
                "away_sot": fd.get("ast"),
                "home_ppda": _to_float(us_match.get("home_ppda")) if us_match else None,
                "away_ppda": _to_float(us_match.get("away_ppda")) if us_match else None,
                "home_deep": us_match.get("home_deep") if us_match else None,
                "away_deep": us_match.get("away_deep") if us_match else None,
                # Raw Pinnacle opening & closing odds
                "pin_open_h": _to_float(fd.get("psh")),
                "pin_open_d": _to_float(fd.get("psd")),
                "pin_open_a": _to_float(fd.get("psa")),
                "pin_close_h": _to_float(fd.get("psch")),
                "pin_close_d": _to_float(fd.get("pscd")),
                "pin_close_a": _to_float(fd.get("psca")),
                "pin_open_over25": _to_float(fd.get("p_over_25")),
                "pin_open_under25": _to_float(fd.get("p_under_25")),
                "pin_close_over25": _to_float(fd.get("pc_over_25")),
                "pin_close_under25": _to_float(fd.get("pc_under_25")),
                "ah_line_open": _to_float(fd.get("ah_line_open")),
                "pin_open_ah_home": _to_float(fd.get("pahh")),
                "pin_open_ah_away": _to_float(fd.get("paha")),
                "ah_line_close": _to_float(fd.get("ah_line_close")),
                "pin_close_ah_home": _to_float(fd.get("pcahh")),
                "pin_close_ah_away": _to_float(fd.get("pcaha")),
                # De-vigged Pinnacle true probabilities
                "pin_open_prob_h": pin_open_1x2.prob_h if pin_open_1x2 else None,
                "pin_open_prob_d": pin_open_1x2.prob_d if pin_open_1x2 else None,
                "pin_open_prob_a": pin_open_1x2.prob_a if pin_open_1x2 else None,
                "pin_close_prob_h": pin_close_1x2.prob_h if pin_close_1x2 else None,
                "pin_close_prob_d": pin_close_1x2.prob_d if pin_close_1x2 else None,
                "pin_close_prob_a": pin_close_1x2.prob_a if pin_close_1x2 else None,
                "pin_open_prob_over25": pin_open_ou.prob_1 if pin_open_ou else None,
                "pin_open_prob_under25": pin_open_ou.prob_2 if pin_open_ou else None,
                "pin_close_prob_over25": pin_close_ou.prob_1 if pin_close_ou else None,
                "pin_close_prob_under25": pin_close_ou.prob_2 if pin_close_ou else None,
                "pin_open_prob_ah_home": pin_open_ah.prob_1 if pin_open_ah else None,
                "pin_open_prob_ah_away": pin_open_ah.prob_2 if pin_open_ah else None,
                "pin_close_prob_ah_home": pin_close_ah.prob_1 if pin_close_ah else None,
                "pin_close_prob_ah_away": pin_close_ah.prob_2 if pin_close_ah else None,
                "pin_overround_1x2_close": pin_close_1x2.overround if pin_close_1x2 else None,
                "pin_overround_ou25_close": pin_close_ou.overround if pin_close_ou else None,
                "pin_overround_ah_close": pin_close_ah.overround if pin_close_ah else None,
                # Soft / retail reference odds
                "b365_h": _to_float(fd.get("b365h")),
                "b365_d": _to_float(fd.get("b365d")),
                "b365_a": _to_float(fd.get("b365a")),
                "b365_over_25": _to_float(fd.get("b365_over_25")),
                "b365_under_25": _to_float(fd.get("b365_under_25")),
                "b365_ahh": _to_float(fd.get("b365ahh")),
                "b365_aha": _to_float(fd.get("b365aha")),
                "b365_ch": _to_float(fd.get("b365ch")),
                "b365_cd": _to_float(fd.get("b365cd")),
                "b365_ca": _to_float(fd.get("b365ca")),
                "max_h": _to_float(fd.get("max_h")),
                "max_d": _to_float(fd.get("max_d")),
                "max_a": _to_float(fd.get("max_a")),
                "avg_h": _to_float(fd.get("avg_h")),
                "avg_d": _to_float(fd.get("avg_d")),
                "avg_a": _to_float(fd.get("avg_a")),
                "max_over_25": _to_float(fd.get("max_over_25")),
                "max_under_25": _to_float(fd.get("max_under_25")),
                "avg_over_25": _to_float(fd.get("avg_over_25")),
                "avg_under_25": _to_float(fd.get("avg_under_25")),
                "max_ahh": _to_float(fd.get("max_ahh")),
                "max_aha": _to_float(fd.get("max_aha")),
                "avg_ahh": _to_float(fd.get("avg_ahh")),
                "avg_aha": _to_float(fd.get("avg_aha")),
                # Betfair Exchange & Closing Soft/Market Reference Odds
                "bfeh": _to_float(fd.get("bfeh")),
                "bfed": _to_float(fd.get("bfed")),
                "bfea": _to_float(fd.get("bfea")),
                "bfech": _to_float(fd.get("bfech")),
                "bfecd": _to_float(fd.get("bfecd")),
                "bfeca": _to_float(fd.get("bfeca")),
                "bfe_over_25": _to_float(fd.get("bfe_over_25")),
                "bfe_under_25": _to_float(fd.get("bfe_under_25")),
                "bfec_over_25": _to_float(fd.get("bfec_over_25")),
                "bfec_under_25": _to_float(fd.get("bfec_under_25")),
                "bfeahh": _to_float(fd.get("bfeahh")),
                "bfeaha": _to_float(fd.get("bfeaha")),
                "bfecahh": _to_float(fd.get("bfecahh")),
                "bfecaha": _to_float(fd.get("bfecaha")),
                "max_ch": _to_float(fd.get("max_ch")),
                "max_cd": _to_float(fd.get("max_cd")),
                "max_ca": _to_float(fd.get("max_ca")),
                "avg_ch": _to_float(fd.get("avg_ch")),
                "avg_cd": _to_float(fd.get("avg_cd")),
                "avg_ca": _to_float(fd.get("avg_ca")),
                "b365c_over_25": _to_float(fd.get("b365c_over_25")),
                "b365c_under_25": _to_float(fd.get("b365c_under_25")),
                "max_c_over_25": _to_float(fd.get("max_c_over_25")),
                "max_c_under_25": _to_float(fd.get("max_c_under_25")),
                "avg_c_over_25": _to_float(fd.get("avg_c_over_25")),
                "avg_c_under_25": _to_float(fd.get("avg_c_under_25")),
                "b365cahh": _to_float(fd.get("b365cahh")),
                "b365caha": _to_float(fd.get("b365caha")),
                "max_cahh": _to_float(fd.get("max_cahh")),
                "max_caha": _to_float(fd.get("max_caha")),
                "avg_cahh": _to_float(fd.get("avg_cahh")),
                "avg_caha": _to_float(fd.get("avg_caha")),
                # Unified Sharp Opening & Closing Benchmarks
                "sharp_open_source_1x2": sharp_open_src_1x2,
                "sharp_open_prob_h": sharp_open_1x2.prob_h if sharp_open_1x2 else None,
                "sharp_open_prob_d": sharp_open_1x2.prob_d if sharp_open_1x2 else None,
                "sharp_open_prob_a": sharp_open_1x2.prob_a if sharp_open_1x2 else None,
                "sharp_open_source_ou25": sharp_open_src_ou,
                "sharp_open_prob_over25": sharp_open_ou.prob_1 if sharp_open_ou else None,
                "sharp_open_prob_under25": sharp_open_ou.prob_2 if sharp_open_ou else None,
                "sharp_open_source_ah": sharp_open_src_ah,
                "sharp_open_ah_line": _to_float(fd.get("ah_line_open")),
                "sharp_open_prob_ah_home": sharp_open_ah.prob_1 if sharp_open_ah else None,
                "sharp_open_prob_ah_away": sharp_open_ah.prob_2 if sharp_open_ah else None,
                "sharp_close_source_1x2": sharp_close_src_1x2,
                "sharp_close_prob_h": sharp_close_1x2.prob_h if sharp_close_1x2 else None,
                "sharp_close_prob_d": sharp_close_1x2.prob_d if sharp_close_1x2 else None,
                "sharp_close_prob_a": sharp_close_1x2.prob_a if sharp_close_1x2 else None,
                "sharp_close_overround_1x2": sharp_close_1x2.overround if sharp_close_1x2 else None,
                "sharp_close_source_ou25": sharp_close_src_ou,
                "sharp_close_prob_over25": sharp_close_ou.prob_1 if sharp_close_ou else None,
                "sharp_close_prob_under25": sharp_close_ou.prob_2 if sharp_close_ou else None,
                "sharp_close_overround_ou25": sharp_close_ou.overround if sharp_close_ou else None,
                "sharp_close_source_ah": sharp_close_src_ah,
                "sharp_close_ah_line": (
                    _to_float(fd.get("ah_line_close"))
                    if fd.get("ah_line_close") is not None
                    else _to_float(fd.get("ah_line_open"))
                ),
                "sharp_close_prob_ah_home": sharp_close_ah.prob_1 if sharp_close_ah else None,
                "sharp_close_prob_ah_away": sharp_close_ah.prob_2 if sharp_close_ah else None,
                "sharp_close_overround_ah": sharp_close_ah.overround if sharp_close_ah else None,
                # Quality metadata
                "has_pinnacle_close": has_pinnacle_close,
                "has_sharp_close": has_sharp_close,
                "has_xg": has_xg,
                "understat_match_id": us_match["understat_match_id"] if us_match else None,
            }
        )

    unmatched_us: List[Dict[str, Any]] = []
    for us, hid, aid in us_resolved_list:
        if us["understat_match_id"] not in matched_us_ids:
            ko = us["kickoff_utc"]
            unmatched_us.append(
                {
                    "understat_match_id": us["understat_match_id"],
                    "league_code": us["league_code"],
                    "kickoff_utc": ko.isoformat() if isinstance(ko, datetime) else str(ko),
                    "home_team_raw": us["home_team_raw"],
                    "away_team_raw": us["away_team_raw"],
                    "resolved_home_id": hid,
                    "resolved_away_id": aid,
                }
            )

    if unmatched_us:
        logger.warning(
            "%d Understat fixture(s) did not match a Football-Data row within +/-%d day(s). "
            "Sample: %s",
            len(unmatched_us),
            date_tolerance_days,
            unmatched_us[:5],
        )

    summary = CanonicalizeSummary(
        raw_football_data_rows=len(fd_rows),
        raw_understat_rows=len(us_rows),
        canonical_rows_built=len(canonical_rows),
        canonical_rows_upserted=0,
        understat_matched=len(matched_us_ids),
        understat_unmatched=len(unmatched_us),
        pinnacle_close_count=pinnacle_close_count,
        sharp_close_count=sharp_close_count,
        unresolved_aliases=matcher.get_unresolved_aliases(),
        unmatched_understat_samples=unmatched_us[:25],
    )
    return canonical_rows, summary


def canonicalize_database(
    conn: Any,
    *,
    leagues: Optional[Sequence[str]] = None,
    seasons: Optional[Sequence[str]] = None,
    dry_run: bool = False,
) -> CanonicalizeSummary:
    """
    Load raw Football-Data and Understat records from Supabase PostgreSQL,
    join/de-vig/canonicalize them, and batch-upsert into `archive.matches_canonical`.
    """
    from psycopg.rows import dict_row  # type: ignore

    matcher = TeamMatcher.from_database(conn)

    fd_clauses: List[str] = []
    fd_params: List[Any] = []
    if leagues:
        fd_clauses.append("league_code = ANY(%s)")
        fd_params.append([lg.upper() for lg in leagues])
    if seasons:
        fd_clauses.append("season_code = ANY(%s)")
        fd_params.append(list(seasons))
    fd_where = f"WHERE {' AND '.join(fd_clauses)}" if fd_clauses else ""

    us_clauses: List[str] = []
    us_params: List[Any] = []
    if leagues:
        us_clauses.append("league_code = ANY(%s)")
        us_params.append([lg.upper() for lg in leagues])
    us_where = f"WHERE {' AND '.join(us_clauses)}" if us_clauses else ""

    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"SELECT * FROM archive.raw_football_data {fd_where} ORDER BY match_date ASC;", fd_params)
        fd_rows = list(cur.fetchall())

        cur.execute(f"SELECT * FROM archive.raw_understat {us_where} ORDER BY kickoff_utc ASC;", us_params)
        us_rows = list(cur.fetchall())

    canonical_rows, summary = build_canonical_records(fd_rows, us_rows, matcher)

    if not dry_run:
        # Only replace seasons for which we built rows, never an empty input scope.
        if canonical_rows:
            valid_uids = [r["match_uid"] for r in canonical_rows]
            scopes = sorted({(r["league_code"], r["season_code"]) for r in canonical_rows})
            with conn.cursor() as cur:
                cur.execute(
                    """DELETE FROM archive.matches_canonical
                       WHERE (league_code, season_code) IN (SELECT * FROM unnest(%s::text[], %s::text[]))
                         AND NOT (match_uid = ANY(%s));""",
                    ([lg for lg, _ in scopes], [sc for _, sc in scopes], valid_uids),
                )
            summary.canonical_rows_upserted = batch_upsert_canonical_matches(conn, canonical_rows, commit=False)
            conn.commit()

        # Refresh unmapped_team_aliases for re-canonicalized leagues so resolved entries drop cleanly
        with conn.cursor() as cur:
            if leagues:
                cur.execute(
                    "DELETE FROM archive.unmapped_team_aliases WHERE league_code = ANY(%s);",
                    ([lg.upper() for lg in leagues],),
                )
            elif not seasons:
                cur.execute("DELETE FROM archive.unmapped_team_aliases;")
        conn.commit()

        if summary.unresolved_aliases:
            batch_upsert_unmapped_aliases(conn, summary.unresolved_aliases)

    return summary
