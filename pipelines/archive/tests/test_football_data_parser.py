"""Tests for Football-Data.co.uk CSV parsing edge cases."""

from __future__ import annotations

from datetime import date, time as dt_time
from pathlib import Path

from pipelines.archive.config import DEFAULT_LOCAL_FD_DIR
from pipelines.archive.sources.football_data import parse_football_data_csv


def test_parse_messy_utf8_bom_csv_with_trailing_rows_and_na():
    csv_text = (
        "\ufeffDiv, Date ,Time,HomeTeam,AwayTeam,FTHG,FTAG,FTR,HTHG,HTAG,HTR,"
        "HS,AS,HST,AST,PSH,PSD,PSA,P>2.5,P<2.5,AHh,PAHH,PAHA,"
        "PSCH,PSCD,PSCA,PC>2.5,PC<2.5,AHCh,PCAHH,PCAHA,B365H,B365D,B365A\n"
        "E0,15/08/25,20:00,Man United,Arsenal,1,2,A,0,1,A,"
        "10,14,4,6,3.40,3.55,2.20,1.88,2.01,0.25,1.99,1.93,"
        "3.50,3.60,2.15,1.85,2.05,0.25,2.02,1.90,3.30,3.50,2.15\n"
        "E0,16/08/2025, ,Chelsea,Liverpool,2,2,D,NA, , ,"
        "12,-,5,NA,2.65,3.45,2.75, ,NA,0.0,1.95,1.95,"
        "NA,NA,NA, , , , , ,2.60,3.40,2.70\n"
        ",,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,,\n"
        "E0,,15:00,Ghost FC,Blank FC,0,0,D,,,,,,,,,,,,,,,,,,,,,,,,,,\n"
    )
    rows = parse_football_data_csv(csv_text.encode("utf-8"), "E0", "2526")
    assert len(rows) == 2

    r0 = rows[0]
    assert r0["match_date"] == date(2025, 8, 15)
    assert r0["match_time"] == dt_time(20, 0)
    assert r0["home_team_raw"] == "Man United"
    assert r0["fthg"] == 1 and r0["ftag"] == 2 and r0["ftr"] == "A"
    assert r0["psch"] == 3.50 and r0["ah_line_close"] == 0.25

    r1 = rows[1]
    assert r1["match_date"] == date(2025, 8, 16)
    assert r1["match_time"] is None
    assert r1["hthg"] is None
    assert r1["as_shots"] is None
    assert r1["psch"] is None
    assert r1["p_over_25"] is None


def test_parse_latin1_and_legacy_columns():
    # Simulates older Football-Data CSV without Time, PSCH, AHCh, and with Latin-1 umlaut + BbMx* columns
    csv_text = (
        "Div,Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR,PSH,PSD,PSA,BbMxH,BbAvH,BbAHh,BbMxAHH,BbMxAHA\n"
        "D1,20/08/18,1. FC Köln,M'gladbach,1,0,H,2.45,3.40,3.05,2.50,2.40,-0.25,2.10,1.82\n"
    )
    rows = parse_football_data_csv(csv_text.encode("latin-1"), "D1", "1819")
    assert len(rows) == 1
    r = rows[0]
    assert r["match_date"] == date(2018, 8, 20)
    assert r["match_time"] is None
    assert r["home_team_raw"] == "1. FC Köln"
    assert r["away_team_raw"] == "M'gladbach"
    assert r["max_h"] == 2.50
    assert r["avg_h"] == 2.40
    assert r["ah_line_open"] == -0.25
    assert r["max_ahh"] == 2.10
    assert r["max_aha"] == 1.82
    assert r["psch"] is None


def test_parse_real_cached_csv_if_present():
    sample = DEFAULT_LOCAL_FD_DIR / "2526_SP1.csv"
    if not sample.is_file():
        return
    rows = parse_football_data_csv(sample.read_bytes(), "SP1", "2526")
    assert len(rows) >= 300
    assert all(r["league_code"] == "SP1" and r["season_code"] == "2526" for r in rows)
    assert any(r["psch"] is not None and r["ah_line_close"] is not None for r in rows)
