"""Settle Phase 11 research from already-ingested archive rows or local CSVs.

No HTTP client, odds provider transport, paid scores, ledger writes, or Telegram.
The CLI reads archive.matches_canonical by default. --csv-dir consumes files
already present on disk, not a new download. Unsupported/missing closes stay null
(no evidence row), including explicitly unsupported_bfe_ah.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import json
from pathlib import Path

from pipelines.archive.db import get_connection
from pipelines.archive.transform.team_matcher import normalize_team_name
from pipelines.scanner.fair_price_telemetry import savepoint_write
from pipelines.scanner.pricing import SIDES, devig_market, pnl, status


def matching_rows(candidate, rows):
    day = candidate['kickoff_utc'].astimezone(timezone.utc).date()
    return [row for row in rows
            if row['date'] == day
            and normalize_team_name(row['home']) == normalize_team_name(candidate['home_team'])
            and normalize_team_name(row['away']) == normalize_team_name(candidate['away_team'])]


def settlement_evidence(candidate, rows, benchmark, now=None):
    market = candidate['market']
    if market == 'AH' and benchmark == 'BFE':
        return {'status': 'unsupported_bfe_ah'}
    if market != 'ML':
        # Preserve existing conservative close semantics for Asian split/push
        # lines: no standalone win probability is inferred from two-way odds.
        return {'status': 'unsupported_market_or_line'}
    if benchmark not in ('PIN', 'BFE'):
        raise ValueError('unsupported benchmark')
    matched = matching_rows(candidate, rows)
    if len(matched) != 1:
        return {'status': 'ambiguous_match' if matched else 'missing_match'}
    row = matched[0]
    try:
        if any(type(row[k]) is not int or row[k] < 0 for k in ('home_goals', 'away_goals')):
            raise ValueError('missing final score')
        prices = [float(v) for v in row[benchmark]]
        if len(prices) != 3:
            raise ValueError('incomplete close')
        probs = devig_market('ML', prices)
        prob = probs[SIDES['ML'].index(candidate['selection'])]
        overround = sum(1 / v for v in prices)
        if not 0.98 <= overround <= 1.15:
            raise ValueError('invalid close margin')
        clv = 100 * (prob * float(candidate['best_soft_odds']) - 1)
        if abs(clv) > 25:
            return {'status': 'outlier_close'}
        result = status(row['home_goals'], row['away_goals'], 'ML', None, candidate['selection'])
    except (ValueError, KeyError, TypeError, OverflowError, ZeroDivisionError):
        return {'status': 'missing_or_invalid_close_or_score'}
    return dict(status='matched', candidate_id=candidate['candidate_id'], benchmark_source=benchmark,
                closing_sharp_odds=1 / prob, closing_fair_prob=prob, clv_pct=clv,
                outcome=result, unit_pnl=pnl(result, candidate['best_soft_odds']),
                settled_at=now or datetime.now(timezone.utc),
                source_dataset=row.get(f'{benchmark}_source_dataset', row['source_dataset']))


def load_csv(path):
    rows = []
    with path.open(encoding='utf-8-sig', newline='') as handle:
        for raw in csv.DictReader(handle):
            try:
                day = next(datetime.strptime(raw['Date'], fmt).date()
                           for fmt in ('%d/%m/%Y', '%d/%m/%y') if len(raw['Date']) == (10 if fmt.endswith('%Y') else 8))
                row = dict(date=day, home=raw['HomeTeam'], away=raw['AwayTeam'],
                           home_goals=int(raw['FTHG']), away_goals=int(raw['FTAG']),
                           PIN=[raw.get(k) for k in ('PSCH', 'PSCD', 'PSCA')],
                           BFE=[raw.get(k) for k in ('BFECH', 'BFECD', 'BFECA')],
                           source_dataset='local_football_data_csv')
            except (ValueError, KeyError, StopIteration):
                continue
            rows.append(row)
    return rows


def supplement_closes(archive_rows, local_rows):
    """Fill absent triplets only from unique, score-consistent local matches.

    Never replace archive closes or mix partial triplets. Duplicate local
    identities remain ambiguous, including CSV-only matches.
    """
    def identity(row):
        return row['date'], normalize_team_name(row['home']), normalize_team_name(row['away'])

    local_by_identity = {}
    for row in local_rows:
        local_by_identity.setdefault(identity(row), []).append(row)
    result = []
    identities = {identity(row) for row in archive_rows}
    for archived in archive_rows:
        row = dict(archived)
        matches = local_by_identity.get(identity(row), [])
        if len(matches) == 1:
            local = matches[0]
            if (row['home_goals'], row['away_goals']) == (local['home_goals'], local['away_goals']):
                for benchmark in ('PIN', 'BFE'):
                    if all(v is None or v == '' for v in row[benchmark]):
                        row[benchmark] = local[benchmark]
                        row[f'{benchmark}_source_dataset'] = local['source_dataset']
        result.append(row)
    result.extend(row for row in local_rows if identity(row) not in identities)
    return result


def run(conn, apply=False, csv_dir=None):
    if not apply:
        conn.execute('SET TRANSACTION READ ONLY')
    keys = ('candidate_id', 'league_code', 'kickoff_utc', 'home_team', 'away_team',
            'market', 'selection', 'line', 'best_soft_odds')
    candidates = [dict(zip(keys, row)) for row in conn.execute(f'''SELECT {', '.join(keys)}
        FROM public.salmo_shadow_ev_candidates c WHERE kickoff_utc < now() - interval '3 hours'
        AND EXISTS (SELECT 1 FROM (VALUES ('PIN'),('BFE')) AS b(source)
          WHERE NOT EXISTS (SELECT 1 FROM public.salmo_shadow_ev_settlements s
            WHERE s.candidate_id = c.candidate_id AND s.benchmark_source = b.source))
        ORDER BY kickoff_utc, observed_at''').fetchall()]
    grouped = {}
    for code in sorted({c['league_code'] for c in candidates}):
        rows = conn.execute('''SELECT match_date, home_team_name, away_team_name, home_goals, away_goals,
            pin_close_h, pin_close_d, pin_close_a, bfech, bfecd, bfeca
            FROM archive.matches_canonical WHERE league_code = %s AND home_goals IS NOT NULL
              AND match_date BETWEEN %s AND %s''',
            (code, min(c['kickoff_utc'].date() for c in candidates if c['league_code'] == code),
             max(c['kickoff_utc'].date() for c in candidates if c['league_code'] == code))).fetchall()
        grouped[code] = [dict(date=r[0], home=r[1], away=r[2], home_goals=r[3], away_goals=r[4],
                              PIN=list(r[5:8]), BFE=list(r[8:11]), source_dataset='archive.matches_canonical') for r in rows]
        path = Path(csv_dir) / f'{code}.csv' if csv_dir else None
        if path and path.is_file():
            grouped[code] = supplement_closes(grouped[code], load_csv(path))
    counts = Counter()
    for candidate in candidates:
        for benchmark in ('PIN', 'BFE'):
            result = settlement_evidence(candidate, grouped[candidate['league_code']], benchmark)
            counts[result['status']] += 1
            if apply and result['status'] == 'matched':
                values = {k: v for k, v in result.items() if k != 'status'}
                columns = ', '.join(values)
                params = ', '.join(f'%({k})s' for k in values)
                ok = savepoint_write(conn, lambda: conn.execute(
                    f'INSERT INTO public.salmo_shadow_ev_settlements ({columns}) VALUES ({params}) '
                    'ON CONFLICT (candidate_id, benchmark_source) DO NOTHING', values))
                counts['write_ok' if ok else 'write_failed'] += 1
    if apply:
        conn.commit()
    return dict(counts)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='append evidence only; default read-only')
    parser.add_argument('--csv-dir', type=Path, help='optional already-downloaded football-data CSV directory')
    args = parser.parse_args(argv)
    try:
        with get_connection() as conn:
            print(json.dumps(run(conn, args.apply, args.csv_dir), sort_keys=True))
    except Exception as exc:
        print(f'Shadow settlement stopped ({type(exc).__name__}); no ledger writes.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
