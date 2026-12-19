from datetime import datetime, timezone
from pathlib import Path
import pytest
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.scanner.settle_picks import teams_match, devig_market
from pipelines.scanner import backfill_clv_evidence_bfe as mod


FIXTURES = [
('I1','Bologna','Roma','Bologna','AS Roma'),
('E1','Bristol City','Swansea','Bristol City','Swansea City'),
('D1','Freiburg','Hoffenheim','SC Freiburg','TSG Hoffenheim'),
('E1','Portsmouth','West Brom','Portsmouth','West Bromwich Albion'),
('E1','Stoke','QPR','Stoke City','Queens Park Rangers'),
('T1','Erzurumspor','Kocaelispor','Erzurum BB','Kocaelispor'),
('I1','Genoa','Torino','Genoa','Torino'),
('E0','Everton','Fulham','Everton','Fulham'),
('I1','Lazio','Atalanta','Lazio','Atalanta BC'),
('D1','Elversberg','Stuttgart','Elversberg','VfB Stuttgart'),
('E1','West Ham','Middlesbrough','West Ham United','Middlesbrough'),
('E1','Preston','Portsmouth','Preston North End','Portsmouth'),
('E1','Southampton','Burnley','Southampton','Burnley'),
('D1','Hamburg','Schalke 04','Hamburger SV','FC Schalke 04'),
('E1','Stoke','West Brom','Stoke City','West Bromwich Albion'),
('I1','Cagliari','Venezia','Cagliari','Venezia'),
('D1','FC Koln','RB Leipzig','1. FC K\u00f6ln','RB Leipzig'),
('D1','Paderborn','Elversberg','SC Paderborn','Elversberg'),
('E2','Notts County','Plymouth','Notts County','Plymouth Argyle'),
('E0','Ipswich','Newcastle','Ipswich Town','Newcastle United'),
('E1','Charlton','Swansea','Charlton Athletic','Swansea City'),
('E0','Fulham','Brentford','Fulham','Brentford'),
('E1','Blackburn','Derby','Blackburn Rovers','Derby County'),
('D1',"M'gladbach",'Ein Frankfurt','Borussia Monchengladbach','Eintracht Frankfurt'),
('I1','Como','Bologna','Como','Bologna'),
('I1','Lazio','Roma','Lazio','AS Roma'),
('E0','Sunderland',"Nott'm Forest",'Sunderland','Nottingham Forest'),
('E0','Coventry','Aston Villa','Coventry City','Aston Villa'),
]

@pytest.mark.parametrize('league,h,a,home,away', FIXTURES)
def test_aliases(league,h,a,home,away):
    assert teams_match(h,a,home,away,league,TeamMatcher())


def test_erzurum_alias():
    assert teams_match('Erzurum BB','Kocaelispor','Erzurumspor FK','Kocaelispor','T1',TeamMatcher())


def pick(market='ML', odds=2):
    return dict(pick_id='1',league_code='E0',kickoff_utc=datetime(2026,12,5,tzinfo=timezone.utc),home_team='Everton',away_team='Fulham',market=market,line=2.5 if market=='OU' else None,selection='HOME' if market=='ML' else 'OVER',best_bookmaker='matchbook',best_odds=odds,clv_pct=None)


def row(market, values):
    cols = ('BFECH','BFECD','BFECA') if market=='ML' else ('BFEC>2.5','BFEC<2.5')
    return dict(Date='05/12/2026',HomeTeam='Everton',AwayTeam='Fulham',**dict(zip(cols,map(str,values))))

@pytest.mark.parametrize('market,prices,method', [
('ML',[2.5,3.2,3.3],'shin_3way_gross_exchange'),
('ML',[3,3,3],'proportional_3way_gross_exchange'),
('OU',[1.9,1.9],'power_2way_gross_exchange'),
('OU',[2,2],'proportional_2way_gross_exchange'),
('ML',[3/(1+5e-10)]*3,'proportional_3way_gross_exchange'),
('OU',[2/(1+5e-13)]*2,'proportional_2way_gross_exchange'),
('OU',[2/(1+5e-12)]*2,'power_2way_gross_exchange'),
])
def test_methods(market,prices,method):
    result=mod.evaluate(pick(market),[row(market,prices)],TeamMatcher())
    assert result['method']==method
    assert result['prob']==devig_market(market,prices)[0]


def test_outlier():
    assert mod.evaluate(pick(odds=20),[row('ML',[2.5,3.2,3.3])],TeamMatcher())['status']=='outlier'


def test_migration():
    sql=mod.MIGRATION.read_text().lower()
    for term in ('references public.salmo_picks_ledger(pick_id)', 'unique (pick_id, benchmark_source)', 'enable row level security', 'service_role', 'before update or delete'):
        assert term in sql


class Cursor:
    rowcount=1
    def __init__(self, rows): self.rows=rows
    def fetchall(self): return self.rows
    def fetchone(self): return self.rows[0]

class FakeDB:
    def __init__(self, exists): self.exists=exists; self.sql=[]; self.committed=False; self.ledger='O'; self.security=(True,'O',False,False,False,False,False,False,False,False,True,True,False,False,True); self.snapshots=[(1,'same'),(1,'same')]
    def execute(self, sql, params=None):
        self.sql.append(sql)
        if 'information_schema.columns' in sql: return Cursor([('league_code',)])
        if 'md5(' in sql: return Cursor([self.snapshots.pop(0)])
        if 'SELECT c.relrowsecurity' in sql: return Cursor([self.security])
        if 'SELECT t.tgenabled FROM pg_trigger' in sql: return Cursor([(self.ledger,)])
        if 'SELECT pick_id, league_code' in sql: return Cursor([tuple(pick()[k] for k in mod.KEYS)])
        if 'to_regclass' in sql: return Cursor([(self.exists,)])
        if 'SELECT pick_id, clv_pct, devig_method' in sql: return Cursor([])
        return Cursor([])
    def commit(self): self.committed=True

@pytest.mark.parametrize('apply,exists', [(False,False),(True,True)])
def test_dry_apply(monkeypatch,apply,exists):
    db=FakeDB(exists)
    monkeypatch.setattr(mod.TeamMatcher,'from_database',lambda conn: TeamMatcher())
    mod.run(db,apply=apply,fetch=lambda code:[row('ML',[2.5,3.2,3.3])])
    writes=[s for s in db.sql if s.lstrip().upper().startswith(('INSERT','UPDATE','DELETE'))]
    if apply:
        assert len(writes)==1 and 'INSERT INTO public.salmo_pick_clv_evidence' in writes[0]
        assert 'ON CONFLICT (pick_id, benchmark_source) DO NOTHING' in writes[0]
        assert db.committed
    else:
        assert not writes and not db.committed


def test_digest_change_aborts(monkeypatch):
    db=FakeDB(True); db.snapshots=[(1,'before'),(1,'after')]
    monkeypatch.setattr(mod.TeamMatcher,'from_database',lambda conn: TeamMatcher())
    with pytest.raises(RuntimeError, match='snapshot changed'):
        mod.run(db,apply=True,fetch=lambda code:[row('ML',[2.5,3.2,3.3])])
    assert not db.committed


@pytest.mark.parametrize('fault', ['ledger','rls','trigger','grants'])
def test_catalog_failure_aborts(monkeypatch,fault):
    db=FakeDB(True)
    if fault=='ledger': db.ledger='D'
    else:
        val=list(db.security)
        if fault=='rls': val[0]=False
        if fault=='trigger': val[1]='D'
        if fault=='grants': val[2]=True
        db.security=tuple(val)
    monkeypatch.setattr(mod.TeamMatcher,'from_database',lambda conn: TeamMatcher())
    with pytest.raises(RuntimeError):
        mod.run(db,apply=True,fetch=lambda code:[row('ML',[2.5,3.2,3.3])])
    assert not db.committed


@pytest.mark.parametrize('db_rows', [
    [('db_plymouth','Plymouth Argyle','the_odds_api','Plymouth','E2')],
    [('db_plymouth','Plymouth Argyle','oddspapi','Plymouth Argyle','E2')],
    [('db_other','Plymouth Argyle','oddspapi','Plymouth Argyle','E1'),
     ('db_notts','Notts County','the_odds_api','Notts County','E3')],
])
def test_database_alias_conflicts(db_rows):
    class DB:
        def cursor(self): return self
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql): assert 'archive.team_aliases' in sql
        def fetchall(self): return db_rows
    matcher = TeamMatcher.from_database(DB())
    p = dict(pick(), league_code='E2', home_team='Notts County', away_team='Plymouth Argyle', selection='AWAY', best_odds=2.94)
    r = dict(row('ML',[2.52,3.5,3.1]), HomeTeam='Notts County', AwayTeam='Plymouth')
    assert mod.evaluate(p, [r], matcher)['status'] == 'would_insert'
    assert mod.evaluate(dict(p, away_team='Plymouth Parkway'), [r], matcher)['status'] == 'missing_match_or_alias'


def test_scheduled_sync_safe_flags():
    workflow = (mod.MIGRATION.parents[3] / '.github/workflows/salmo-clv-evidence-bfe.yml').read_text(encoding='utf8')
    assert "23 4 * * 2" in workflow and "23 4 * * 4" in workflow
    schedule = workflow.split('if [ "$EVENT_NAME" = "schedule" ]; then')[1].split('else')[0]
    assert '--apply' in schedule and '--apply-migration' not in schedule
    assert workflow.count('default: false') == 2
