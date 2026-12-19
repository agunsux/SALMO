from datetime import date, datetime, timezone
import pytest
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.scanner import backfill_clv_zero_credit as b
from pipelines.scanner.settle_picks import devig_market


def pick(**kw):
    p = dict(league_code='T1', kickoff_utc=datetime(2026,12,9,18,tzinfo=timezone.utc), home_team='Erzurumspor FK', away_team='Besiktas', market='ML', line=None, selection='HOME', best_odds=2.1)
    p.update(kw)
    return p


def game(**kw):
    g = dict(date=date(2026,12,9), home='Erzurum BB', away='Besiktas', kickoff=None, ml=[2.0,3.5,4.0], ou=[1.9,2.0])
    g.update(kw)
    return g


def test_shin_and_alias():
    result = b.evaluate(pick(), [game()], [], TeamMatcher())
    expected = devig_market('ML',[2.0,3.5,4.0])[0]
    assert result['prob'] == expected
    assert result['clv'] == round((expected*2.1-1)*100,4)
    assert result['status'] == 'matched_from_archive'


def test_missing_invalid_ambiguity_outlier():
    m = TeamMatcher()
    assert b.evaluate(pick(), [], [], m)['status'] == 'missing_match_in_free_source'
    assert b.evaluate(pick(), [game(ml=[None,3,4])], [], m)['status'] == 'missing_pinnacle_close_cols'
    assert b.evaluate(pick(), [game(),game()], [], m)['status'] == 'ambiguous_match'
    assert b.evaluate(pick(best_odds=4.5), [game()], [], m)['outlier']
    assert b.evaluate(pick(market='AH',line=0.25), [game()], [], m)['status'] == 'unsupported_market_or_line'


def test_csv_and_timezone():
    g = b.parse_csv_row(dict(Date='09/12/2026', HomeTeam='Erzurum BB', AwayTeam='Besiktas', PSCH='2', PSCD='3.5', PSCA='4'))
    assert b.evaluate(pick(), [], [g], TeamMatcher())['status'] == 'matched_from_fd_csv_2627'
    assert not b.date_close(date(2026,12,8), pick()['kickoff_utc'])


def test_apply_rejected_without_connection(monkeypatch):
    monkeypatch.setattr(b, 'get_connection', lambda: pytest.fail('connection attempted'))
    with pytest.raises(SystemExit): b.main(['--apply'])


def test_audit_read_only(monkeypatch, capsys):
    class Result:
        def __init__(self, rows): self.rows = rows
        def fetchall(self): return self.rows
    class Conn:
        def execute(self, sql, *args):
            assert sql.lstrip().upper().startswith(('SELECT', 'SET TRANSACTION READ ONLY'))
            return Result([])
    monkeypatch.setattr(b.TeamMatcher, 'from_database', lambda conn: TeamMatcher())
    assert b.audit(Conn(), fetch=lambda code: pytest.fail('network used')) == []
    assert 'settled=0' in capsys.readouterr().out
