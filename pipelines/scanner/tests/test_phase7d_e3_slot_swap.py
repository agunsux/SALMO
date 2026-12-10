"""Phase 7D's zero-quota slot swap, evidence, and deterministic E3 aliases."""
import json
import re
from pathlib import Path

from pipelines.archive.transform.team_matcher import DEFAULT_ALIAS_SEEDS, TeamMatcher
from pipelines.quant.features import LEAGUE_TOTAL_MATCHWEEKS
from pipelines.scanner.league_registry import LEAGUES, SETTLEMENT_LEAGUES
from pipelines.scanner.providers import resolve_quota_policy
from pipelines.scanner.run_7day_scan import pocket_status, read_policy
from pipelines.scanner.settle_picks import teams_match

ROOT = Path(__file__).resolve().parents[3]


def test_e3_slot_keeps_quota_and_p1_settlement():
    assert LEAGUES['E3'].tournament == 25
    assert LEAGUES['E3'].sport_key == 'soccer_england_league2'
    assert LEAGUE_TOTAL_MATCHWEEKS['E3'] == 46
    assert 'P1' not in LEAGUES and SETTLEMENT_LEAGUES['P1'].tournament == 238
    quota = resolve_quota_policy({})
    assert (quota.scanner_hard_stop_pct, quota.hard_stop_pct) == (80, 85)
    assert (quota.oddspapi_scanner_cap, quota.oddspapi_settlement_cap) == (200, 212)
    assert (quota.the_odds_api_scanner_cap, quota.the_odds_api_settlement_cap) == (400, 425)


def test_e3_moneyline_policy_matches_exact_artifact_and_other_markets_stay_gated():
    artifact = json.loads((ROOT / 'docs/research/artifacts/salmo_summer_and_e3_expansion_backtest.json').read_text())
    e3 = artifact['walkforward_oos']['E3']
    ml = e3['execution']['M4_TopDown_SharpOpen']['ML']
    policies, _ = read_policy()
    pilot = policies['E3', 'ML']
    assert pilot['status'] == 'PILOT_WATCHLIST'
    assert pocket_status(policies, 'E3', 'ML') == 'PILOT'
    assert pocket_status(policies, 'E3', 'AH') == 'DISABLED'
    assert pocket_status(policies, 'E3', 'OU') == 'DISABLED'
    assert pocket_status(policies, 'E3', 'BTTS') == 'SHADOW'
    for key, field in [('oosBets', 'bets'), ('oosMeanClvPct', 'mean_clv_pct'),
                       ('oosFlatYieldPct', 'flat_yield_pct'), ('oosYieldPValue', 'yield_p_value'),
                       ('oosEce', 'model_ece')]:
        assert pilot[key] == ml[field]
    assert pilot['oosSeasons'] == e3['oos_seasons']


def test_e3_alias_seed_parity_and_no_fuzzy_matching():
    sql = (ROOT / 'db/migrations/archive/20261211000008_seed_e3_team_aliases.sql').read_text()
    rows = set(re.findall(r"\('([^']+)', '([^']+)', '([^']+)', '([^']+)', '(E3)'\)", sql))
    assert rows == {row for row in DEFAULT_ALIAS_SEEDS if row[-1] == 'E3'}
    assert {src: len({r[0] for r in rows if r[2] == src}) for src in {r[2] for r in rows}} == dict(
        football_data=44, oddspapi=44, the_odds_api=44,
    )
    matcher = TeamMatcher()
    for team_id, _, source, alias, league in rows:
        got = matcher.resolve(source, alias, league)
        assert (got.canonical_team_id, got.match_method) == (team_id, 'exact')
    assert teams_match('Milton Keynes Dons', 'Wrexham AFC', 'MK Dons', 'Wrexham', 'E3', matcher)
    assert not teams_match('Wrexhamm', 'MK Dons', 'Wrexham', 'MK Dons', 'E3', matcher)
    assert matcher.resolve('oddspapi', 'Wrexhamm', 'E3').match_method == 'unresolved_fallback'
