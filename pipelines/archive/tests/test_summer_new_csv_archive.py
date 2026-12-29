"""Offline unit tests for Phase 12C Football-Data /new/*.csv summer archive ETL (BRA, USA, SWE, NOR)."""
from __future__ import annotations

from datetime import date
import re
import yaml

from pipelines.archive.config import (
    DEFAULT_BACKFILL_LEAGUES,
    DEFAULT_EXTRA_MIN_SEASON_YEAR,
    LEAGUE_REGISTRY,
    MIGRATIONS_DIR,
    REPO_ROOT,
    is_extra_csv_league,
    validate_league_codes,
)
from pipelines.archive.sources.football_data import (
    build_football_data_extra_url,
    parse_football_data_extra_csv,
)
from pipelines.archive.transform.canonicalize import build_canonical_records
from pipelines.archive.transform.team_matcher import LEAGUE_COUNTRY_PREFIX, TeamMatcher

SUMMER_LEAGUES = ("BRA", "USA", "SWE", "NOR")

MINI_BRA_CSV = (
    "\ufeffCountry,League,Season,Date,Time,Home,Away,HG,AG,Res,"
    "PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA\n"
    "Brazil,Serie A,2020,10/10/2020,23:00,Flamengo RJ,Palmeiras,1,1,D,"
    "2.10,3.30,3.60,2.20,3.40,3.70,2.10,3.25,3.55,,,,,,\n"
    "Brazil,Serie A,2025,15/06/2025,22:30,Flamengo RJ,Palmeiras,2,1,H,"
    "2.05,3.40,3.75,2.12,3.50,3.85,2.04,3.35,3.70,2.08,3.45,3.80,2.00,3.30,3.60\n"
).encode("utf-8")

MINI_USA_CSV = (
    "\ufeffCountry,League,Season,Date,Time,Home,Away,HG,AG,Res,"
    "PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA\n"
    "USA,MLS,2019,05/07/2019,00:00,Inter Miami,Atlanta Utd,1,2,A,"
    "2.30,3.40,3.10,2.40,3.50,3.20,2.30,3.35,3.05,,,,,,\n"
    "USA,MLS,2026,18/05/2026,01:30,Inter Miami,Atlanta Utd,3,1,H,"
    ",,,1.80,3.90,4.20,1.76,3.75,4.05,1.78,3.85,4.15,1.75,3.70,4.00\n"
).encode("utf-8")

MINI_SWE_CSV = (
    "\ufeffCountry,League,Season,Date,Time,Home,Away,HG,AG,Res,"
    "PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA\n"
    "Sweden,Allsvenskan,2024,04/08/2024,14:00,Malmo FF,AIK,2,0,H,"
    "1.65,4.10,5.20,1.70,4.20,5.40,1.64,4.05,5.10,1.68,4.15,5.30,1.62,4.00,5.00\n"
).encode("utf-8")

MINI_NOR_CSV = (
    "\ufeffCountry,League,Season,Date,Time,Home,Away,HG,AG,Res,"
    "PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA\n"
    "Norway,Eliteserien,2020,01/08/2020,17:00,Ham-Kam,Bodo/Glimt,0,2,A,"
    "5.00,4.20,1.60,5.20,4.30,1.65,4.90,4.10,1.58,,,,,,\n"
    "Norway,Eliteserien,2023,14/05/2023,16:00,Ham-Kam,Bodo/Glimt,1,3,A,"
    "4.80,4.10,1.68,5.00,4.25,1.72,4.75,4.05,1.66,,,,,,\n"
    "Norway,Eliteserien,2025,20/07/2025,16:00,HamKam,Bodo/Glimt,2,2,D,"
    "4.60,4.00,1.72,4.80,4.15,1.76,4.55,3.95,1.70,4.70,4.10,1.75,4.50,3.90,1.68\n"
).encode("utf-8")


def test_summer_registry_and_default_cron_isolation():
    assert DEFAULT_EXTRA_MIN_SEASON_YEAR == 2021
    assert validate_league_codes(["bra", "usa", "swe", "nor"]) == list(SUMMER_LEAGUES)
    for code in SUMMER_LEAGUES:
        assert is_extra_csv_league(code) is True
        assert LEAGUE_REGISTRY[code].source_kind == "extra"
        assert build_football_data_extra_url(code) == f"https://www.football-data.co.uk/new/{code}.csv"
        assert code not in DEFAULT_BACKFILL_LEAGUES
        assert LEAGUE_COUNTRY_PREFIX[code] == code.lower()

    wf = yaml.safe_load((REPO_ROOT / ".github/workflows/sync-historical-archive.yml").read_text(encoding="utf-8"))
    on_block = wf.get("on", wf.get(True))
    default_leagues = {c.strip() for c in on_block["workflow_dispatch"]["inputs"]["leagues"]["default"].split(",")}
    for code in SUMMER_LEAGUES:
        assert code not in default_leagues


def test_summer_parsing_min_year_honest_closing_only_and_idempotency():
    bra_rows = parse_football_data_extra_csv(MINI_BRA_CSV, "BRA", min_year=2021)
    assert len(bra_rows) == 1
    assert bra_rows[0]["season_code"] == "2025"
    assert bra_rows[0]["match_date"] == date(2025, 6, 15)
    # Closing 1X2 populated, opening / AH / OU strictly None (never fabricated)
    assert bra_rows[0]["psch"] == 2.05
    assert bra_rows[0]["bfech"] == 2.08
    for absent_col in ("psh", "psd", "psa", "p_over_25", "p_under_25", "ah_line_open", "pahh", "paha", "pc_over_25", "ah_line_close"):
        assert bra_rows[0][absent_col] is None

    usa_rows = parse_football_data_extra_csv(MINI_USA_CSV, "USA", min_year=2021)
    assert len(usa_rows) == 1
    assert usa_rows[0]["season_code"] == "2026"
    assert usa_rows[0]["psch"] is None
    assert usa_rows[0]["bfech"] == 1.78

    swe_rows = parse_football_data_extra_csv(MINI_SWE_CSV, "SWE", min_year=2021)
    assert len(swe_rows) == 1 and swe_rows[0]["season_code"] == "2024"

    nor_rows = parse_football_data_extra_csv(MINI_NOR_CSV, "NOR", min_year=2021)
    assert [r["season_code"] for r in nor_rows] == ["2023", "2025"]

    matcher = TeamMatcher()
    c1, _ = build_canonical_records(nor_rows, [], matcher)
    c2, _ = build_canonical_records(nor_rows, [], matcher)
    assert [r["match_uid"] for r in c1] == [r["match_uid"] for r in c2]
    # Ham-Kam and HamKam unify to identical canonical ID
    assert c1[0]["home_team_id"] == c1[1]["home_team_id"] == "nor_hamkam"
    assert c1[0]["home_team_name"] == c1[1]["home_team_name"] == "HamKam"


def test_summer_alias_migration_hygiene_and_completeness():
    mig = MIGRATIONS_DIR / "20261230000001_seed_summer_team_aliases.sql"
    raw = mig.read_bytes()
    assert b"\r" not in raw
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert raw.endswith(b"\n") and not raw.endswith(b"\n\n")
    text = raw.decode("utf-8")
    assert "ON CONFLICT DO NOTHING" in text
    assert "'nor_hamkam', 'HamKam', 'football_data', 'Ham-Kam', 'NOR'" in text
    assert "'nor_hamkam', 'HamKam', 'football_data', 'HamKam', 'NOR'" in text
    matches = re.findall(r"\('([^']+)', '([^']+)', 'football_data', '([^']+)', '(BRA|USA|SWE|NOR)'\)", text)
    assert len(matches) == 111
    counts = {lg: sum(1 for m in matches if m[3] == lg) for lg in SUMMER_LEAGUES}
    assert counts == {"BRA": 30, "USA": 30, "SWE": 25, "NOR": 26}
