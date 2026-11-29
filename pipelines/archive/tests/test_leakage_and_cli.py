"""Tests for CLI dry-run execution, SSL enforcement, and season/league validation."""

from __future__ import annotations

import pytest

from pipelines.archive.cli import main as cli_main
from pipelines.archive.config import season_code_to_understat_year, validate_league_codes
from pipelines.archive.db import enforce_sslmode


def test_season_code_conversion():
    assert season_code_to_understat_year("2122") == 2021
    assert season_code_to_understat_year("2526") == 2025
    assert season_code_to_understat_year("2627") == 2026
    with pytest.raises(ValueError):
        season_code_to_understat_year("2527")
    with pytest.raises(ValueError):
        season_code_to_understat_year("2025")


def test_validate_league_codes():
    assert validate_league_codes(["e0", "SP1", "E0"]) == ["E0", "SP1"]
    with pytest.raises(ValueError):
        validate_league_codes(["INVALID_LG"])


def test_enforce_sslmode():
    remote = "postgresql://postgres.ref:pw@aws-0-eu-west-1.pooler.supabase.com:5432/postgres"
    assert "sslmode=require" in enforce_sslmode(remote)

    local = "postgresql://postgres:pw@127.0.0.1:5432/salmo_staging_test"
    assert "sslmode=require" not in enforce_sslmode(local)


def test_cli_backfill_dry_run_6_seasons(capsys):
    code = cli_main(
        [
            "backfill",
            "--seasons",
            "2122,2223,2324,2425,2526,2627",
            "--dry-run",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert "DRY-RUN PLAN" in out
    assert "2122, 2223, 2324, 2425, 2526, 2627" in out
    assert "Zero network requests and zero database writes performed." in out


def test_cli_migrate_dry_run(capsys):
    code = cli_main(["migrate", "--dry-run"])
    assert code == 0
    out = capsys.readouterr().out
    assert "20261128000001_create_archive_schema.sql" in out
    assert "20261128000002_create_archive_views.sql" in out
