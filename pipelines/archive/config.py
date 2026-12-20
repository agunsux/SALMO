"""
SALMO / HandicapLab — Archive ETL Configuration & League Registry.

Handles:
- Canonical European league registry (Top 5 + Tier 2 European leagues)
- Season code definitions (e.g., 2122..2627) & Understat year mapping
- Polite rate-limiting and retry settings
- Strict SUPABASE_DB_URL environment validation (Session Pooler IPv4 check)
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = REPO_ROOT / "db" / "migrations" / "archive"
DEFAULT_CACHE_DIR = REPO_ROOT / "data" / "external" / "archive_cache"
DEFAULT_LOCAL_FD_DIR = REPO_ROOT / "data" / "external" / "football-data"

DEFAULT_SEASONS: List[str] = ["2122", "2223", "2324", "2425", "2526", "2627"]
CURRENT_SEASON: str = "2627"
DEFAULT_EXTRA_MIN_SEASON_YEAR: int = 2021

# Rate limits & batching
FOOTBALL_DATA_BASE_URL = "https://www.football-data.co.uk/mmz4281"
FOOTBALL_DATA_EXTRA_BASE_URL = "https://www.football-data.co.uk/new"
FOOTBALL_DATA_EXTRA_URL_TEMPLATE = f"{FOOTBALL_DATA_EXTRA_BASE_URL}/{{code}}.csv"
UNDERSTAT_BASE_URL = "https://understat.com"
FOOTBALL_DATA_DELAY_SEC = 0.6
POLITE_SCRAPE_MIN_DELAY_SEC = 2.0
UNDERSTAT_MIN_DELAY_SEC = 2.5
UNDERSTAT_MAX_DELAY_SEC = 4.0
HTTP_TIMEOUT_SEC = 30.0
HTTP_MAX_RETRIES = 4
UPSERT_BATCH_SIZE = 500
UNDERSTAT_DATE_TOLERANCE_DAYS = 1

USER_AGENT = (
    "Mozilla/5.0 (compatible; SalmoArchiveBot/1.0; +https://salmo.dev; "
    "research-historical-archive)"
)


@dataclass(frozen=True)
class LeagueSpec:
    league_code: str
    league_name: str
    country: str
    tier: int
    understat_slug: Optional[str]
    api_football_league_id: Optional[int]
    is_active: bool = True
    source_kind: str = "standard"


LEAGUE_REGISTRY: Dict[str, LeagueSpec] = {
    "E0": LeagueSpec("E0", "Premier League", "England", 1, "EPL", 39),
    "E1": LeagueSpec("E1", "Championship", "England", 2, None, 40),
    "E2": LeagueSpec("E2", "League One", "England", 2, None, 41),
    "E3": LeagueSpec("E3", "League Two", "England", 2, None, 42),
    "SP1": LeagueSpec("SP1", "La Liga", "Spain", 1, "La_liga", 140),
    "SP2": LeagueSpec("SP2", "Segunda Division", "Spain", 2, None, 141),
    "D1": LeagueSpec("D1", "Bundesliga", "Germany", 1, "Bundesliga", 78),
    "D2": LeagueSpec("D2", "2. Bundesliga", "Germany", 2, None, 79),
    "I1": LeagueSpec("I1", "Serie A", "Italy", 1, "Serie_A", 135),
    "I2": LeagueSpec("I2", "Serie B", "Italy", 2, None, 136),
    "F1": LeagueSpec("F1", "Ligue 1", "France", 1, "Ligue_1", 61),
    "F2": LeagueSpec("F2", "Ligue 2", "France", 2, None, 62),
    "N1": LeagueSpec("N1", "Eredivisie", "Netherlands", 1, None, 88),
    "P1": LeagueSpec("P1", "Primeira Liga", "Portugal", 1, None, 94),
    "B1": LeagueSpec("B1", "Jupiler Pro League", "Belgium", 1, None, 144),
    "T1": LeagueSpec("T1", "Super Lig", "Turkey", 1, None, 203),
    "G1": LeagueSpec("G1", "Super League Greece", "Greece", 1, None, 197),
    "SC0": LeagueSpec("SC0", "Scottish Premiership", "Scotland", 1, None, 179),
    # Free Football-Data /new/*.csv Summer & Cross-Calendar Expansion Candidates (0 paid API cost)
    # Kept strictly outside DEFAULT_BACKFILL_LEAGUES / scheduled cron; opt-in via explicit --leagues only.
    "USA": LeagueSpec("USA", "Major League Soccer", "USA", 1, None, 253, source_kind="extra"),
    "BRA": LeagueSpec("BRA", "Serie A", "Brazil", 1, None, 71, source_kind="extra"),
    "SWE": LeagueSpec("SWE", "Allsvenskan", "Sweden", 1, None, 113, source_kind="extra"),
    "NOR": LeagueSpec("NOR", "Eliteserien", "Norway", 1, None, 103, source_kind="extra"),
    "DNK": LeagueSpec("DNK", "Superliga", "Denmark", 1, None, 119, source_kind="extra"),
    "AUT": LeagueSpec("AUT", "Bundesliga", "Austria", 1, None, 218, source_kind="extra"),
    "JPN": LeagueSpec("JPN", "J1 League", "Japan", 1, None, 98, source_kind="extra"),
    "POL": LeagueSpec("POL", "Ekstraklasa", "Poland", 1, None, 106, source_kind="extra"),
    "SWZ": LeagueSpec("SWZ", "Super League", "Switzerland", 1, None, 207, source_kind="extra"),
}

SUMMER_AND_EXTRA_LEAGUES: List[str] = ["USA", "BRA", "SWE", "NOR", "DNK"]
BATCH3_EXTRA_LEAGUES: List[str] = ["AUT", "DNK", "JPN", "POL", "SWZ"]
EXPANSION_CANDIDATE_LEAGUES: List[str] = ["E3", *SUMMER_AND_EXTRA_LEAGUES]


def is_extra_csv_league(code: str) -> bool:
    """Return True when a league uses Football-Data's single-file `/new/{CODE}.csv` layout."""
    return LEAGUE_REGISTRY[code.strip().upper()].source_kind == "extra"

TOP5_LEAGUES: List[str] = ["E0", "SP1", "D1", "I1", "F1"]
DEFAULT_BACKFILL_LEAGUES: List[str] = [
    "E0",
    "E1",
    "SP1",
    "D1",
    "I1",
    "F1",
    "N1",
    "P1",
    "B1",
    "T1",
    "G1",
    "SC0",
]


def season_code_to_understat_year(season_code: str) -> int:
    """Convert Football-Data season code (e.g. '2526') to Understat starting year (2025)."""
    code = season_code.strip()
    if len(code) != 4 or not code.isdigit():
        raise ValueError(f"Invalid 4-digit season code: {season_code!r} (expected e.g. '2526')")
    start_yy = int(code[:2])
    end_yy = int(code[2:])
    if (start_yy + 1) % 100 != end_yy:
        raise ValueError(f"Non-consecutive season code: {season_code!r}")
    return 2000 + start_yy if start_yy < 90 else 1900 + start_yy


def validate_league_codes(codes: List[str]) -> List[str]:
    """Validate and normalize requested league codes against LEAGUE_REGISTRY."""
    normalized: List[str] = []
    for raw in codes:
        code = raw.strip().upper()
        if not code:
            continue
        if code not in LEAGUE_REGISTRY:
            valid = ", ".join(sorted(LEAGUE_REGISTRY.keys()))
            raise ValueError(f"Unknown league code {code!r}. Supported: {valid}")
        if code not in normalized:
            normalized.append(code)
    return normalized


def validate_season_codes(codes: List[str]) -> List[str]:
    """Validate 4-digit season codes (e.g., '2122', '2526')."""
    normalized: List[str] = []
    for raw in codes:
        code = raw.strip()
        if not code:
            continue
        season_code_to_understat_year(code)
        if code not in normalized:
            normalized.append(code)
    return normalized


def is_local_host(hostname: Optional[str]) -> bool:
    return (hostname or "").lower() in {"127.0.0.1", "localhost", "::1"}


def get_database_url(required: bool = True) -> Optional[str]:
    """
    Resolve SUPABASE_DB_URL from environment with validation.
    Emits advisory warnings if Supabase direct IPv6 host (`db.*.supabase.co`)
    or Transaction Pooler port (`6543`) is detected instead of Session Pooler (`5432`).
    """
    url = os.environ.get("SUPABASE_DB_URL", "").strip()
    if not url:
        if required:
            raise RuntimeError(
                "SUPABASE_DB_URL is not set. Retrieve the Supabase Session Pooler URI "
                "(aws-0-<region>.pooler.supabase.com:5432) from Supabase Dashboard -> Connect "
                "and export SUPABASE_DB_URL before running database commands."
            )
        return None

    parsed = urlparse(url)
    if parsed.scheme not in {"postgres", "postgresql"}:
        raise ValueError(
            f"SUPABASE_DB_URL must start with postgresql:// or postgres:// (got scheme {parsed.scheme!r})"
        )
    if not parsed.hostname:
        raise ValueError("SUPABASE_DB_URL is missing a hostname.")

    host = parsed.hostname.lower()
    port = parsed.port or 5432

    if host.startswith("db.") and host.endswith(".supabase.co"):
        logger.warning(
            "SUPABASE_DB_URL appears to use Supabase Direct Connection (%s), which is IPv6-only "
            "and may fail on IPv4-only runners (e.g. GitHub Actions). Prefer Session Pooler "
            "(aws-0-<region>.pooler.supabase.com:5432).",
            host,
        )
    if host.endswith(".pooler.supabase.com") and port == 6543:
        logger.warning(
            "SUPABASE_DB_URL uses port 6543 (Transaction Pooler). DDL migrations and prepared "
            "statements work more reliably on Session Pooler port 5432."
        )

    return url
