"""
SALMO / HandicapLab — Polite Understat Match-Level xG & Advanced Stats Extractor.

Features:
- Supports Top 5 European leagues (EPL, La_liga, Bundesliga, Serie_A, Ligue_1)
- Extracts BOTH match-level xG/goals/forecast (`datesData`) AND team-level
  npxG, deep completions, and PPDA (`teamsData`) in ONE HTTP request per league-season
- Supports Understat XHR JSON endpoint (`getLeagueData`) with HTML regex fallback
- Polite 2.5s-4.0s jittered delay between requests, exponential backoff, and disk cache
- Strictly ingests completed matches (`isResult == True`) to prevent look-ahead leakage
"""

from __future__ import annotations

import codecs
import hashlib
import json
import logging
import math
import random
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pipelines.archive.config import (
    HTTP_MAX_RETRIES,
    HTTP_TIMEOUT_SEC,
    LEAGUE_REGISTRY,
    UNDERSTAT_BASE_URL,
    UNDERSTAT_MAX_DELAY_SEC,
    UNDERSTAT_MIN_DELAY_SEC,
    USER_AGENT,
)

logger = logging.getLogger(__name__)

_DATES_RE = re.compile(r"var\s+datesData\s*=\s*JSON\.parse\('([^']+)'\)")
_TEAMS_RE = re.compile(r"var\s+teamsData\s*=\s*JSON\.parse\('([^']+)'\)")


class UnderstatMaintenanceError(RuntimeError):
    """Raised when Understat returns its maintenance / outage page (HTTP 200 with /css/errors.css)."""


def is_understat_maintenance_html(body: str) -> bool:
    lower = body.lower()
    return "/css/errors.css" in lower or "we will come back soon" in lower


@dataclass
class UnderstatFetchResult:
    league_code: str
    season_year: int
    source_url: str
    content_sha256: str
    dates_data: List[Dict[str, Any]]
    teams_data: Dict[str, Any]
    from_cache: bool = False


def _decode_understat_json_literal(escaped: str) -> Any:
    """Decode Understat's hex-escaped JS string literal (\\x7B...\\x7D) into JSON."""
    unescaped = codecs.decode(escaped, "unicode_escape")
    return json.loads(unescaped)


def extract_league_payload_from_html(html: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Extract `datesData` and `teamsData` JSON payloads from an Understat league HTML page."""
    if is_understat_maintenance_html(html):
        raise UnderstatMaintenanceError(
            "Understat.com is currently serving a maintenance page ('We will come back soon'). "
            "Retry later or supply a local cache via --cache-dir."
        )
    dates_match = _DATES_RE.search(html)
    if not dates_match:
        raise ValueError("Could not locate `datesData` JSON payload in Understat HTML response.")
    dates_data = _decode_understat_json_literal(dates_match.group(1))

    teams_data: Dict[str, Any] = {}
    teams_match = _TEAMS_RE.search(html)
    if teams_match:
        try:
            teams_data = _decode_understat_json_literal(teams_match.group(1))
        except Exception as exc:
            logger.warning("Failed to parse Understat `teamsData` block: %s", exc)
    return dates_data, teams_data


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        num = float(val)
        return num if math.isfinite(num) else None
    except (ValueError, TypeError):
        return None


def _safe_int(val: Any) -> Optional[int]:
    num = _safe_float(val)
    return int(round(num)) if num is not None else None


def _compute_ppda(ppda_obj: Any) -> Optional[float]:
    """Compute PPDA ratio = att / def from Understat's {'att': int, 'def': int} dict."""
    if isinstance(ppda_obj, (int, float)):
        return float(ppda_obj) if math.isfinite(float(ppda_obj)) else None
    if not isinstance(ppda_obj, dict):
        return None
    att = _safe_float(ppda_obj.get("att"))
    defense = _safe_float(ppda_obj.get("def"))
    if att is None or defense is None:
        return None
    return round(att / max(defense, 1.0), 3)


def _index_teams_history(teams_data: Dict[str, Any]) -> Dict[Tuple[str, str, str], Dict[str, Any]]:
    """
    Build lookup keyed by (team_title, YYYY-MM-DD, 'h'|'a') from Understat `teamsData`.
    Enables attaching npxG, deep completions, and PPDA to every match in `datesData`.
    """
    index: Dict[Tuple[str, str, str], Dict[str, Any]] = {}
    if not isinstance(teams_data, dict):
        return index

    for team_entry in teams_data.values():
        if not isinstance(team_entry, dict):
            continue
        title = str(team_entry.get("title") or "").strip()
        history = team_entry.get("history") or []
        if not title or not isinstance(history, list):
            continue
        for item in history:
            if not isinstance(item, dict):
                continue
            dt_str = str(item.get("date") or "").strip()
            h_a = str(item.get("h_a") or "").strip().lower()
            if len(dt_str) >= 10 and h_a in {"h", "a"}:
                index[(title, dt_str[:10], h_a)] = item
    return index


def parse_understat_datetime(raw: str) -> datetime:
    """Parse Understat UTC timestamp string ('YYYY-MM-DD HH:MM:SS' or ISO-8601)."""
    val = raw.strip()
    if val.endswith("Z"):
        val = val[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(val)
    except ValueError:
        dt = datetime.strptime(val, "%Y-%m-%d %H:%M:%S")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def parse_understat_matches(
    dates_data: List[Dict[str, Any]],
    teams_data: Dict[str, Any],
    league_code: str,
    season_year: int,
) -> List[Dict[str, Any]]:
    """
    Transform Understat `datesData` + `teamsData` into normalized rows for `archive.raw_understat`.
    Filters strictly to completed matches (`isResult == True`).
    """
    team_index = _index_teams_history(teams_data)
    rows: List[Dict[str, Any]] = []

    for match in dates_data:
        if not isinstance(match, dict):
            continue
        if not match.get("isResult"):
            continue

        match_id = _safe_int(match.get("id"))
        dt_raw = match.get("datetime")
        h_obj = match.get("h") or {}
        a_obj = match.get("a") or {}
        home_raw = str(h_obj.get("title") or "").strip()
        away_raw = str(a_obj.get("title") or "").strip()

        if match_id is None or not dt_raw or not home_raw or not away_raw:
            continue

        kickoff_utc = parse_understat_datetime(str(dt_raw))
        date_key = kickoff_utc.strftime("%Y-%m-%d")

        goals = match.get("goals") or {}
        xg = match.get("xG") or {}
        forecast = match.get("forecast") or {}

        home_team_hist = team_index.get((home_raw, date_key, "h"), {})
        away_team_hist = team_index.get((away_raw, date_key, "a"), {})

        rows.append(
            {
                "understat_match_id": match_id,
                "league_code": league_code.upper(),
                "season_year": int(season_year),
                "kickoff_utc": kickoff_utc,
                "home_team_raw": home_raw,
                "away_team_raw": away_raw,
                "home_goals": _safe_int(goals.get("h")),
                "away_goals": _safe_int(goals.get("a")),
                "home_xg": _safe_float(xg.get("h")),
                "away_xg": _safe_float(xg.get("a")),
                "home_npxg": _safe_float(home_team_hist.get("npxG")),
                "away_npxg": _safe_float(away_team_hist.get("npxG")),
                "home_deep": _safe_int(home_team_hist.get("deep")),
                "away_deep": _safe_int(away_team_hist.get("deep")),
                "home_ppda": _compute_ppda(home_team_hist.get("ppda")),
                "away_ppda": _compute_ppda(away_team_hist.get("ppda")),
                "home_shots": _safe_int(home_team_hist.get("shots")),
                "away_shots": _safe_int(away_team_hist.get("shots")),
                "forecast_w": _safe_float(forecast.get("w")),
                "forecast_d": _safe_float(forecast.get("d")),
                "forecast_l": _safe_float(forecast.get("l")),
            }
        )

    return rows


def fetch_understat_league_season(
    league_code: str,
    season_year: int,
    *,
    cache_dir: Optional[Path] = None,
    use_cache: bool = True,
    min_delay: float = UNDERSTAT_MIN_DELAY_SEC,
    max_delay: float = UNDERSTAT_MAX_DELAY_SEC,
) -> Optional[UnderstatFetchResult]:
    """
    Politely fetch Understat match + team data for a Top 5 league-season.
    Tries XHR endpoint `getLeagueData/{slug}/{year}` first, then HTML page scraping fallback.
    """
    spec = LEAGUE_REGISTRY.get(league_code.upper())
    if not spec or not spec.understat_slug:
        logger.debug("League %s has no Understat slug; skipping.", league_code)
        return None

    slug = spec.understat_slug
    cache_path = (
        cache_dir / "understat" / f"{league_code.upper()}_{season_year}.json"
        if cache_dir is not None
        else None
    )

    if use_cache and cache_path and cache_path.is_file():
        cached_bytes = cache_path.read_bytes()
        payload = json.loads(cached_bytes.decode("utf-8"))
        return UnderstatFetchResult(
            league_code=league_code.upper(),
            season_year=season_year,
            source_url=str(cache_path),
            content_sha256=hashlib.sha256(cached_bytes).hexdigest(),
            dates_data=payload.get("dates", []),
            teams_data=payload.get("teams", {}),
            from_cache=True,
        )

    import httpx  # type: ignore

    xhr_url = f"{UNDERSTAT_BASE_URL}/getLeagueData/{slug}/{season_year}"
    page_url = f"{UNDERSTAT_BASE_URL}/league/{slug}/{season_year}"
    base_headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": page_url,
    }

    last_error: Optional[Exception] = None
    for attempt in range(1, HTTP_MAX_RETRIES + 1):
        try:
            with httpx.Client(timeout=HTTP_TIMEOUT_SEC, follow_redirects=True, headers=base_headers) as client:
                # 1. Try Understat JSON XHR endpoint first
                xhr_resp = client.get(
                    xhr_url,
                    headers={"X-Requested-With": "XMLHttpRequest", "Accept": "application/json"},
                )
                if xhr_resp.status_code == 200:
                    try:
                        data = xhr_resp.json()
                        if isinstance(data, dict) and "dates" in data:
                            dates_data = data.get("dates") or []
                            teams_data = data.get("teams") or {}
                            raw_serialized = json.dumps(
                                {"dates": dates_data, "teams": teams_data},
                                sort_keys=True,
                            ).encode("utf-8")
                            if cache_path:
                                cache_path.parent.mkdir(parents=True, exist_ok=True)
                                cache_path.write_bytes(raw_serialized)
                            if max_delay > 0:
                                time.sleep(random.uniform(min_delay, max_delay))
                            return UnderstatFetchResult(
                                league_code=league_code.upper(),
                                season_year=season_year,
                                source_url=xhr_url,
                                content_sha256=hashlib.sha256(raw_serialized).hexdigest(),
                                dates_data=dates_data,
                                teams_data=teams_data,
                                from_cache=False,
                            )
                    except ValueError:
                        if is_understat_maintenance_html(xhr_resp.text):
                            raise UnderstatMaintenanceError(
                                "Understat.com is currently serving a maintenance page ('We will come back soon')."
                            )

                # 2. Fall back to HTML page embedded JSON extraction
                html_resp = client.get(page_url)
                if html_resp.status_code == 404:
                    logger.info("Understat league-season not available (404): %s", page_url)
                    return None
                if html_resp.status_code in {429, 500, 502, 503, 504}:
                    wait = (2 ** attempt) + random.uniform(1.0, 2.5)
                    logger.warning(
                        "Understat HTTP %d for %s (attempt %d/%d); backing off %.1fs",
                        html_resp.status_code,
                        page_url,
                        attempt,
                        HTTP_MAX_RETRIES,
                        wait,
                    )
                    time.sleep(wait)
                    continue

                html_resp.raise_for_status()
                dates_data, teams_data = extract_league_payload_from_html(html_resp.text)
                raw_serialized = json.dumps(
                    {"dates": dates_data, "teams": teams_data},
                    sort_keys=True,
                ).encode("utf-8")
                if cache_path:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    cache_path.write_bytes(raw_serialized)
                if max_delay > 0:
                    time.sleep(random.uniform(min_delay, max_delay))
                return UnderstatFetchResult(
                    league_code=league_code.upper(),
                    season_year=season_year,
                    source_url=page_url,
                    content_sha256=hashlib.sha256(raw_serialized).hexdigest(),
                    dates_data=dates_data,
                    teams_data=teams_data,
                    from_cache=False,
                )
        except UnderstatMaintenanceError:
            raise
        except Exception as exc:
            last_error = exc
            if attempt < HTTP_MAX_RETRIES:
                wait = (2 ** attempt) + random.uniform(1.0, 2.5)
                logger.warning(
                    "Understat error for %s %d (attempt %d/%d): %s; retrying in %.1fs",
                    league_code,
                    season_year,
                    attempt,
                    HTTP_MAX_RETRIES,
                    exc,
                    wait,
                )
                time.sleep(wait)

    raise RuntimeError(
        f"Failed to fetch Understat data for {league_code} ({season_year}) after {HTTP_MAX_RETRIES} attempts: {last_error}"
    )
