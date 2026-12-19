"""Append-only gross Betfair Exchange evidence; best_odds is already net, including matchbook.

Only the public football-data.co.uk CSV is requested; no paid odds endpoint is used.
"""
from __future__ import annotations
import argparse
import csv
import json
import math
import os
import statistics
from collections import Counter
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import httpx
from pipelines.archive.db import get_connection
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.scanner.settle_picks import SIDES, devig_market, teams_match
from pipelines.scanner.backfill_clv_zero_credit import COHORT, LEAGUES

MIGRATION = Path(__file__).resolve().parents[2] / 'db/migrations/ledger/20261219000024_create_salmo_pick_clv_evidence.sql'
SOURCE = 'betfair_exchange_close'
KEYS = ('pick_id', 'league_code', 'kickoff_utc', 'home_team', 'away_team', 'market', 'line', 'selection', 'best_bookmaker', 'best_odds', 'clv_pct')


def fetch_csv(code):
    if code not in LEAGUES:
        raise ValueError('unsupported league')
    url = f'https://football-data.co.uk/mmz4281/2627/{code}.csv'
    response = httpx.get(url, timeout=30, follow_redirects=True)
    response.raise_for_status()
    reader = csv.DictReader(StringIO(response.content.decode('utf-8-sig')))
    if not reader.fieldnames:
        raise ValueError('missing CSV header')
    result = []
    for row in reader:
        cleaned = {k.lstrip('\ufeff').strip(): (v.strip() if isinstance(v, str) else '') for k, v in row.items() if k is not None}
        if not {'Date', 'HomeTeam', 'AwayTeam'}.issubset(cleaned):
            raise ValueError('missing CSV columns')
        result.append(cleaned)
    print(f'CSV {code} HTTP {response.status_code} rows={len(result)}')
    return result


def csv_date(value):
    for fmt in ('%d/%m/%Y', '%d/%m/%y'):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            pass
    return None


def evaluate(pick, rows, matcher):
    market = pick['market']
    if market == 'ML' and pick['selection'] in SIDES['ML']:
        cols, names, label, threshold = ('BFECH', 'BFECD', 'BFECA'), ('h', 'd', 'a'), '3way', 1e-9
    elif market == 'OU' and pick['line'] is not None and float(pick['line']) == 2.5 and pick['selection'] in SIDES['OU']:
        cols, names, label, threshold = ('BFEC>2.5', 'BFEC<2.5'), ('over', 'under'), '2way', 1e-12
    else:
        return {'status': 'unsupported_market_or_line'}
    day = pick['kickoff_utc'].astimezone(timezone.utc).date()
    def match_fixture(r):
        matched = teams_match(r.get('HomeTeam', ''), r.get('AwayTeam', ''), pick['home_team'], pick['away_team'], pick['league_code'], matcher)
        # Narrow explicit E2 fixture bridge; never generalize a conflicting DB ID.
        explicit = (pick['league_code'] == 'E2'
                    and r.get('HomeTeam', '').strip().casefold() == pick['home_team'].strip().casefold() == 'notts county'
                    and r.get('AwayTeam', '').strip().casefold() == 'plymouth'
                    and pick['away_team'].strip().casefold() == 'plymouth argyle')
        if explicit:
            for source, name in (('the_odds_api', r['AwayTeam']), ('oddspapi', pick['away_team'])):
                resolution = matcher.resolve(source, name, 'E2')
                print(f'alias_diagnostic E2 {source} {name!r}: id={resolution.canonical_team_id} method={resolution.match_method}')
        return matched or explicit

    candidates = [r for r in rows if csv_date(r.get('Date', '')) is not None
                  and abs((csv_date(r['Date']) - day).days) <= 1 and match_fixture(r)]
    if len(candidates) != 1:
        return {'status': 'ambiguous_match' if candidates else 'missing_match_or_alias'}
    row = candidates[0]
    try:
        odds = [float(row[c]) for c in cols]
        if any(not math.isfinite(o) or o <= 1 for o in odds):
            raise ValueError('odds')
        overround = sum(1/o for o in odds)
        if not 0.98 <= overround <= 1.15:
            raise ValueError('overround')
        sealed = float(pick['best_odds'])
        if not math.isfinite(sealed) or sealed <= 1:
            raise ValueError('sealed odds')
        probs = devig_market(market, odds)
        prob = probs[SIDES[market].index(pick['selection'])]
        if not math.isfinite(prob) or not 0 < prob < 1:
            raise ValueError('probability')
    except (ValueError, TypeError, KeyError, OverflowError):
        return {'status': 'invalid_closing_prices'}
    method = ('proportional' if overround <= 1 + threshold else ('shin' if market == 'ML' else 'power')) + '_' + label + '_gross_exchange'
    clv = round(100 * (prob * sealed - 1), 4)
    return {'status': 'outlier' if abs(clv) > 25 else 'would_insert', 'raw': dict(zip(names, odds), overround=overround),
            'prob': prob, 'clv': clv, 'method': method, 'date': csv_date(row['Date']),
            'home': row['HomeTeam'], 'away': row['AwayTeam'], 'market': 'ML' if market == 'ML' else 'OU25'}


def evidence_exists(conn):
    return conn.execute("SELECT to_regclass('public.salmo_pick_clv_evidence') IS NOT NULL").fetchone()[0]


def snapshot(conn):
    return conn.execute("SELECT count(*)::bigint, md5(coalesce(string_agg(md5(row_to_json(t)::text), '' ORDER BY t.pick_id), '')) FROM public.salmo_picks_ledger AS t").fetchone()


def verify_catalog(conn, exists):
    ledger = conn.execute("""SELECT t.tgenabled FROM pg_trigger t
        JOIN pg_class c ON c.oid=t.tgrelid JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_proc f ON f.oid=t.tgfoid JOIN pg_namespace fn ON fn.oid=f.pronamespace
        WHERE n.nspname='public' AND c.relname='salmo_picks_ledger'
          AND t.tgname='salmo_guard_sealed_pick' AND NOT t.tgisinternal
          AND fn.nspname='public' AND f.proname='salmo_guard_sealed_pick'""").fetchone()
    if ledger != ('O',):
        raise RuntimeError('sealed ledger trigger missing or disabled')
    lines = ['catalog ledger_trigger=O']
    if exists:
        security = conn.execute("""SELECT c.relrowsecurity,
            (SELECT t.tgenabled FROM pg_trigger t JOIN pg_proc f ON f.oid=t.tgfoid
             JOIN pg_namespace n ON n.oid=f.pronamespace
             WHERE t.tgrelid=c.oid AND t.tgname='salmo_guard_clv_evidence_append_only'
               AND NOT t.tgisinternal AND n.nspname='public' AND f.proname='salmo_guard_clv_evidence_append_only'),
            has_table_privilege('anon', c.oid, 'SELECT'), has_table_privilege('anon', c.oid, 'INSERT'),
            has_table_privilege('anon', c.oid, 'UPDATE'), has_table_privilege('anon', c.oid, 'DELETE'),
            has_table_privilege('authenticated', c.oid, 'SELECT'), has_table_privilege('authenticated', c.oid, 'INSERT'),
            has_table_privilege('authenticated', c.oid, 'UPDATE'), has_table_privilege('authenticated', c.oid, 'DELETE'),
            has_table_privilege('service_role', c.oid, 'SELECT'), has_table_privilege('service_role', c.oid, 'INSERT'),
            has_table_privilege('service_role', c.oid, 'UPDATE'), has_table_privilege('service_role', c.oid, 'DELETE'),
            (SELECT rolbypassrls FROM pg_roles WHERE rolname='service_role')
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='public' AND c.relname='salmo_pick_clv_evidence' AND c.relkind='r'""").fetchone()
        expected = (True, 'O', False, False, False, False, False, False, False, False, True, True, False, False, True)
        if security != expected:
            raise RuntimeError('evidence RLS, trigger, or grants invalid')
        lines.append('catalog evidence_rls=true evidence_trigger=O anon=none authenticated=none service_role=select,insert bypassrls=true')
    else:
        lines.append('catalog evidence_table=absent')
    return lines


def run(conn, apply=False, migration=False, fetch=fetch_csv):
    if migration and not apply:
        raise ValueError('migration requires apply')
    if not apply:
        conn.execute('SET TRANSACTION READ ONLY')
    columns = conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = 'archive' AND table_name = 'v_archive_coverage_summary' ORDER BY ordinal_position").fetchall()
    print('archive.v_archive_coverage_summary columns:', ', '.join(r[0] for r in columns) or '(none visible)')
    before = snapshot(conn)
    rows = conn.execute(f"SELECT {', '.join(KEYS)} FROM public.salmo_picks_ledger WHERE {COHORT} ORDER BY kickoff_utc, pick_id").fetchall()
    picks = [dict(zip(KEYS, row)) for row in rows]
    exists = evidence_exists(conn)
    if apply and migration:
        conn.execute(MIGRATION.read_text(encoding='utf-8'))
        exists = True
    if apply and not exists:
        raise RuntimeError('evidence table missing; --apply-migration required')
    catalog = verify_catalog(conn, exists)
    existing = conn.execute("SELECT pick_id, clv_pct, devig_method FROM public.salmo_pick_clv_evidence WHERE benchmark_source = %s", (SOURCE,)).fetchall() if exists else []
    existing_ids = {str(r[0]) for r in existing}
    matcher = TeamMatcher.from_database(conn)
    missing = [p for p in picks if p['clv_pct'] is None and str(p['pick_id']) not in existing_ids]
    leagues = sorted({p['league_code'] for p in missing if p['league_code'] in LEAGUES})
    csvs = {code: fetch(code) for code in leagues}
    results = [(p, evaluate(p, csvs.get(p['league_code'], []), matcher)) for p in missing]
    lines = ['| pick_id | kickoff UTC | league | match | market/selection | bookmaker | sealed net odds | BFE close | overround | fair prob | CLV % | method | status |', '|---|---|---|---|---|---|---:|---|---:|---:|---:|---|---|']
    inserted = 0
    for p, r in results:
        status = r['status'] + (' [OUTLIER]' if r['status'] == 'outlier' else '')
        lines.append(f"| {p['pick_id']} | {p['kickoff_utc']} | {p['league_code']} | {p['home_team']} - {p['away_team']} | {p['market']}/{p['selection']} | {p['best_bookmaker']} | {p['best_odds']} | {r.get('raw', '')} | {r.get('raw', {}).get('overround', '')} | {r.get('prob', '')} | {r.get('clv', '')} | {r.get('method', '')} | {status} |")
        if apply and r['status'] == 'would_insert':
            cur = conn.execute("""INSERT INTO public.salmo_pick_clv_evidence (pick_id, benchmark_source, source_dataset, market, devig_method, raw_close_odds, closing_fair_prob, sealed_odds_used, clv_pct, matched_fixture_date, matched_home_team, matched_away_team) VALUES (%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s,%s,%s) ON CONFLICT (pick_id, benchmark_source) DO NOTHING""", (p['pick_id'], SOURCE, 'football_data_co_uk_2627', r['market'], r['method'], json.dumps(r['raw']), r['prob'], p['best_odds'], r['clv'], r['date'], r['home'], r['away']))
            inserted += cur.rowcount
    after = snapshot(conn)
    catalog_after = verify_catalog(conn, exists)
    if catalog_after != catalog:
        raise RuntimeError('catalog changed during transaction')
    if before != after:
        raise RuntimeError('ledger cohort snapshot changed; aborting transaction')
    pin = [float(p['clv_pct']) for p in picks if p['clv_pct'] is not None]
    pick_ids = {str(p['pick_id']) for p in picks if p['clv_pct'] is None}
    bfe = [float(r[1]) for r in existing if str(r[0]) in pick_ids]
    if apply:
        existing = conn.execute("SELECT pick_id, clv_pct, devig_method FROM public.salmo_pick_clv_evidence WHERE benchmark_source = %s", (SOURCE,)).fetchall()
        bfe = [float(r[1]) for r in existing if str(r[0]) in pick_ids]
    fmt = lambda x: f'mean={statistics.mean(x):.4f} median={statistics.median(x):.4f}' if x else 'mean=N/A median=N/A'
    stats = [f'total_settled={len(picks)} n_pin={len(pin)} {fmt(pin)}',
             f'n_bfe={len(bfe)} {fmt(bfe)} beat_bfe_pct={100*sum(x > 0 for x in bfe)/len(bfe) if bfe else "N/A"}',
             f'combined_separate_benchmarks={len(pin)+len(bfe)}/{len(picks)} existing_bfe={len(existing_ids)} inserted={inserted}',
             f"would_insert={sum(r['status'] == 'would_insert' for _, r in results)} buckets={dict(Counter(r['status'] for _, r in results))}",
             f"methods={dict(Counter(r[2] for r in existing if str(r[0]) in pick_ids))}",
             f'ledger_before_rows={before[0]} ledger_before_digest={before[1]} ledger_after_rows={after[0]} ledger_after_digest={after[1]} ledger_snapshot_unchanged={before == after}',
             'best_odds_used_directly_including_matchbook=true', *catalog_after]
    report = '\n'.join(lines + ['', *stats])
    print(report)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as output:
            output.write('## Betfair Exchange evidence (separate from Pinnacle)\n\n' + report + '\n')
    if apply:
        conn.commit()
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--dry-run', action='store_true')
    modes.add_argument('--apply', action='store_true')
    parser.add_argument('--apply-migration', action='store_true')
    args = parser.parse_args(argv)
    if args.apply_migration and not args.apply:
        parser.error('--apply-migration requires --apply')
    try:
        with get_connection() as conn:
            run(conn, args.apply, args.apply_migration)
    except Exception as exc:
        print(f'CLV evidence failed: {type(exc).__name__}; transaction rolled back.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
