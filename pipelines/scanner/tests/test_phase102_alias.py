from pipelines.archive.transform.team_matcher import TeamMatcher, normalize_team_name
from pipelines.scanner.run_7day_scan import _norm_team


def test_erzurum_aliases_are_deterministic_across_sources():
    aliases = ['Erzurum BB', 'BB Erzurumspor', 'Erzurumspor', 'Erzurumspor FK']
    matcher = TeamMatcher()
    assert {normalize_team_name(name) for name in aliases} == {'erzurumspor'}
    assert {_norm_team(name) for name in aliases} == {'erzurumspor'}
    assert {matcher.resolve(source, name, 'T1').canonical_team_id
            for source in ('football_data', 'oddspapi', 'the_odds_api')
            for name in aliases} == {'tur_erzurumspor'}