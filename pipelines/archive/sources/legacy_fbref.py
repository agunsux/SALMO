"""
SALMO / HandicapLab — Optional Read-Only Legacy FBref Historical Importer (Pre-2026 ONLY).

IMPORTANT:
Opta advanced stats were discontinued on FBref in January 2026.
This module NEVER scrapes live FBref endpoints; it exclusively loads pre-2026
archived CSV or Parquet files and hard-enforces `match_date < 2026-01-01`.
"""

from __future__ import annotations

import csv
import logging
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from pipelines.archive.sources.football_data import parse_float

logger = logging.getLogger(__name__)

FBREF_CUTOFF_DATE = date(2026, 1, 1)


def _parse_iso_or_euro_date(raw: Any) -> Optional[date]:
    if isinstance(raw, date) and not isinstance(raw, datetime):
        return raw
    if isinstance(raw, datetime):
        return raw.date()
    if not raw:
        return None
    val = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y"):
        try:
            return datetime.strptime(val, fmt).date()
        except ValueError:
            continue
    return None


def load_legacy_fbref_file(
    file_path: Path,
    league_code: str,
    season_code: str,
) -> List[Dict[str, Any]]:
    """
    Load pre-2026 archived FBref CSV or Parquet rows.
    Any row with match_date >= 2026-01-01 is rejected with a warning.
    """
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Legacy FBref archive file not found: {path}")

    suffix = path.suffix.lower()
    raw_records: List[Dict[str, Any]] = []

    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", errors="replace") as f:
            for row in csv.DictReader(f):
                raw_records.append({k.strip(): v for k, v in row.items() if k is not None})
    elif suffix == ".parquet":
        try:
            import pandas as pd  # type: ignore
        except ImportError as exc:
            raise RuntimeError("pandas + pyarrow are required to import Parquet legacy FBref files.") from exc
        df = pd.read_parquet(path)
        raw_records = df.to_dict(orient="records")
    else:
        raise ValueError(f"Unsupported legacy FBref file format: {suffix} (use .csv or .parquet)")

    accepted: List[Dict[str, Any]] = []
    skipped_post_cutoff = 0

    for rec in raw_records:
        dt = _parse_iso_or_euro_date(rec.get("match_date") or rec.get("Date") or rec.get("date"))
        home = str(rec.get("home_team_raw") or rec.get("Home") or rec.get("home_team") or "").strip()
        away = str(rec.get("away_team_raw") or rec.get("Away") or rec.get("away_team") or "").strip()

        if not dt or not home or not away:
            continue

        if dt >= FBREF_CUTOFF_DATE:
            skipped_post_cutoff += 1
            continue

        accepted.append(
            {
                "league_code": league_code.upper(),
                "season_code": season_code,
                "match_date": dt,
                "home_team_raw": home,
                "away_team_raw": away,
                "home_xg": parse_float(rec.get("home_xg") or rec.get("xG")),
                "away_xg": parse_float(rec.get("away_xg") or rec.get("xG.1")),
                "home_npxg": parse_float(rec.get("home_npxg") or rec.get("npxG")),
                "away_npxg": parse_float(rec.get("away_npxg") or rec.get("npxG.1")),
                "home_poss": parse_float(rec.get("home_poss") or rec.get("Poss")),
                "away_poss": parse_float(rec.get("away_poss") or rec.get("Poss.1")),
                "raw_extra": None,
            }
        )

    if skipped_post_cutoff > 0:
        logger.warning(
            "Skipped %d rows from %s with match_date >= 2026-01-01 "
            "(FBref Opta advanced stats discontinued Jan 2026).",
            skipped_post_cutoff,
            path.name,
        )

    return accepted
