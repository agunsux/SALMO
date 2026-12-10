import logging
from datetime import date, datetime, timezone

import pytest

from pipelines.archive.sources.football_data import parse_football_data_csv
from pipelines.archive.transform.canonicalize import build_canonical_records
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.scanner.run_7day_scan import archive_anchor
from pipelines.scanner.settle_picks import teams_match


@pytest.mark.parametrize("league", ["I1", "I2"])
@pytest.mark.parametrize("source", ["football_data", "oddspapi", "the_odds_api"])
@pytest.mark.parametrize("name", ["Cagliari", "Cagliari Calcio"])
def test_cagliari_explicit_aliases_share_an_id_across_divisions(league, source, name):
    res = TeamMatcher().resolve(source, name, league)
    assert (res.canonical_team_id, res.match_method) == ("ita_cagliari", "exact")


def test_unknown_fixture_is_retained_and_warned_not_fuzzy_matched(caplog):
    csv = b"Date,HomeTeam,AwayTeam,FTHG,FTAG\n01/12/26,Cagliarii,Venezia,1,0\n02/12/26,Cagliari,Venezia,1,0\n"
    with caplog.at_level(logging.WARNING):
        records, summary = build_canonical_records(parse_football_data_csv(csv, "I1", "2627"), [], TeamMatcher())
    assert [r["home_team_id"] for r in records] == ["ita_cagliarii", "ita_cagliari"]
    assert len({r["match_uid"] for r in records}) == 2
    assert [a["source_team_name"] for a in summary.unresolved_aliases] == ["Cagliarii"]
    assert sum("Unresolved team alias" in r.message for r in caplog.records) == 1
    assert "Cagliarii" in caplog.text and "2026-12-01" in caplog.text
    assert not teams_match("Cagliarii", "Venezia", "Cagliari", "Venezia", "I1", TeamMatcher())


def test_ambiguous_normalized_alias_is_not_arbitrarily_assigned():
    aliases = [("club_a", "Example FC", "football_data", "Example FC", "I1"),
               ("club_b", "Example AC", "football_data", "Example AC", "I1")]
    for seeds in (aliases, aliases[::-1]):
        matcher = TeamMatcher(seeds)
        assert matcher.resolve("football_data", "Example FC", "I1").canonical_team_id == "club_a"
        assert matcher.resolve("oddspapi", "Example", "I1").match_method == "unresolved_fallback"


def test_malformed_fixture_logs_but_unplayed_fixture_is_not_canonical(caplog):
    csv = b"Date,HomeTeam,AwayTeam,FTHG,FTAG\nnot-a-date,Cagliari,Venezia,1,0\n01/12/26,Cagliari,Venezia,,\n02/12/26,Cagliari,Venezia,1,\n,,\n"
    records, _ = build_canonical_records(parse_football_data_csv(csv, "I1", "2627"), [], TeamMatcher())
    assert records == []
    assert sum("Skipping malformed" in r.message for r in caplog.records) == 1
    assert sum("Skipping incomplete score" in r.message for r in caplog.records) == 1


def test_canonical_identity_collision_fails_visibly():
    csv = b"Date,HomeTeam,AwayTeam,FTHG,FTAG\n01/12/26,Cagliari,Venezia,1,0\n01/12/26,Cagliari Calcio,Venezia,1,0\n"
    with pytest.raises(ValueError, match="Canonical fixture identity collision"):
        build_canonical_records(parse_football_data_csv(csv, "I1", "2627"), [], TeamMatcher())


def test_anchor_requires_deterministic_resolution_to_actual_history(caplog):
    row = ("ita_cagliari", "ita_venezia", 1, 0, "Cagliari Calcio", "Venezia FC", "2627", date(2026, 12, 1))
    asof = datetime(2026, 12, 10, tzinfo=timezone.utc)
    aliases = [("Cagliari", "ita_cagliari"), ("Venezia", "ita_venezia"), ("Inter Milan", "ita_inter_milan")]
    metadata = {}
    grid, _ = archive_anchor([row] * 60, aliases, "I1", asof, ("Cagliari", "Venezia"), asof, metadata=metadata)
    assert grid.sum() == pytest.approx(1.0)
    assert metadata["model_source"] == "archive_elo"
    for pair in (("Cagliarii", "Venezia"), ("Cagliari", "Inter Milan")):
        assert archive_anchor([row] * 60, aliases, "I1", asof, pair, asof)[0] is None
    assert sum("cannot resolve both teams to history" in r.message for r in caplog.records) == 2