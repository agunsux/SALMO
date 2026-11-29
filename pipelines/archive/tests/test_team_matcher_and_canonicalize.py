"""Tests for TeamMatcher, Understat HTML/JSON parsing, Canonicalization (+/-1d join), and Legacy FBref cutoff."""

from __future__ import annotations

import json
import math
from datetime import date, datetime, timezone
from pathlib import Path

from pipelines.archive.sources.legacy_fbref import load_legacy_fbref_file
from pipelines.archive.sources.understat import (
    UnderstatMaintenanceError,
    extract_league_payload_from_html,
    parse_understat_matches,
)
from pipelines.archive.transform.canonicalize import (
    build_canonical_records,
    compute_match_uid,
)
from pipelines.archive.transform.team_matcher import TeamMatcher


def test_team_matcher_exact_cross_source_aliases():
    matcher = TeamMatcher()

    pairs = [
        ("E0", "Man United", "Manchester United", "eng_manchester_united"),
        ("E0", "Nott'm Forest", "Nottingham Forest", "eng_nottingham_forest"),
        ("SP1", "Ath Bilbao", "Athletic Club", "esp_athletic_bilbao"),
        ("D1", "M'gladbach", "Borussia M.Gladbach", "ger_borussia_monchengladbach"),
        ("D1", "RB Leipzig", "RasenBallsport Leipzig", "ger_rb_leipzig"),
        ("I1", "Milan", "AC Milan", "ita_ac_milan"),
        ("F1", "Paris SG", "Paris Saint Germain", "fra_psg"),
    ]
    for lg, fd_name, us_name, expected_id in pairs:
        r_fd = matcher.resolve("football_data", fd_name, lg)
        r_us = matcher.resolve("understat", us_name, lg)
        assert r_fd.canonical_team_id == expected_id
        assert r_us.canonical_team_id == expected_id


def test_team_matcher_unresolved_queue():
    matcher = TeamMatcher()
    res = matcher.resolve("football_data", "Mystery FC 2099", "E0")
    assert res.match_method == "unresolved_fallback"
    assert res.canonical_team_id.startswith("eng_")
    unmapped = matcher.get_unresolved_aliases()
    assert len(unmapped) == 1
    assert unmapped[0]["source_team_name"] == "Mystery FC 2099"


def test_understat_html_extraction_and_teams_join():
    dates_obj = [
        {
            "id": "22001",
            "isResult": True,
            "h": {"title": "Manchester United"},
            "a": {"title": "Arsenal"},
            "goals": {"h": "1", "a": "2"},
            "xG": {"h": "1.12", "a": "1.87"},
            "datetime": "2025-08-15 20:00:00",
            "forecast": {"w": "0.22", "d": "0.25", "l": "0.53"},
        },
        {
            "id": "22002",
            "isResult": False,  # Unplayed future fixture MUST be excluded (Zero Look-Ahead)
            "h": {"title": "Chelsea"},
            "a": {"title": "Liverpool"},
            "goals": {"h": None, "a": None},
            "xG": {"h": None, "a": None},
            "datetime": "2025-12-20 15:00:00",
        },
    ]
    teams_obj = {
        "89": {
            "title": "Manchester United",
            "history": [
                {
                    "date": "2025-08-15 20:00:00",
                    "h_a": "h",
                    "npxG": 1.12,
                    "deep": 7,
                    "ppda": {"att": 210, "def": 20},
                }
            ],
        },
        "83": {
            "title": "Arsenal",
            "history": [
                {
                    "date": "2025-08-15 20:00:00",
                    "h_a": "a",
                    "npxG": 1.11,
                    "deep": 11,
                    "ppda": {"att": 180, "def": 25},
                }
            ],
        },
    }

    # Encode like Understat's JS hex-escaped JSON.parse('...')
    d_esc = json.dumps(dates_obj).encode("utf-8").hex()
    d_lit = "".join(f"\\x{d_esc[i:i+2]}" for i in range(0, len(d_esc), 2))
    t_esc = json.dumps(teams_obj).encode("utf-8").hex()
    t_lit = "".join(f"\\x{t_esc[i:i+2]}" for i in range(0, len(t_esc), 2))
    html = f"<script>var datesData = JSON.parse('{d_lit}'); var teamsData = JSON.parse('{t_lit}');</script>"

    dates_parsed, teams_parsed = extract_league_payload_from_html(html)
    rows = parse_understat_matches(dates_parsed, teams_parsed, "E0", 2025)

    assert len(rows) == 1  # Future unplayed match excluded
    m = rows[0]
    assert m["understat_match_id"] == 22001
    assert m["home_xg"] == 1.12 and m["away_xg"] == 1.87
    assert m["home_npxg"] == 1.12 and m["away_npxg"] == 1.11
    assert m["home_deep"] == 7 and m["away_deep"] == 11
    assert math.isclose(m["home_ppda"], 10.5, abs_tol=1e-3)
    assert math.isclose(m["away_ppda"], 7.2, abs_tol=1e-3)


def test_canonicalize_plus_minus_one_day_join_and_idempotency():
    matcher = TeamMatcher()

    fd_rows = [
        {
            "league_code": "E0",
            "season_code": "2526",
            "match_date": date(2025, 8, 16),  # Local date shifted +1 day from UTC late kickoff
            "match_time": None,
            "home_team_raw": "Man United",
            "away_team_raw": "Arsenal",
            "fthg": 1,
            "ftag": 2,
            "hthg": 0,
            "htag": 1,
            "hs": 10,
            "as_shots": 14,
            "hst": 4,
            "ast": 6,
            "psh": 3.40,
            "psd": 3.55,
            "psa": 2.20,
            "psch": 3.50,
            "pscd": 3.60,
            "psca": 2.15,
            "p_over_25": 1.88,
            "p_under_25": 2.01,
            "pc_over_25": 1.85,
            "pc_under_25": 2.05,
            "ah_line_open": 0.25,
            "pahh": 1.99,
            "paha": 1.93,
            "ah_line_close": 0.25,
            "pcahh": 2.02,
            "pcaha": 1.90,
            "b365h": 3.30,
        },
        {
            # Unplayed match (None goals) MUST be excluded
            "league_code": "E0",
            "season_code": "2526",
            "match_date": date(2025, 12, 26),
            "home_team_raw": "Chelsea",
            "away_team_raw": "Liverpool",
            "fthg": None,
            "ftag": None,
        },
    ]

    us_rows = [
        {
            "understat_match_id": 99001,
            "league_code": "E0",
            "season_year": 2025,
            "kickoff_utc": datetime(2025, 8, 15, 23, 30, tzinfo=timezone.utc),  # -1 day UTC shift
            "home_team_raw": "Manchester United",
            "away_team_raw": "Arsenal",
            "home_goals": 1,
            "away_goals": 2,
            "home_xg": 1.12,
            "away_xg": 1.87,
            "home_npxg": 1.12,
            "away_npxg": 1.11,
            "home_deep": 7,
            "away_deep": 11,
            "home_ppda": 10.5,
            "away_ppda": 7.2,
        },
        {
            # Deliberately unmatched Understat fixture -> must be logged, not silently lost
            "understat_match_id": 99002,
            "league_code": "E0",
            "season_year": 2025,
            "kickoff_utc": datetime(2025, 9, 10, 15, 0, tzinfo=timezone.utc),
            "home_team_raw": "Everton",
            "away_team_raw": "Fulham",
            "home_xg": 0.9,
            "away_xg": 1.3,
        },
    ]

    canonical_1, summary_1 = build_canonical_records(fd_rows, us_rows, matcher)
    canonical_2, _ = build_canonical_records(fd_rows, us_rows, TeamMatcher())

    assert len(canonical_1) == 1
    assert summary_1.understat_matched == 1
    assert summary_1.understat_unmatched == 1
    assert summary_1.unmatched_understat_samples[0]["understat_match_id"] == 99002

    rec = canonical_1[0]
    # Deterministic match_uid identical across runs
    assert rec["match_uid"] == canonical_2[0]["match_uid"]
    assert rec["match_uid"] == compute_match_uid("E0", "2526", date(2025, 8, 16), "eng_manchester_united", "eng_arsenal")
    assert rec["outcome_1x2"] == "A"
    assert rec["btts_yes"] is True
    assert rec["over_25"] is True
    assert rec["goal_diff"] == -1
    assert rec["has_pinnacle_close"] is True
    assert rec["has_xg"] is True
    assert rec["understat_match_id"] == 99001

    # Verify all de-vigged simplex sums == 1.0 +/- 1e-6
    assert math.isclose(rec["pin_close_prob_h"] + rec["pin_close_prob_d"] + rec["pin_close_prob_a"], 1.0, abs_tol=1e-6)
    assert math.isclose(rec["pin_close_prob_over25"] + rec["pin_close_prob_under25"], 1.0, abs_tol=1e-6)
    assert math.isclose(rec["pin_close_prob_ah_home"] + rec["pin_close_prob_ah_away"], 1.0, abs_tol=1e-6)


def test_legacy_fbref_rejects_2026_and_newer(tmp_path: Path):
    csv_file = tmp_path / "fbref_sample.csv"
    csv_file.write_text(
        "Date,Home,Away,xG,xG.1,npxG,npxG.1,Poss,Poss.1\n"
        "2025-12-28,Arsenal,Chelsea,1.9,0.8,1.9,0.8,58.5,41.5\n"
        "2026-01-03,Arsenal,Liverpool,1.4,1.2,1.4,1.2,52.0,48.0\n",
        encoding="utf-8",
    )
    rows = load_legacy_fbref_file(csv_file, "E0", "2526")
    assert len(rows) == 1
    assert rows[0]["match_date"] == date(2025, 12, 28)


def test_understat_maintenance_page_raises_clear_error():
    import pytest

    html = '<html><head><link href="/css/errors.css"></head><body>We will come back soon</body></html>'
    with pytest.raises(UnderstatMaintenanceError):
        extract_league_payload_from_html(html)

