"""Canonical 10-league registry and quota-optimal 5-tournament batch definitions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pipelines.archive.config import REPO_ROOT

EUROPEAN_MAIN_MONTHS: Tuple[int, ...] = (8, 9, 10, 11, 12, 1, 2, 3, 4, 5)
EUROPEAN_EARLY_START_MONTHS: Tuple[int, ...] = (7, 8, 9, 10, 11, 12, 1, 2, 3, 4, 5)


@dataclass(frozen=True)
class League:
    name: str
    tournament: int
    sport_key: str
    api_football: int
    group: str = "HIGH_DISPARITY"
    off_season: bool = False
    active_months: Tuple[int, ...] = EUROPEAN_MAIN_MONTHS


HIGH_DISPARITY = "HIGH_DISPARITY"
POPULAR = "POPULAR"

LEAGUES: Dict[str, League] = {
    # Group A — Proven High-Disparity / Tier-2 Value Leagues (Min EV +2.5%, High Confidence >= +3.0%)
    # Batch 1 (5 published Core GO + Pilot leagues — prioritized under eco-throttle)
    "I1": League("Italy Serie A", 23, "soccer_italy_serie_a", 135, HIGH_DISPARITY),
    "T1": League("Turkey Süper Lig", 52, "soccer_turkey_super_league", 203, HIGH_DISPARITY),
    "E1": League("England Championship", 18, "soccer_efl_champ", 40, HIGH_DISPARITY, active_months=EUROPEAN_EARLY_START_MONTHS),
    "I2": League("Italy Serie B", 53, "soccer_italy_serie_b", 136, HIGH_DISPARITY),
    "E2": League("England League One", 24, "soccer_england_league1", 41, HIGH_DISPARITY, active_months=EUROPEAN_EARLY_START_MONTHS),
    # Batch 2 — Core Popular Major Leagues (High Confidence >= +3.5%) + Pilot and Shadow Observation Leagues
    "E0": League("England Premier League", 17, "soccer_epl", 39, POPULAR),
    "D1": League("Germany Bundesliga", 35, "soccer_germany_bundesliga", 78, POPULAR),
    "SC0": League("Scotland Premiership", 36, "soccer_spl", 179, HIGH_DISPARITY, active_months=EUROPEAN_EARLY_START_MONTHS),
    "E3": League("EFL League Two", 25, "soccer_england_league2", 42, HIGH_DISPARITY),
    "G1": League("Greece Super League", 185, "soccer_greece_super_league", 197, HIGH_DISPARITY),
}

# Retired from active 10-league prematch scanning (Phase 7C Zero-Quota Slot Swap: B1/SP1/F1 -> I2/E2/G1),
# retained strictly so `settle_picks.py` can still resolve any remaining historical PENDING picks.
RETIRED_LEAGUES: Dict[str, League] = {
    "P1": League("Portugal Primeira Liga", 238, "soccer_portugal_primeira_liga", 94, HIGH_DISPARITY),
    "B1": League("Belgium Pro League", 38, "soccer_belgium_first_div", 144, HIGH_DISPARITY, active_months=EUROPEAN_EARLY_START_MONTHS),
    "SP1": League("Spain La Liga", 8, "soccer_spain_la_liga", 140, POPULAR),
    "F1": League("France Ligue 1", 34, "soccer_france_ligue_one", 61, POPULAR),
}

# Full lookup table for post-match settlement & immutable historical ledger resolution.
SETTLEMENT_LEAGUES: Dict[str, League] = {**LEAGUES, **RETIRED_LEAGUES}


def is_league_in_season(code: str, asof: Optional[date] = None) -> bool:
    """Return False when a league is flagged off-season or outside its active calendar months."""
    lg = LEAGUES[code]
    if lg.off_season:
        return False
    if asof is None:
        return True
    return asof.month in lg.active_months

# Phase 7D Zero-Quota Slot Swap: Exact 2-batch 5-tournament split (2 batches x 6 bookmakers = 12 billable calls total)
TOURNAMENT_BATCHES: Tuple[Tuple[str, ...], ...] = (
    ("I1", "T1", "E1", "I2", "E2"),
    ("E0", "D1", "SC0", "E3", "G1"),
)

TOURNAMENTS_CACHE_PATH: Path = REPO_ROOT / "data" / "external" / "oddspapi_tournaments_cache.json"


def build_league_batches(league_codes: List[str], batch_size: int = 5) -> List[List[str]]:
    """Group requested leagues into canonical 5-tournament batches preserving Addendum ordering."""
    ordered = list(dict.fromkeys(c.upper() for c in league_codes))
    if set(ordered) == set(LEAGUES.keys()) and batch_size == 5:
        return [list(b) for b in TOURNAMENT_BATCHES]
    return [ordered[i : i + batch_size] for i in range(0, len(ordered), batch_size)]


def load_cached_tournaments(cache_path: Path = TOURNAMENTS_CACHE_PATH) -> Optional[Dict[int, dict]]:
    """Return cached tournaments indexed by ID, or None if the file is missing."""
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    return parse_tournaments(raw)


def parse_tournaments(raw: object) -> Dict[int, dict]:
    """Index tournament metadata; reject malformed data before it is used or cached."""
    if not isinstance(raw, list):
        raise ValueError("expected a list of tournaments")
    tournaments = {}
    for entry in raw:
        if not isinstance(entry, dict) or type(entry.get("tournamentId")) not in (int, str):
            raise ValueError("invalid tournament entry")
        tournaments[int(entry["tournamentId"])] = entry
    return tournaments
