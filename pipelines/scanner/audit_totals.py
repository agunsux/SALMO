"""Read-only, point-in-time score-grid sanity audit. Not an odds/yield backtest."""
from collections import defaultdict
from datetime import date, datetime, time, timezone
import json

from pipelines.scanner.league_registry import LEAGUES
from pipelines.scanner.pricing import distribution, exact_ev, status
from pipelines.scanner.providers import configure, connect
from pipelines.scanner.run_7day_scan import archive_anchor


def main():
    configure()
    histories = defaultdict(list)
    with connect() as conn, conn.transaction():
        conn.execute('set transaction read only')
        for code,*row in conn.execute('''select league_code,home_team_id,away_team_id,home_goals,away_goals,
            home_team_name,away_team_name,season_code,match_date from archive.matches_canonical where league_code=any(%s)
            and match_date < '2026-07-01' order by match_date,kickoff_utc,home_team_id,away_team_id''',(list(LEAGUES),)):
            histories[code].append(row)
    lines = [1.75,2,2.25,2.75,3]
    metrics = {l:[0,0.,0.,0.] for l in lines}
    for code, history in histories.items():
        for _,__,hg,ag,home,away,season,d in [r for r in history if r[-1]>=date(2026,3,1)][::5]:
            ko = datetime.combine(d,time(),timezone.utc)
            grid,_ = archive_anchor(history,[],code,ko,(home,away),ko)
            if grid is None:
                continue
            for l, (n, brier, implied, observed) in metrics.items():
                dist = distribution(grid,'OU',l,'OVER')
                s = status(hg,ag,'OU',l,'OVER')
                fair = (1-dist['PUSH']-.5*(dist['HALF_WIN']+dist['HALF_LOSS']))/(dist['WIN']+.5*dist['HALF_WIN'])
                assert abs(exact_ev(dist,fair)) < 1e-10
                weight = {'PUSH':1,'HALF_WIN':.5,'HALF_LOSS':.5,'WIN':0,'LOSS':0}
                metrics[l] = [n+1,brier+sum((p-(k==s))**2 for k,p in dist.items()),
                    implied+sum(p*weight[k] for k,p in dist.items()),observed+weight[s]]
    print(json.dumps({l:dict(n=n,brier=round(b/n,4),refund_pred=round(p/n,4),refund_obs=round(o/n,4))
                      for l,(n,b,p,o) in metrics.items() if n},indent=2))


if __name__=='__main__':
    main()