"""Read-only audit of missing public CLV against free Pinnacle closing data."""
from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime, timezone
from io import StringIO
import math
import os
from pathlib import Path
import time

import httpx

from pipelines.archive.db import get_connection
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.scanner.settle_picks import teams_match, devig_market, SIDES

LEAGUES = frozenset(('E0', 'E1', 'E2', 'E3', 'I1', 'I2', 'D1', 'T1'))
COHORT = "is_published AND coalesce(status, 'ACTIVE') = 'ACTIVE' AND settlement_status NOT IN ('PENDING', 'VOID')"


def fetch_csv(code):
    if code not in LEAGUES:
        raise ValueError('Unsupported league')
    url = f'https://www.football-data.co.uk/mmz4281/2627/{code}.csv'
    for attempt in range(3):
        try:
            response = httpx.get(url, timeout=30, follow_redirects=False)
            response.raise_for_status()
            rows = list(csv.DictReader(StringIO(response.content.decode('utf-8-sig'))))
            if rows and not {'Date', 'HomeTeam', 'AwayTeam'}.issubset(rows[0]):
                raise ValueError('Unexpected CSV columns')
            return rows
        except (httpx.HTTPError, UnicodeError) as exc:
            if attempt == 2:
                raise RuntimeError(f'Free CSV unavailable for {code}: {type(exc).__name__}; HTTP {getattr(getattr(exc, "response", None), "status_code", None)}') from None
            time.sleep(1 + attempt)
    raise RuntimeError('Free CSV unavailable')


def date_close(day, kickoff):
    utc = kickoff.astimezone(timezone.utc)
    delta = (day - utc.date()).days
    return delta == 0 or (delta == -1 and utc.hour < 4) or (delta == 1 and utc.hour >= 20)


def parse_csv_row(row):
    try:
        day = datetime.strptime(row['Date'].strip(), '%d/%m/%Y').date()
    except (ValueError, KeyError):
        return None
    return {'date': day, 'home': row.get('HomeTeam', ''), 'away': row.get('AwayTeam', ''),
            'ml': [row.get('PSCH'), row.get('PSCD'), row.get('PSCA')],
            'ou': [row.get('PC>2.5'), row.get('PC<2.5')], 'ah': [row.get('PCAHH'), row.get('PCAHA')],
            'ah_line': row.get('AHCh'), 'kickoff': None}


def prices_for(pick, match):
    market, selection, line = pick['market'], pick['selection'], pick['line']
    if market == 'ML' and selection in SIDES['ML']:
        return match['ml']
    # Integer and quarter Asian lines include pushes/splits: a two-way implied
    # probability is not a standalone event probability. Never infer those CLVs.
    if market == 'OU' and selection in SIDES['OU'] and line is not None and float(line) == 2.5:
        return match['ou']
    return None


def evaluate(pick, archive, csv_rows, matcher):
    if pick['market'] not in ('ML', 'OU') or (pick['market'] == 'OU' and (pick['line'] is None or float(pick['line']) != 2.5)) or pick['selection'] not in SIDES.get(pick['market'], ()):
        return {'status': 'unsupported_market_or_line'}
    near = []
    found_missing = False
    for source, candidates in (('archive', archive), ('fd_csv_2627', csv_rows)):
        eligible = []
        for row in candidates:
            if not date_close(row['date'], pick['kickoff_utc']):
                continue
            if row.get('kickoff') is not None and abs((row['kickoff'] - pick['kickoff_utc']).total_seconds()) > 4 * 3600:
                continue
            home_ok = teams_match(row['home'], row['away'], pick['home_team'], pick['away_team'], pick['league_code'], matcher)
            if home_ok:
                eligible.append(row)
            else:
                # Report only plausible partial pair, never infer the missing alias.
                if teams_match(row['home'], row['home'], pick['home_team'], pick['home_team'], pick['league_code'], matcher) or teams_match(row['away'], row['away'], pick['away_team'], pick['away_team'], pick['league_code'], matcher):
                    near.append(f"{row['home']} vs {row['away']}")
        if len(eligible) > 1:
            return {'status': 'ambiguous_match', 'details': f'{source}: {len(eligible)} matches'}
        if not eligible:
            continue
        raw = prices_for(pick, eligible[0])
        try:
            odds = [float(v) for v in raw]
            if any(not math.isfinite(v) or v <= 1 for v in odds):
                raise ValueError('invalid odds')
            prob = devig_market(pick['market'], odds)[SIDES[pick['market']].index(pick['selection'])]
            clv = round((prob * float(pick['best_odds']) - 1.0) * 100.0, 4)
        except (TypeError, ValueError, OverflowError):
            found_missing = True
            continue
        return {'status': f'matched_from_{source}', 'raw': odds, 'prob': prob, 'clv': clv,
                'outlier': abs(clv) > 25}
    if found_missing:
        return {'status': 'missing_pinnacle_close_cols'}
    if near:
        return {'status': 'team_alias_mismatch', 'details': '; '.join(sorted(set(near)))}
    return {'status': 'missing_match_in_free_source'}


def audit(conn, fetch=fetch_csv):
    # This is enforced by PostgreSQL, not merely a convention in this script.
    conn.execute('SET TRANSACTION READ ONLY')
    triggers = conn.execute("""SELECT t.tgname, pg_get_triggerdef(t.oid), pg_get_functiondef(t.tgfoid)
        FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE n.nspname='public' AND c.relname='salmo_picks_ledger' AND NOT t.tgisinternal ORDER BY t.tgname""").fetchall()
    print('=== ACTUAL LEDGER TRIGGERS ===')
    for name, definition, function in triggers:
        print(name, definition, function, sep='\n')
    rows = conn.execute(f"""SELECT pick_id, league_code, kickoff_utc, home_team, away_team, market, line, selection,
        best_bookmaker, best_odds, settlement_status, pnl_units, clv_pct FROM public.salmo_picks_ledger
        WHERE {COHORT} ORDER BY kickoff_utc, pick_id""").fetchall()
    keys = ('pick_id','league_code','kickoff_utc','home_team','away_team','market','line','selection','best_bookmaker','best_odds','settlement_status','pnl_units','clv_pct')
    picks = [dict(zip(keys, row)) for row in rows]
    matcher = TeamMatcher.from_database(conn)
    leagues = sorted({p['league_code'] for p in picks if p['clv_pct'] is None and p['league_code'] in LEAGUES})
    csv_by_league = {code: [x for r in fetch(code) if (x := parse_csv_row(r))] for code in leagues}
    archive_by_league = {}
    for code in leagues:
        rows = conn.execute('''SELECT match_date, home_team_name, away_team_name, kickoff_utc, pin_close_h, pin_close_d, pin_close_a,
             pin_close_over25, pin_close_under25, pin_close_ah_home, pin_close_ah_away, ah_line_close
             FROM archive.matches_canonical WHERE league_code=%s AND season_code=%s''', (code, '2627')).fetchall()
        archive_by_league[code] = [dict(date=r[0], home=r[1], away=r[2], kickoff=r[3], ml=list(r[4:7]), ou=list(r[7:9]), ah=list(r[9:11]), ah_line=r[11]) for r in rows]
    matched = [p for p in picks if p['clv_pct'] is not None]
    missing = [p for p in picks if p['clv_pct'] is None]
    out = []
    for p in missing:
        result = evaluate(p, archive_by_league.get(p['league_code'], []), csv_by_league.get(p['league_code'], []), matcher)
        out.append((p, result))
        print(f"ROW {p['pick_id']} | {p['league_code']} | {p['kickoff_utc']} | {p['home_team']} vs {p['away_team']} | {p['market']} {p['line']} {p['selection']} | {p['best_bookmaker']} | odds={p['best_odds']} | raw={result.get('raw')} | prob={result.get('prob')} | clv={result.get('clv')} | {result['status']} {'[OUTLIER]' if result.get('outlier') else ''} | {result.get('details', '')}")
    eligible = [r for _, r in out if 'clv' in r and not r.get('outlier')]
    values = [float(p['clv_pct']) for p in matched]
    projected = values + [r['clv'] for r in eligible]
    lines = [f"settled={len(picks)} matched_before={len(matched)} unmatched_before={len(missing)} mean_clv_before={sum(values)/len(values) if values else 'N/A'}", f"would_fill={len(eligible)} projected_mean_clv={sum(projected)/len(projected) if projected else 'N/A'} outliers={sum(bool(r.get('outlier')) for _,r in out)}", f"buckets={dict(Counter(r['status'] for _,r in out))}"]
    for label, group in [('matched', matched), ('unmatched', missing)]:
        n = len(group); avg = sum(float(p['best_odds']) for p in group)/n if n else None
        net = sum(float(p['pnl_units'] or 0) for p in group)
        lines.append(f'{label}: bets={n} avg_odds={avg} net_units={net:.4f} roi_pct={100*net/n if n else None}')
    print('\n'.join(lines))
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as f:
            f.write('## Read-only CLV audit\n\n' + '\n'.join(f'- {line}' for line in lines) + '\n')
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--apply', action='store_true')
    args = parser.parse_args(argv)
    if args.apply:
        parser.error('--apply is disabled: settled ledger immutability must not be bypassed')
    try:
        with get_connection() as conn:
            audit(conn)
    except RuntimeError as exc:
        if str(exc).startswith('Free CSV unavailable for '):
            print(str(exc))
        else:
            print('Audit failed: RuntimeError; no database writes attempted.')
        return 1
    except Exception as exc:
        # Do not print database URLs, credentials, or exception messages.
        print(f'Audit failed: {type(exc).__name__}; no database writes attempted.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
