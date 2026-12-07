"""
SALMO / HandicapLab — Polite Public xG & Match Stats Research Scraper.

Designed strictly for offline historical research archive enrichment:
  - Enforces >= 2.0s delay between live HTTP requests (rate-limited)
  - Uses transparent User-Agent header & local disk caching
  - Respects HTTP 403 / 429 immediately without retries or anti-bot bypass
  - Supports Understat public league data + FBref-style public HTML fixture tables
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from dataclasses import dataclass
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx

from pipelines.archive.config import HTTP_TIMEOUT_SEC, POLITE_SCRAPE_MIN_DELAY_SEC, USER_AGENT
from pipelines.archive.sources.football_data import parse_float
from pipelines.archive.sources.understat import (
    fetch_understat_league_season,
    parse_understat_matches,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PoliteScrapeResult:
    url: str
    status: str  # ok | cached | forbidden | rate_limited | unavailable | error
    http_status: Optional[int]
    text: str
    from_cache: bool
    sha256: str


class _HtmlTableParser(HTMLParser):
    """Minimal dependency-free HTML table parser for extracting `data-stat` rows cleanly."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: List[Dict[str, str]] = []
        self._in_tr = False
        self._current_stat: Optional[str] = None
        self._current_buf: List[str] = []
        self._current_row: Dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        attr_map = dict(attrs)
        if tag == "tr":
            self._in_tr = True
            self._current_row = {}
        elif self._in_tr and tag in ("td", "th"):
            stat = (attr_map.get("data-stat") or "").strip()
            self._current_stat = stat or None
            self._current_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_tr and self._current_stat:
            self._current_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._in_tr and tag in ("td", "th") and self._current_stat:
            val = re.sub(r"\s+", " ", "".join(self._current_buf)).strip()
            self._current_row[self._current_stat] = val
            self._current_stat = None
            self._current_buf = []
        elif tag == "tr" and self._in_tr:
            if self._current_row:
                self.rows.append(self._current_row)
            self._in_tr = False
            self._current_row = {}


def parse_fbref_schedule_html(
    html: str,
    league_code: str,
    season_code: str,
) -> List[Dict[str, Any]]:
    """Parse public fixture/xG rows from an FBref-like HTML schedule table when available."""
    parser = _HtmlTableParser()
    parser.feed(html)

    rows: List[Dict[str, Any]] = []
    lg_upper = league_code.upper()
    for cell in parser.rows:
        raw_date = (cell.get("date") or "").strip()
        home = (cell.get("home_team") or "").strip()
        away = (cell.get("away_team") or "").strip()
        if not raw_date or not home or not away or raw_date.lower() == "date":
            continue
        match_date: Optional[date] = None
        for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
            try:
                match_date = datetime.strptime(raw_date, fmt).date()
                break
            except ValueError:
                continue
        if match_date is None:
            continue

        home_xg = parse_float(cell.get("home_xg"))
        away_xg = parse_float(cell.get("away_xg"))
        score_raw = (cell.get("score") or "").strip()
        score_match = re.match(r"^\s*(\d+)\s*[–-]\s*(\d+)\s*$", score_raw)
        if score_match:
            hg, ag = int(score_match.group(1)), int(score_match.group(2))
        else:
            hg = parse_float(cell.get("home_goals"))
            ag = parse_float(cell.get("away_goals"))
            hg = int(hg) if hg is not None else None
            ag = int(ag) if ag is not None else None

        rows.append(
            {
                "league_code": lg_upper,
                "season_code": season_code,
                "match_date": match_date,
                "home_team_raw": home,
                "away_team_raw": away,
                "home_goals": hg,
                "away_goals": ag,
                "home_xg": home_xg,
                "away_xg": away_xg,
                "source": "public_html_schedule",
            }
        )
    return rows


def fetch_public_xg_resource(
    url: str,
    cache_key: str,
    *,
    cache_dir: Optional[Path] = None,
    min_delay_sec: float = POLITE_SCRAPE_MIN_DELAY_SEC,
    client: Optional[httpx.Client] = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> PoliteScrapeResult:
    """
    Fetch a public stats/xG URL politely:
      1. Serve from local disk cache first if present.
      2. Enforce >= 2.0s delay before returning after live HTTP request.
      3. Stop immediately without retries on HTTP 403 / 429.
    """
    safe_key = re.sub(r"[^a-zA-Z0-9._-]", "_", cache_key)
    cache_path = (cache_dir / "polite_xg" / safe_key) if cache_dir is not None else None
    if cache_path is not None and cache_path.is_file():
        cached_text = cache_path.read_text(encoding="utf-8", errors="replace")
        return PoliteScrapeResult(
            url=url,
            status="cached",
            http_status=200,
            text=cached_text,
            from_cache=True,
            sha256=hashlib.sha256(cached_text.encode("utf-8")).hexdigest(),
        )

    effective_delay = max(POLITE_SCRAPE_MIN_DELAY_SEC, float(min_delay_sec))
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        if client is not None:
            resp = client.get(url, headers=headers)
        else:
            with httpx.Client(timeout=HTTP_TIMEOUT_SEC, follow_redirects=True, headers=headers) as owned:
                resp = owned.get(url)
    except httpx.HTTPError as exc:
        logger.warning("Polite xG scrape transport error for %s: %s", url, exc)
        return PoliteScrapeResult(
            url=url,
            status="error",
            http_status=None,
            text="",
            from_cache=False,
            sha256="",
        )

    # Respect rate limits & access refusals immediately — never hammer or bypass
    if resp.status_code == 403:
        logger.info("Polite scraper respected HTTP 403 Forbidden at %s (no bypass)", url)
        return PoliteScrapeResult(url=url, status="forbidden", http_status=403, text="", from_cache=False, sha256="")
    if resp.status_code == 429:
        logger.info("Polite scraper respected HTTP 429 Too Many Requests at %s (stopping)", url)
        return PoliteScrapeResult(url=url, status="rate_limited", http_status=429, text="", from_cache=False, sha256="")
    if resp.status_code != 200:
        return PoliteScrapeResult(
            url=url,
            status="unavailable",
            http_status=resp.status_code,
            text="",
            from_cache=False,
            sha256="",
        )

    body = resp.text
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(body, encoding="utf-8")

    sleep_fn(effective_delay)
    return PoliteScrapeResult(
        url=url,
        status="ok",
        http_status=200,
        text=body,
        from_cache=False,
        sha256=hashlib.sha256(body.encode("utf-8")).hexdigest(),
    )


def enrich_matches_with_polite_xg(
    league_code: str,
    season_year: int,
    *,
    cache_dir: Optional[Path] = None,
    fbref_url: Optional[str] = None,
    season_code: Optional[str] = None,
    min_delay_sec: float = POLITE_SCRAPE_MIN_DELAY_SEC,
) -> List[Dict[str, Any]]:
    """
    Opportunistically enrich offline archive rows with public xG (Understat first, then optional public URL).
    Never raises on HTTP 403/429 or unsupported leagues; degrades cleanly to [].
    """
    try:
        us = fetch_understat_league_season(league_code, season_year, cache_dir=cache_dir, use_cache=True)
        if us is not None:
            return parse_understat_matches(us.dates_data, us.teams_data, league_code, season_year)
    except Exception as exc:
        logger.info("Understat enrichment skipped for %s %s: %s", league_code, season_year, exc)

    if not fbref_url:
        return []

    res = fetch_public_xg_resource(
        fbref_url,
        cache_key=f"{league_code.upper()}_{season_code or season_year}.html",
        cache_dir=cache_dir,
        min_delay_sec=min_delay_sec,
    )
    if res.status not in ("ok", "cached") or not res.text:
        return []
    return parse_fbref_schedule_html(res.text, league_code, season_code or str(season_year))
