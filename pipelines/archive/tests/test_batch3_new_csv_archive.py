"""Unit tests for Phase 10.8A Football-Data /new/*.csv ETL (AUT, DNK, JPN, POL, SWZ)."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date
from pathlib import Path
import re
import yaml

from pipelines.archive import cli as archive_cli
from pipelines.archive.config import (
    BATCH3_EXTRA_LEAGUES,
    DEFAULT_BACKFILL_LEAGUES,
    DEFAULT_EXTRA_MIN_SEASON_YEAR,
    LEAGUE_REGISTRY,
    MIGRATIONS_DIR,
    REPO_ROOT,
    is_extra_csv_league,
    validate_league_codes,
)
from pipelines.archive.sources.football_data import (
    FootballDataFetchResult,
    build_football_data_extra_url,
    build_football_data_url,
    compute_sha256,
    extract_extra_season_start_year,
    normalize_extra_season_code,
    parse_football_data_extra_csv,
)
from pipelines.archive.transform.canonicalize import build_canonical_records
from pipelines.archive.transform.team_matcher import TeamMatcher


SPLIT_YEAR_FIXTURE = (
    "\ufeffCountry,League,Season,Date,Time,Home,Away,HG,AG,Res,"
    "PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA\n"
    "Poland,Ekstraklasa,2019/2020,10/11/2019,17:30,Legia,Cracovia,2,1,H,"
    "1.80,3.60,4.50,1.90,3.70,4.60,1.82,3.55,4.40,,,,,,\n"
    "Poland,Ekstraklasa,2020/2021,15/03/2021,17:30,Legia,Cracovia,1,0,H,"
    "1.75,3.70,4.80,1.85,3.80,4.90,1.78,3.65,4.70,,,,,,\n"
    "Poland,Ekstraklasa,2024/2025,20/10/2024,18:00,Gornik Z.,Lech Poznan,1,2,A,"
    "3.50,3.55,2.10,3.65,3.65,2.18,3.45,3.50,2.08,3.60,3.60,2.14,3.40,3.50,2.05\n"
    "Poland,Ekstraklasa,2025/2026,12/09/2025,18:00,Gornik Zabrze,Rakow,0,0,D,"
    "2.90,3.30,2.50,3.05,3.40,2.60,2.88,3.25,2.48,2.96,3.35,2.56,2.85,3.20,2.45\n"
    "Poland,Ekstraklasa,2026/2027,18/10/2026,16:30,Legia,Wisla Plock,2,0,H,"
    ",,,1.68,4.05,5.30,1.62,3.90,5.05,1.66,4.00,5.20,1.60,3.85,5.00\n"
).encode("utf-8")

JPN_TRANSITION_FIXTURE = (
    "\ufeffCountry,League,Season,Date,Time,Home,Away,HG,AG,Res,"
    "PSCH,PSCD,PSCA,MaxCH,MaxCD,MaxCA,AvgCH,AvgCD,AvgCA,BFECH,BFECD,BFECA,B365CH,B365CD,B365CA\n"
    "Japan,J1 League,2019,15/06/2019,10:00,Urawa Reds,FC Tokyo,1,1,D,"
    "2.40,3.30,3.10,2.50,3.40,3.20,2.40,3.25,3.05,,,,,,\n"
    "Japan,J1 League,2024,12/05/2024,06:00,Vissel Kobe,Kashima Antlers,2,1,H,"
    "2.05,3.45,3.80,2.15,3.55,3.90,2.04,3.40,3.70,,,,,,\n"
    "Japan,J1 League,2025,06/12/2025,05:00,Urawa Reds,Kawasaki Frontale,4,0,H,"
    "2.63,3.68,2.63,2.62,3.70,2.55,2.55,3.53,2.46,2.68,3.85,2.64,2.50,3.60,2.50\n"
    "Japan,J1 League,2026/2027,07/08/2026,11:25,Yokohama F. Marinos,Kashima Antlers,3,4,A,"
    ",,,3.50,3.25,2.30,3.22,3.11,2.20,3.45,3.35,2.38,3.50,3.10,2.20\n"
).encode("utf-8")


def test_batch3_registry_urls_and_default_cron_isolation():
    assert BATCH3_EXTRA_LEAGUES == ["AUT", "DNK", "JPN", "POL", "SWZ"]
    assert DEFAULT_EXTRA_MIN_SEASON_YEAR == 2021
    assert validate_league_codes(["aut", "dnk", "jpn", "pol", "swz"]) == BATCH3_EXTRA_LEAGUES

    for code in BATCH3_EXTRA_LEAGUES:
        assert is_extra_csv_league(code) is True
        assert LEAGUE_REGISTRY[code].source_kind == "extra"
        assert build_football_data_extra_url(code) == f"https://www.football-data.co.uk/new/{code}.csv"
        assert code not in DEFAULT_BACKFILL_LEAGUES

    assert is_extra_csv_league("E0") is False
    assert build_football_data_url("E0", "2627") == "https://www.football-data.co.uk/mmz4281/2627/E0.csv"

    # Scheduled workflow default leagues must remain untouched (Batch-3 opt-in only)
    wf = yaml.safe_load((REPO_ROOT / ".github/workflows/sync-historical-archive.yml").read_text(encoding="utf-8"))
    on_block = wf.get("on", wf.get(True))
    assert on_block["schedule"] == [{"cron": "0 3 * * 1,4"}]
    default_leagues = {
        c.strip() for c in on_block["workflow_dispatch"]["inputs"]["leagues"]["default"].split(",")
    }
    for code in BATCH3_EXTRA_LEAGUES:
        assert code not in default_leagues


def test_split_year_and_jpn_transition_season_parsing_and_min_year_filter():
    assert extract_extra_season_start_year("2020/2021", date(2021, 3, 15)) == 2020
    assert extract_extra_season_start_year("2024/2025", date(2024, 10, 20)) == 2024
    assert extract_extra_season_start_year("2024", date(2024, 5, 12)) == 2024
    assert extract_extra_season_start_year("2026/2027", date(2026, 8, 7)) == 2026
    assert normalize_extra_season_code("2024/2025", date(2024, 10, 20)) == "2425"
    assert normalize_extra_season_code("2026/2027", date(2026, 8, 7)) == "2627"
    assert normalize_extra_season_code("2024", date(2024, 5, 12)) == "2024"

    pol_rows = parse_football_data_extra_csv(SPLIT_YEAR_FIXTURE, "POL")
    # 2019/2020 AND 2020/2021 (even though played in Mar 2021) are excluded at default min_year=2021
    assert [r["season_code"] for r in pol_rows] == ["2425", "2526", "2627"]
    assert pol_rows[0]["match_date"] == date(2024, 10, 20)
    assert pol_rows[2]["psch"] is None
    assert pol_rows[2]["bfech"] == 1.66
    assert all(r["psh"] is None and r["max_h"] is None and r["b365h"] is None for r in pol_rows)

    jpn_rows = parse_football_data_extra_csv(JPN_TRANSITION_FIXTURE, "JPN")
    assert [r["season_code"] for r in jpn_rows] == ["2024", "2025", "2627"]
    assert jpn_rows[0]["psch"] == 2.05 and jpn_rows[0]["bfech"] is None
    assert jpn_rows[1]["psch"] == 2.63 and jpn_rows[1]["bfech"] == 2.68
    assert jpn_rows[2]["psch"] is None and jpn_rows[2]["bfech"] == 3.45


def test_honest_header_mapping_never_fabricates_missing_closing_odds():
    # Minimal header without PSCH/BFECH/MaxCH/AvgCH/B365CH (even if non-closing dummy columns exist)
    stripped_csv = (
        "Country,League,Season,Date,Time,Home,Away,HG,AG,Res,OddH,OddD,OddA\n"
        "Austria,Bundesliga,2025/2026,10/08/2025,15:00,Salzburg,Sturm Graz,2,1,H,1.90,3.50,4.00\n"
    ).encode("utf-8")
    rows = parse_football_data_extra_csv(stripped_csv, "AUT")
    assert len(rows) == 1
    row = rows[0]
    for col in ("psh", "psd", "psa", "psch", "pscd", "psca", "bfech", "bfecd", "bfeca", "max_ch", "avg_ch", "b365ch"):
        assert row[col] is None

    canonical, summary = build_canonical_records(rows, [], TeamMatcher())
    assert len(canonical) == 1
    assert canonical[0]["has_pinnacle_close"] is False
    assert canonical[0]["has_sharp_close"] is False
    assert canonical[0]["sharp_close_source_1x2"] is None
    assert summary.sharp_close_count == 0


def test_cli_dry_run_plans_single_download_per_new_csv_league(capsys):
    rc = archive_cli.main(
        [
            "backfill",
            "--leagues",
            "AUT,DNK,JPN,POL,SWZ",
            "--seasons",
            "2122,2223,2324,2425,2526,2627",
            "--sources",
            "football_data",
            "--dry-run",
        ]
    )
    assert rc == 0
    out = capsys.readouterr().out
    assert "Football-Data CSV jobs planned: 5" in out
    for code in BATCH3_EXTRA_LEAGUES:
        assert f"https://www.football-data.co.uk/new/{code}.csv" in out


def test_extra_csv_ingestion_is_idempotent_with_zero_duplicates(monkeypatch):
    raw_store: dict[tuple, dict] = {}
    canon_store: dict[str, dict] = {}
    sha_store: dict[tuple, str] = {}
    fetch_calls: list[str] = []

    alias_sql = (MIGRATIONS_DIR / "20261220000002_seed_batch3_team_aliases.sql").read_text(encoding="utf-8")
    aliases = re.findall(r"\('([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)'\)", alias_sql)
    matcher = TeamMatcher(aliases=aliases)

    fixtures = {"POL": SPLIT_YEAR_FIXTURE, "JPN": JPN_TRANSITION_FIXTURE}

    @contextmanager
    def fake_conn():
        yield object()

    def fake_fetch_extra(lg, **_kwargs):
        fetch_calls.append(lg)
        payload = fixtures[lg]
        return FootballDataFetchResult(
            league_code=lg,
            season_code="extra",
            source_url=build_football_data_extra_url(lg),
            raw_bytes=payload,
            content_sha256=compute_sha256(payload),
            from_local=True,
        )

    def fake_get_sha(_conn, source, lg, sc):
        return sha_store.get((source, lg, sc))

    def fake_log_run(_conn, *, source, league_code, season_code, content_sha256, status, **_kwargs):
        if status == "success" and content_sha256:
            sha_store[(source, league_code, season_code)] = content_sha256
        return "run-1"

    def fake_upsert_fd(_conn, rows):
        for r in rows:
            key = (r["league_code"], r["season_code"], r["match_date"], r["home_team_raw"], r["away_team_raw"])
            raw_store[key] = r
        return len(rows)

    def fake_canonicalize(_conn, *, leagues=None, seasons=None, dry_run=False):
        selected = [
            r for r in raw_store.values()
            if (not leagues or r["league_code"] in leagues)
            and (not seasons or r["season_code"] in seasons)
        ]
        built, summary = build_canonical_records(selected, [], matcher)
        for c in built:
            canon_store[c["match_uid"]] = c
        summary.canonical_rows_upserted = len(built)
        return summary

    monkeypatch.setattr(archive_cli, "get_connection", fake_conn)
    monkeypatch.setattr(archive_cli, "fetch_football_data_extra_csv", fake_fetch_extra)
    monkeypatch.setattr(archive_cli, "get_last_successful_sha256", fake_get_sha)
    monkeypatch.setattr(archive_cli, "log_ingestion_run", fake_log_run)
    monkeypatch.setattr(archive_cli, "batch_upsert_football_data", fake_upsert_fd)
    monkeypatch.setattr(archive_cli, "canonicalize_database", fake_canonicalize)

    # First run: ingests 3 POL + 3 JPN rows once per league
    rc1 = archive_cli.main(["sync", "--leagues", "POL,JPN", "--season", "2627", "--skip-understat"])
    assert rc1 == 0
    assert fetch_calls == ["POL", "JPN"]
    assert len(raw_store) == 6
    assert len(canon_store) == 6

    # Verify POL 'Gornik Z.' and 'Gornik Zabrze' unify to the same canonical_team_id
    pol_home_ids = {c["home_team_id"] for c in canon_store.values() if c["league_code"] == "POL"}
    assert "pol_gornik_zabrze" in pol_home_ids

    # Second run (SHA-256 skip): 0 duplicates
    rc2 = archive_cli.main(["sync", "--leagues", "POL,JPN", "--season", "2627", "--skip-understat"])
    assert rc2 == 0
    assert len(raw_store) == 6
    assert len(canon_store) == 6

    # Third run (--force re-upsert): still 0 duplicates
    rc3 = archive_cli.main(["sync", "--leagues", "POL,JPN", "--season", "2627", "--skip-understat", "--force"])
    assert rc3 == 0
    assert len(raw_store) == 6
    assert len(canon_store) == 6


def test_batch3_sql_migrations_are_idempotent_and_cover_all_five_leagues():
    leagues_sql = (MIGRATIONS_DIR / "20261220000001_seed_batch3_archive_leagues.sql").read_text(encoding="utf-8")
    aliases_sql = (MIGRATIONS_DIR / "20261220000002_seed_batch3_team_aliases.sql").read_text(encoding="utf-8")

    assert "ON CONFLICT (league_code) DO NOTHING" in leagues_sql
    for code in BATCH3_EXTRA_LEAGUES:
        assert f"'{code}'" in leagues_sql

    assert "ON CONFLICT (source, source_team_name, league_code) DO NOTHING" in aliases_sql
    aliases = re.findall(r"\('([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)',\s*'([^']+)'\)", aliases_sql)
    assert len(aliases) == 107
    assert {a[4] for a in aliases} == set(BATCH3_EXTRA_LEAGUES)
    gornik = [a for a in aliases if a[3] in {"Gornik Z.", "Gornik Zabrze"}]
    assert len(gornik) == 2 and {g[0] for g in gornik} == {"pol_gornik_zabrze"}
