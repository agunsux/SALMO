"""Unit tests for E3, free /new/*.csv summer league ingestion, and polite xG scraper."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx

from pipelines.archive.config import (
    EXPANSION_CANDIDATE_LEAGUES,
    LEAGUE_REGISTRY,
    SUMMER_AND_EXTRA_LEAGUES,
    validate_league_codes,
)
from pipelines.archive.sources.football_data import (
    build_football_data_extra_url,
    normalize_extra_season_code,
    parse_football_data_extra_csv,
)
from pipelines.archive.sources.polite_xg_scraper import (
    enrich_matches_with_polite_xg,
    fetch_public_xg_resource,
    parse_fbref_schedule_html,
)
from pipelines.archive.transform.canonicalize import build_canonical_records
from pipelines.archive.transform.team_matcher import TeamMatcher


def test_registry_supports_e3_and_summer_leagues():
    assert set(EXPANSION_CANDIDATE_LEAGUES) == {"E3", "USA", "BRA", "SWE", "NOR", "DNK"}
    assert set(SUMMER_AND_EXTRA_LEAGUES) == {"USA", "BRA", "SWE", "NOR", "DNK"}
    assert validate_league_codes(["e3", "usa", "bra", "swe", "nor", "dnk"]) == [
        "E3",
        "USA",
        "BRA",
        "SWE",
        "NOR",
        "DNK",
    ]
    assert LEAGUE_REGISTRY["E3"].source_kind == "standard"
    for code in SUMMER_AND_EXTRA_LEAGUES:
        assert LEAGUE_REGISTRY[code].source_kind == "extra"
        assert build_football_data_extra_url(code) == f"https://www.football-data.co.uk/new/{code}.csv"


def test_parse_football_data_extra_csv_calendar_and_cross_year_and_canonicalize():
    assert normalize_extra_season_code("2025", date(2025, 6, 1)) == "2025"
    assert normalize_extra_season_code("2025/2026", date(2025, 9, 1)) == "2526"

    sample_usa = (
        "\ufeffCountry,League,Season,Date,Time,Home,Away,HG,AG,Res,"
        "PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA\n"
        "USA,MLS,2019,10/03/2019,20:00,Legacy FC,Old FC,1,0,H,2.00,3.40,3.80,2.10,3.50,3.90,2.00,3.30,3.60,,,,,,\n"
        "USA,MLS,2024,15/06/2024,23:30,LAFC,Seattle Sounders,2,1,H,"
        "1.92,3.70,4.10,2.05,3.80,4.30,1.90,3.60,3.95,1.95,3.75,4.15,1.88,3.60,4.00\n"
        "USA,MLS,2024,22/06/2024,01:00,Austin FC,Houston Dynamo,1,1,D,"
        ",,,3.20,3.40,2.45,3.00,3.30,2.35,3.15,3.45,2.40,2.95,3.30,2.30\n"
    ).encode("utf-8")

    rows = parse_football_data_extra_csv(sample_usa, "USA", min_year=2020)
    assert len(rows) == 2  # Filters out 2019 legacy row cleanly
    assert rows[0]["season_code"] == "2024"
    assert rows[0]["psh"] is None and rows[0]["psch"] == 1.92
    assert rows[1]["psch"] is None and rows[1]["bfech"] == 3.15

    canonical, summary = build_canonical_records(rows, [], TeamMatcher())
    assert len(canonical) == 2
    assert summary.sharp_close_count == 2
    assert canonical[0]["sharp_close_source_1x2"] == "pinnacle"
    assert canonical[1]["sharp_close_source_1x2"] == "betfair_exchange"


def test_polite_xg_scraper_respects_rate_limit_cache_and_403_429(tmp_path):
    sleeps: list[float] = []
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "forbidden" in str(request.url):
            return httpx.Response(403, text="Forbidden")
        if "ratelimit" in str(request.url):
            return httpx.Response(429, text="Too Many Requests")
        html = """
        <table><tbody>
          <tr>
            <td data-stat="date">2025-05-10</td>
            <td data-stat="home_team">Malmo FF</td>
            <td data-stat="away_team">Hammarby</td>
            <td data-stat="score">2–1</td>
            <td data-stat="home_xg">1.84</td>
            <td data-stat="away_xg">0.92</td>
          </tr>
        </tbody></table>
        """
        return httpx.Response(200, text=html)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        # Enforce minimum 2.0s polite delay even if smaller value passed
        res_ok = fetch_public_xg_resource(
            "https://example.org/swe-2025",
            "swe_2025.html",
            cache_dir=tmp_path,
            min_delay_sec=0.2,
            client=client,
            sleep_fn=sleeps.append,
        )
        assert res_ok.status == "ok" and res_ok.from_cache is False
        assert sleeps == [2.0]

        parsed = parse_fbref_schedule_html(res_ok.text, "SWE", "2025")
        assert len(parsed) == 1
        assert parsed[0]["home_xg"] == 1.84 and parsed[0]["home_goals"] == 2

        # Second call hits local disk cache cleanly with zero extra HTTP call
        res_cached = fetch_public_xg_resource(
            "https://example.org/swe-2025",
            "swe_2025.html",
            cache_dir=tmp_path,
            client=client,
            sleep_fn=sleeps.append,
        )
        assert res_cached.status == "cached" and res_cached.from_cache is True
        assert len(calls) == 1

        # HTTP 403 / 429 stop immediately with 0 retries & graceful degradation
        res_403 = fetch_public_xg_resource(
            "https://example.org/forbidden",
            "forb.html",
            cache_dir=tmp_path,
            client=client,
            sleep_fn=sleeps.append,
        )
        res_429 = fetch_public_xg_resource(
            "https://example.org/ratelimit",
            "rl.html",
            cache_dir=tmp_path,
            client=client,
            sleep_fn=sleeps.append,
        )
        assert res_403.status == "forbidden" and res_403.http_status == 403
        assert res_429.status == "rate_limited" and res_429.http_status == 429
        assert len(calls) == 3  # Strictly 1 attempt each, zero aggressive retries

    # Gracefully returns [] for non-Understat league without fbref URL
    assert enrich_matches_with_polite_xg("USA", 2025, cache_dir=tmp_path) == []
