"""
SALMO / HandicapLab — Football-Data.co.uk Historical CSV Downloader & Parser.

Features:
- Deterministic direct CSV downloads from football-data.co.uk/mmz4281/{season}/{league}.csv
- SHA-256 content hashing to skip unchanged seasons in archive.ingestion_runs
- Robust handling of UTF-8 BOM / Latin-1 encoding, trailing empty lines,
  DD/MM/YY vs DD/MM/YYYY dates, missing legacy columns, and whitespace/NA numeric cells.
"""

from __future__ import annotations

import csv
import hashlib
import io
import logging
import math
import time
from dataclasses import dataclass
from datetime import date, datetime, time as dt_time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from pipelines.archive.config import (
    DEFAULT_EXTRA_MIN_SEASON_YEAR,
    FOOTBALL_DATA_BASE_URL,
    FOOTBALL_DATA_DELAY_SEC,
    FOOTBALL_DATA_EXTRA_BASE_URL,
    HTTP_MAX_RETRIES,
    HTTP_TIMEOUT_SEC,
    POLITE_SCRAPE_MIN_DELAY_SEC,
    USER_AGENT,
)

logger = logging.getLogger(__name__)

_NULL_TOKENS = {"", "na", "n/a", "null", "none", "nan", "-"}


@dataclass
class FootballDataFetchResult:
    league_code: str
    season_code: str
    source_url: str
    raw_bytes: bytes
    content_sha256: str
    from_local: bool = False


def build_football_data_url(league_code: str, season_code: str) -> str:
    return f"{FOOTBALL_DATA_BASE_URL}/{season_code}/{league_code}.csv"


def build_football_data_extra_url(league_code: str) -> str:
    return f"{FOOTBALL_DATA_EXTRA_BASE_URL}/{league_code.upper()}.csv"


def extract_extra_season_start_year(raw_season: Optional[str], match_date: date) -> int:
    """Extract the 4-digit starting year of a `/new/*.csv` Season value ('2024/2025' -> 2024, '2024' -> 2024)."""
    val = (raw_season or "").strip()
    if "/" in val:
        first = val.split("/", 1)[0].strip()
        if len(first) == 4 and first.isdigit():
            return int(first)
    if len(val) == 4 and val.isdigit():
        return int(val)
    return match_date.year


def normalize_extra_season_code(raw_season: Optional[str], match_date: date) -> str:
    """Normalize `/new/*.csv` Season column ('2025/2026' -> '2526', '2025' -> '2025') cleanly."""
    val = (raw_season or "").strip()
    if "/" in val:
        parts = [p.strip() for p in val.split("/", 1)]
        if len(parts[0]) == 4 and len(parts[1]) == 4 and parts[0].isdigit() and parts[1].isdigit():
            return f"{parts[0][2:]}{parts[1][2:]}"
    if len(val) == 4 and val.isdigit():
        return val
    return str(match_date.year)


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_csv_bytes(raw_bytes: bytes) -> str:
    """Decode Football-Data CSV bytes handling UTF-8 BOM and Latin-1 fallback."""
    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1")


def parse_fd_date(raw: Optional[str]) -> Optional[date]:
    """Parse DD/MM/YYYY, DD/MM/YY, or YYYY-MM-DD date strings."""
    if not raw:
        return None
    val = raw.strip()
    if not val:
        return None
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y-%m-%d", "%d-%m-%Y", "%d-%m-%y"):
        try:
            return datetime.strptime(val, fmt).date()
        except ValueError:
            continue
    logger.warning("Unparseable Football-Data date: %r", raw)
    return None


def parse_fd_time(raw: Optional[str]) -> Optional[dt_time]:
    """Parse HH:MM or HH:MM:SS time strings (older seasons lack Time column)."""
    if not raw:
        return None
    val = raw.strip()
    if not val or val.lower() in _NULL_TOKENS:
        return None
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(val, fmt).time()
        except ValueError:
            continue
    return None


def parse_int(raw: Optional[str]) -> Optional[int]:
    if raw is None:
        return None
    val = str(raw).strip()
    if val.lower() in _NULL_TOKENS:
        return None
    try:
        num = float(val)
        if not math.isfinite(num):
            return None
        return int(round(num))
    except ValueError:
        return None


def parse_float(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    val = str(raw).strip()
    if val.lower() in _NULL_TOKENS:
        return None
    try:
        num = float(val)
        if not math.isfinite(num):
            return None
        return num
    except ValueError:
        return None


def _get_first(row: Dict[str, str], keys: Sequence[str]) -> Optional[str]:
    for k in keys:
        if k in row and row[k] is not None and str(row[k]).strip() != "":
            return row[k]
    return None


def parse_football_data_csv(
    raw_bytes: bytes,
    league_code: str,
    season_code: str,
) -> List[Dict[str, Any]]:
    """
    Parse Football-Data.co.uk CSV bytes into normalized dicts ready for `archive.raw_football_data`.
    Gracefully handles missing columns across older seasons, BOM/Latin-1 encodings,
    trailing blank rows, and whitespace/NA numeric tokens.
    """
    text = decode_csv_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []

    parsed_rows: List[Dict[str, Any]] = []
    for raw_row in reader:
        if not raw_row:
            continue
        # Normalize header keys (strip accidental BOM / leading/trailing whitespace)
        row: Dict[str, str] = {}
        for k, v in raw_row.items():
            if k is None:
                continue
            clean_key = k.lstrip("\ufeff").strip()
            row[clean_key] = v.strip() if isinstance(v, str) else ""

        match_date = parse_fd_date(_get_first(row, ("Date",)))
        home_team = (_get_first(row, ("HomeTeam", "Home")) or "").strip()
        away_team = (_get_first(row, ("AwayTeam", "Away")) or "").strip()

        # Ignore trailing empty padding, but do not silently lose malformed fixtures.
        if not match_date or not home_team or not away_team:
            if any(row.values()):
                logger.warning(
                    "Skipping malformed Football-Data fixture: %s %s CSV line %d date=%r home=%r away=%r",
                    league_code, season_code, reader.line_num, row.get("Date"), home_team, away_team,
                )
            continue

        fthg = parse_int(_get_first(row, ("FTHG", "HG")))
        ftag = parse_int(_get_first(row, ("FTAG", "AG")))
        ftr_raw = (_get_first(row, ("FTR", "Res")) or "").upper()
        ftr = ftr_raw if ftr_raw in {"H", "D", "A"} else None
        if ftr is None and fthg is not None and ftag is not None:
            ftr = "H" if fthg > ftag else ("A" if ftag > fthg else "D")

        hthg = parse_int(_get_first(row, ("HTHG",)))
        htag = parse_int(_get_first(row, ("HTAG",)))
        htr_raw = (_get_first(row, ("HTR",)) or "").upper()
        htr = htr_raw if htr_raw in {"H", "D", "A"} else None

        referee = (_get_first(row, ("Referee",)) or "").strip() or None

        parsed_rows.append(
            {
                "league_code": league_code.upper(),
                "season_code": season_code,
                "match_date": match_date,
                "match_time": parse_fd_time(_get_first(row, ("Time",))),
                "home_team_raw": home_team,
                "away_team_raw": away_team,
                "referee": referee,
                "fthg": fthg,
                "ftag": ftag,
                "ftr": ftr,
                "hthg": hthg,
                "htag": htag,
                "htr": htr,
                "hs": parse_int(_get_first(row, ("HS",))),
                "as_shots": parse_int(_get_first(row, ("AS",))),
                "hst": parse_int(_get_first(row, ("HST",))),
                "ast": parse_int(_get_first(row, ("AST",))),
                "hf": parse_int(_get_first(row, ("HF",))),
                "af": parse_int(_get_first(row, ("AF",))),
                "hc": parse_int(_get_first(row, ("HC",))),
                "ac": parse_int(_get_first(row, ("AC",))),
                "hy": parse_int(_get_first(row, ("HY",))),
                "ay": parse_int(_get_first(row, ("AY",))),
                "hr": parse_int(_get_first(row, ("HR",))),
                "ar": parse_int(_get_first(row, ("AR",))),
                # Pinnacle Opening Odds
                "psh": parse_float(_get_first(row, ("PSH",))),
                "psd": parse_float(_get_first(row, ("PSD",))),
                "psa": parse_float(_get_first(row, ("PSA",))),
                "p_over_25": parse_float(_get_first(row, ("P>2.5", "PS>2.5"))),
                "p_under_25": parse_float(_get_first(row, ("P<2.5", "PS<2.5"))),
                "ah_line_open": parse_float(_get_first(row, ("AHh", "BbAHh"))),
                "pahh": parse_float(_get_first(row, ("PAHH",))),
                "paha": parse_float(_get_first(row, ("PAHA",))),
                # Pinnacle Closing Odds
                "psch": parse_float(_get_first(row, ("PSCH",))),
                "pscd": parse_float(_get_first(row, ("PSCD",))),
                "psca": parse_float(_get_first(row, ("PSCA",))),
                "pc_over_25": parse_float(_get_first(row, ("PC>2.5", "PSC>2.5"))),
                "pc_under_25": parse_float(_get_first(row, ("PC<2.5", "PSC<2.5"))),
                "ah_line_close": parse_float(_get_first(row, ("AHCh",))),
                "pcahh": parse_float(_get_first(row, ("PCAHH",))),
                "pcaha": parse_float(_get_first(row, ("PCAHA",))),
                # Soft / Retail Benchmarks
                "b365h": parse_float(_get_first(row, ("B365H",))),
                "b365d": parse_float(_get_first(row, ("B365D",))),
                "b365a": parse_float(_get_first(row, ("B365A",))),
                "b365_over_25": parse_float(_get_first(row, ("B365>2.5",))),
                "b365_under_25": parse_float(_get_first(row, ("B365<2.5",))),
                "b365ahh": parse_float(_get_first(row, ("B365AHH",))),
                "b365aha": parse_float(_get_first(row, ("B365AHA",))),
                "b365ch": parse_float(_get_first(row, ("B365CH",))),
                "b365cd": parse_float(_get_first(row, ("B365CD",))),
                "b365ca": parse_float(_get_first(row, ("B365CA",))),
                "max_h": parse_float(_get_first(row, ("MaxH", "BbMxH"))),
                "max_d": parse_float(_get_first(row, ("MaxD", "BbMxD"))),
                "max_a": parse_float(_get_first(row, ("MaxA", "BbMxA"))),
                "avg_h": parse_float(_get_first(row, ("AvgH", "BbAvH"))),
                "avg_d": parse_float(_get_first(row, ("AvgD", "BbAvD"))),
                "avg_a": parse_float(_get_first(row, ("AvgA", "BbAvA"))),
                "max_over_25": parse_float(_get_first(row, ("Max>2.5", "BbMx>2.5"))),
                "max_under_25": parse_float(_get_first(row, ("Max<2.5", "BbMx<2.5"))),
                "avg_over_25": parse_float(_get_first(row, ("Avg>2.5", "BbAv>2.5"))),
                "avg_under_25": parse_float(_get_first(row, ("Avg<2.5", "BbAv<2.5"))),
                "max_ahh": parse_float(_get_first(row, ("MaxAHH", "BbMxAHH"))),
                "max_aha": parse_float(_get_first(row, ("MaxAHA", "BbMxAHA"))),
                "avg_ahh": parse_float(_get_first(row, ("AvgAHH", "BbAvAHH"))),
                "avg_aha": parse_float(_get_first(row, ("AvgAHA", "BbAvAHA"))),
                # Betfair Exchange Opening Odds (1X2, O/U 2.5, AH)
                "bfeh": parse_float(_get_first(row, ("BFEH",))),
                "bfed": parse_float(_get_first(row, ("BFED",))),
                "bfea": parse_float(_get_first(row, ("BFEA",))),
                "bfe_over_25": parse_float(_get_first(row, ("BFE>2.5",))),
                "bfe_under_25": parse_float(_get_first(row, ("BFE<2.5",))),
                "bfeahh": parse_float(_get_first(row, ("BFEAHH",))),
                "bfeaha": parse_float(_get_first(row, ("BFEAHA",))),
                # Betfair Exchange Closing Odds (1X2, O/U 2.5, AH)
                "bfech": parse_float(_get_first(row, ("BFECH",))),
                "bfecd": parse_float(_get_first(row, ("BFECD",))),
                "bfeca": parse_float(_get_first(row, ("BFECA",))),
                "bfec_over_25": parse_float(_get_first(row, ("BFEC>2.5",))),
                "bfec_under_25": parse_float(_get_first(row, ("BFEC<2.5",))),
                "bfecahh": parse_float(_get_first(row, ("BFECAHH",))),
                "bfecaha": parse_float(_get_first(row, ("BFECAHA",))),
                # Closing Market Max/Avg & Bet365 Closing O/U + AH
                "max_ch": parse_float(_get_first(row, ("MaxCH",))),
                "max_cd": parse_float(_get_first(row, ("MaxCD",))),
                "max_ca": parse_float(_get_first(row, ("MaxCA",))),
                "avg_ch": parse_float(_get_first(row, ("AvgCH",))),
                "avg_cd": parse_float(_get_first(row, ("AvgCD",))),
                "avg_ca": parse_float(_get_first(row, ("AvgCA",))),
                "b365c_over_25": parse_float(_get_first(row, ("B365C>2.5",))),
                "b365c_under_25": parse_float(_get_first(row, ("B365C<2.5",))),
                "max_c_over_25": parse_float(_get_first(row, ("MaxC>2.5",))),
                "max_c_under_25": parse_float(_get_first(row, ("MaxC<2.5",))),
                "avg_c_over_25": parse_float(_get_first(row, ("AvgC>2.5",))),
                "avg_c_under_25": parse_float(_get_first(row, ("AvgC<2.5",))),
                "b365cahh": parse_float(_get_first(row, ("B365CAHH",))),
                "b365caha": parse_float(_get_first(row, ("B365CAHA",))),
                "max_cahh": parse_float(_get_first(row, ("MaxCAHH",))),
                "max_caha": parse_float(_get_first(row, ("MaxCAHA",))),
                "avg_cahh": parse_float(_get_first(row, ("AvgCAHH",))),
                "avg_caha": parse_float(_get_first(row, ("AvgCAHA",))),
                # Optional 2627+ Football-Data xG columns
                "fd_hxg": parse_float(_get_first(row, ("HxG",))),
                "fd_axg": parse_float(_get_first(row, ("AxG",))),
                "raw_extra": None,
            }
        )

    return parsed_rows


def _find_local_csv(local_dir: Optional[Path], league_code: str, season_code: str) -> Optional[Path]:
    if not local_dir or not local_dir.exists():
        return None
    candidates = [
        local_dir / f"{season_code}_{league_code}.csv",
        local_dir / season_code / f"{league_code}.csv",
        local_dir / f"{league_code}_{season_code}.csv",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def fetch_football_data_csv(
    league_code: str,
    season_code: str,
    *,
    local_dir: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    prefer_local: bool = False,
    polite_delay: float = FOOTBALL_DATA_DELAY_SEC,
) -> Optional[FootballDataFetchResult]:
    """
    Download a Football-Data.co.uk CSV with exponential backoff, or load from local cache.
    Returns None when the remote resource returns 404 (e.g., future/unavailable season).
    """
    url = build_football_data_url(league_code, season_code)

    if prefer_local:
        local_path = _find_local_csv(local_dir, league_code, season_code)
        if local_path:
            raw_bytes = local_path.read_bytes()
            return FootballDataFetchResult(
                league_code=league_code,
                season_code=season_code,
                source_url=str(local_path),
                raw_bytes=raw_bytes,
                content_sha256=compute_sha256(raw_bytes),
                from_local=True,
            )

    import httpx  # type: ignore

    headers = {"User-Agent": USER_AGENT, "Accept": "text/csv,*/*;q=0.8"}
    last_error: Optional[Exception] = None

    for attempt in range(1, HTTP_MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT_SEC, follow_redirects=True, headers=headers) as client:
                resp = client.get(url)
            if resp.status_code == 404:
                logger.info("Football-Data CSV not available yet (404): %s", url)
                return None
            if resp.status_code in {429, 500, 502, 503, 504}:
                wait = (2 ** (attempt - 1)) * 1.5
                logger.warning("HTTP %d from %s (attempt %d/%d); retrying in %.1fs", resp.status_code, url, attempt, HTTP_MAX_RETRIES, wait)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            raw_bytes = resp.content
            if cache_dir is not None:
                cache_path = cache_dir / "football_data" / f"{season_code}_{league_code}.csv"
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_bytes(raw_bytes)
            if polite_delay > 0:
                time.sleep(polite_delay)
            return FootballDataFetchResult(
                league_code=league_code,
                season_code=season_code,
                source_url=url,
                raw_bytes=raw_bytes,
                content_sha256=compute_sha256(raw_bytes),
                from_local=False,
            )
        except Exception as exc:
            last_error = exc
            if attempt < HTTP_MAX_RETRIES:
                wait = (2 ** (attempt - 1)) * 1.5
                logger.warning("Error fetching %s (attempt %d/%d): %s; retrying in %.1fs", url, attempt, HTTP_MAX_RETRIES, exc, wait)
                time.sleep(wait)

    # Fallback to local copy if network failed and a local file exists
    local_path = _find_local_csv(local_dir, league_code, season_code)
    if local_path:
        logger.warning("Network download failed for %s; falling back to local file %s", url, local_path)
        raw_bytes = local_path.read_bytes()
        return FootballDataFetchResult(
            league_code=league_code,
            season_code=season_code,
            source_url=str(local_path),
            raw_bytes=raw_bytes,
            content_sha256=compute_sha256(raw_bytes),
            from_local=True,
        )

    raise RuntimeError(f"Failed to fetch Football-Data CSV {url} after {HTTP_MAX_RETRIES} attempts: {last_error}")


def parse_football_data_extra_csv(
    raw_bytes: bytes,
    league_code: str,
    *,
    min_year: int = DEFAULT_EXTRA_MIN_SEASON_YEAR,
) -> List[Dict[str, Any]]:
    """
    Parse Football-Data.co.uk `/new/{CODE}.csv` multi-season files (AUT, DNK, JPN, POL, SWZ, USA, BRA, SWE, NOR)
    into normalized dicts compatible with `archive.raw_football_data` & `build_canonical_records`.
    Maps `season_code` strictly per row (`YYYY/YYYY` -> `YYZZ`, `YYYY` -> `YYYY`) and filters
    out seasons starting before `min_year` (default 2021) to prevent Free-Tier storage bloat.
    Note: `/new/*.csv` publishes closing 1X2 odds (`PSCH`, `BFECH`, `MaxCH`, `AvgCH`, `B365CH`);
    opening odds fields remain `None` and missing closing headers stay `None` (never fabricated).
    """
    text = decode_csv_bytes(raw_bytes)
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return []

    parsed_rows: List[Dict[str, Any]] = []
    lg_upper = league_code.upper()
    for raw_row in reader:
        if not raw_row:
            continue
        row: Dict[str, str] = {}
        for k, v in raw_row.items():
            if k is None:
                continue
            row[k.lstrip("\ufeff").strip()] = v.strip() if isinstance(v, str) else ""

        match_date = parse_fd_date(_get_first(row, ("Date",)))
        home_team = (_get_first(row, ("Home", "HomeTeam")) or "").strip()
        away_team = (_get_first(row, ("Away", "AwayTeam")) or "").strip()
        if not match_date or not home_team or not away_team:
            if any(row.values()):
                logger.warning(
                    "Skipping malformed Football-Data /new/ fixture: %s CSV line %d date=%r home=%r away=%r",
                    lg_upper, reader.line_num, row.get("Date"), home_team, away_team,
                )
            continue

        raw_season = _get_first(row, ("Season",))
        if extract_extra_season_start_year(raw_season, match_date) < min_year:
            continue

        season_code = normalize_extra_season_code(raw_season, match_date)
        fthg = parse_int(_get_first(row, ("HG", "FTHG")))
        ftag = parse_int(_get_first(row, ("AG", "FTAG")))
        ftr_raw = (_get_first(row, ("Res", "FTR")) or "").upper()
        ftr = ftr_raw if ftr_raw in {"H", "D", "A"} else None
        if ftr is None and fthg is not None and ftag is not None:
            ftr = "H" if fthg > ftag else ("A" if ftag > fthg else "D")

        parsed_rows.append(
            {
                "league_code": lg_upper,
                "season_code": season_code,
                "match_date": match_date,
                "match_time": parse_fd_time(_get_first(row, ("Time",))),
                "home_team_raw": home_team,
                "away_team_raw": away_team,
                "referee": None,
                "fthg": fthg,
                "ftag": ftag,
                "ftr": ftr,
                "hthg": None,
                "htag": None,
                "htr": None,
                "hs": None,
                "as_shots": None,
                "hst": None,
                "ast": None,
                "hf": None,
                "af": None,
                "hc": None,
                "ac": None,
                "hy": None,
                "ay": None,
                "hr": None,
                "ar": None,
                # `/new/*.csv` does not carry opening odds
                "psh": None,
                "psd": None,
                "psa": None,
                "p_over_25": None,
                "p_under_25": None,
                "ah_line_open": None,
                "pahh": None,
                "paha": None,
                # Pinnacle Closing 1X2 Odds
                "psch": parse_float(_get_first(row, ("PSCH",))),
                "pscd": parse_float(_get_first(row, ("PSCD",))),
                "psca": parse_float(_get_first(row, ("PSCA",))),
                "pc_over_25": None,
                "pc_under_25": None,
                "ah_line_close": None,
                "pcahh": None,
                "pcaha": None,
                # Bet365 & Market Closing Benchmarks
                "b365h": None,
                "b365d": None,
                "b365a": None,
                "b365_over_25": None,
                "b365_under_25": None,
                "b365ahh": None,
                "b365aha": None,
                "b365ch": parse_float(_get_first(row, ("B365CH",))),
                "b365cd": parse_float(_get_first(row, ("B365CD",))),
                "b365ca": parse_float(_get_first(row, ("B365CA",))),
                "max_h": None,
                "max_d": None,
                "max_a": None,
                "avg_h": None,
                "avg_d": None,
                "avg_a": None,
                "max_over_25": None,
                "max_under_25": None,
                "avg_over_25": None,
                "avg_under_25": None,
                "max_ahh": None,
                "max_aha": None,
                "avg_ahh": None,
                "avg_aha": None,
                "bfeh": None,
                "bfed": None,
                "bfea": None,
                "bfe_over_25": None,
                "bfe_under_25": None,
                "bfeahh": None,
                "bfeaha": None,
                "bfech": parse_float(_get_first(row, ("BFECH",))),
                "bfecd": parse_float(_get_first(row, ("BFECD",))),
                "bfeca": parse_float(_get_first(row, ("BFECA",))),
                "bfec_over_25": None,
                "bfec_under_25": None,
                "bfecahh": None,
                "bfecaha": None,
                "max_ch": parse_float(_get_first(row, ("MaxCH",))),
                "max_cd": parse_float(_get_first(row, ("MaxCD",))),
                "max_ca": parse_float(_get_first(row, ("MaxCA",))),
                "avg_ch": parse_float(_get_first(row, ("AvgCH",))),
                "avg_cd": parse_float(_get_first(row, ("AvgCD",))),
                "avg_ca": parse_float(_get_first(row, ("AvgCA",))),
                "b365c_over_25": None,
                "b365c_under_25": None,
                "max_c_over_25": None,
                "max_c_under_25": None,
                "avg_c_over_25": None,
                "avg_c_under_25": None,
                "b365cahh": None,
                "b365caha": None,
                "max_cahh": None,
                "max_caha": None,
                "avg_cahh": None,
                "avg_caha": None,
                "fd_hxg": None,
                "fd_axg": None,
                "raw_extra": None,
            }
        )

    return parsed_rows


def fetch_football_data_extra_csv(
    league_code: str,
    *,
    local_dir: Optional[Path] = None,
    cache_dir: Optional[Path] = None,
    prefer_local: bool = False,
    polite_delay: float = POLITE_SCRAPE_MIN_DELAY_SEC,
) -> Optional[FootballDataFetchResult]:
    """Download a Football-Data.co.uk `/new/{CODE}.csv` file politely or load from local cache."""
    lg_upper = league_code.upper()
    url = build_football_data_extra_url(lg_upper)
    cached_file = (cache_dir / "football_data_extra" / f"{lg_upper}.csv") if cache_dir is not None else None
    local_candidates = []
    if local_dir is not None:
        local_candidates.extend([local_dir / f"{lg_upper}.csv", local_dir / "new" / f"{lg_upper}.csv"])
    if cached_file is not None:
        local_candidates.append(cached_file)

    if prefer_local:
        for cand in local_candidates:
            if cand.is_file():
                raw_bytes = cand.read_bytes()
                return FootballDataFetchResult(
                    league_code=lg_upper,
                    season_code="extra",
                    source_url=str(cand),
                    raw_bytes=raw_bytes,
                    content_sha256=compute_sha256(raw_bytes),
                    from_local=True,
                )

    import httpx  # type: ignore

    headers = {"User-Agent": USER_AGENT, "Accept": "text/csv,*/*;q=0.8"}
    effective_delay = max(POLITE_SCRAPE_MIN_DELAY_SEC, polite_delay) if polite_delay > 0 else 0.0
    last_error: Optional[Exception] = None

    for attempt in range(1, HTTP_MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT_SEC, follow_redirects=True, headers=headers) as client:
                resp = client.get(url)
            if resp.status_code in {403, 404, 429}:
                logger.warning("Football-Data extra CSV %s stopped gracefully (HTTP %d)", url, resp.status_code)
                for cand in local_candidates:
                    if cand.is_file():
                        raw_bytes = cand.read_bytes()
                        return FootballDataFetchResult(
                            league_code=lg_upper,
                            season_code="extra",
                            source_url=str(cand),
                            raw_bytes=raw_bytes,
                            content_sha256=compute_sha256(raw_bytes),
                            from_local=True,
                        )
                return None
            if resp.status_code in {500, 502, 503, 504}:
                wait = (2 ** (attempt - 1)) * 2.0
                time.sleep(wait)
                continue
            resp.raise_for_status()
            raw_bytes = resp.content
            if cached_file is not None:
                cached_file.parent.mkdir(parents=True, exist_ok=True)
                cached_file.write_bytes(raw_bytes)
            if effective_delay > 0:
                time.sleep(effective_delay)
            return FootballDataFetchResult(
                league_code=lg_upper,
                season_code="extra",
                source_url=url,
                raw_bytes=raw_bytes,
                content_sha256=compute_sha256(raw_bytes),
                from_local=False,
            )
        except Exception as exc:
            last_error = exc
            if attempt < HTTP_MAX_RETRIES:
                time.sleep((2 ** (attempt - 1)) * 2.0)

    for cand in local_candidates:
        if cand.is_file():
            raw_bytes = cand.read_bytes()
            return FootballDataFetchResult(
                league_code=lg_upper,
                season_code="extra",
                source_url=str(cand),
                raw_bytes=raw_bytes,
                content_sha256=compute_sha256(raw_bytes),
                from_local=True,
            )
    raise RuntimeError(f"Failed to fetch Football-Data extra CSV {url}: {last_error}")
