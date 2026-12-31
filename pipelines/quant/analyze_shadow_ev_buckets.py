"""Read-only Phase 11 CLV analysis, fixture-clustered and benchmark-unblended."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from random import Random
from statistics import mean, median

from pipelines.archive.db import get_connection
from pipelines.scanner.fair_price_telemetry import V2_MIN_MEAN_CLV_PCT, V2_MIN_UNIQUE_FIXTURES, V2_ELIGIBLE_BUCKETS


def deduplicate(rows, *, timing=False):
    """Earliest observation per selection (and timing for stratified reports).

    Canonical team names and kickoff identify cross-provider duplicates, while
    retaining fixture_key for auditing. Benchmark data is never blended.
    """
    selected = {}
    for row in sorted(rows, key=lambda r: (r['observed_at'], str(r['candidate_id']))):
        identity = (row['league_code'], str(row['kickoff_utc']), row['home_team'].casefold(), row['away_team'].casefold())
        key = (identity, row['market'], row['selection'], row['line_key'], row['benchmark_source'])
        if timing:
            key += (row['timing_bucket'],)
        selected.setdefault(key, dict(row, cluster=identity))
    return list(selected.values())


def summarize(rows, *, resamples=2000):
    if not rows:
        return dict(n=0, selections=0, mean_clv_pct=None, median_clv_pct=None, beat_close_pct=None,
                    fixture_clustered_ci95=None, numerical_gate_passed=False, promotion_authorized=False)
    clusters = defaultdict(list)
    for row in rows:
        clusters[row['cluster']].append(float(row['clv_pct']))
    # Equal weight per unique fixture; repeated selections cannot inflate n.
    values = [mean(v) for v in clusters.values()]
    rng = Random(1102026)
    draws = sorted(mean(rng.choices(values, k=len(values))) for _ in range(resamples)) if len(values) >= 2 else []
    ci = [draws[int(0.025 * (resamples - 1))], draws[int(0.975 * (resamples - 1))]] if draws else None
    avg = mean(values)
    passed = len(values) >= V2_MIN_UNIQUE_FIXTURES and avg >= V2_MIN_MEAN_CLV_PCT and ci is not None and ci[0] > 0
    return dict(n=len(values), selections=len(rows), mean_clv_pct=avg, median_clv_pct=median(values),
                beat_close_pct=100 * sum(v > 0 for v in values) / len(values), fixture_clustered_ci95=ci,
                numerical_gate_passed=passed, promotion_authorized=False)


def attribution(row):
    if row['model_prob_source'] != 'archive_dc_elo' or row.get('model_prob') is None:
        return row['model_prob_source']
    sharp_positive = float(row['ev_vs_sharp_pct']) > 0
    model_positive = row.get('ev_vs_model_pct') is not None and float(row['ev_vs_model_pct']) > 0
    return 'archive_dc_elo_agreement' if sharp_positive == model_positive else 'archive_dc_elo_disagreement'


def spread_tier(row):
    value = row.get('soft_median_spread_pct')
    return 'insufficient_books' if value is None else 'soft_lagging' if float(value) > 0 else 'aligned_or_below'


def analyze(rows, *, resamples=2000):
    overall = deduplicate(rows)
    stratified = deduplicate(rows, timing=True)
    report = {'policy': {'minimum_unique_fixtures': V2_MIN_UNIQUE_FIXTURES,
                          'minimum_mean_clv_pct': V2_MIN_MEAN_CLV_PCT,
                          'eligible_ev_buckets': sorted(V2_ELIGIBLE_BUCKETS),
                          'promotion_requires_separate_timing_and_independent_model_review': True},
              'groups': {}}
    dimensions = {'benchmark': lambda r: r['benchmark_source'], 'ev_bucket': lambda r: r['ev_bucket'],
                  'timing_bucket': lambda r: r['timing_bucket'], 'market': lambda r: r['market'],
                  'league': lambda r: r['league_code'], 'soft_median_spread_pct': spread_tier,
                  'model_attribution': attribution}
    for name, dimension in dimensions.items():
        groups = defaultdict(list)
        for row in stratified if name == 'timing_bucket' else overall:
            groups[(row['benchmark_source'], dimension(row))].append(row)
        report['groups'][name] = {f'{benchmark}/{key}': summarize(group, resamples=resamples)
                                 for (benchmark, key), group in sorted(groups.items())}
    # Joint strata, not just unrelated marginal summaries, are required for v2.
    joint = defaultdict(list)
    for row in stratified:
        key = '/'.join((row['benchmark_source'], row['ev_bucket'], row['timing_bucket'], attribution(row)))
        joint[key].append(row)
    report['groups']['v2_timing_attribution'] = {key: summarize(group, resamples=resamples) for key, group in sorted(joint.items())}

    # Phase 11/11K AH Shadow Gate summary (strictly separated PIN vs BFE, never auto-promoted).
    ah_pin_rows = [r for r in overall if r['market'] == 'AH' and r['benchmark_source'] == 'PIN']
    ah_bfe_rows = [r for r in overall if r['market'] == 'AH' and r['benchmark_source'] == 'BFE']
    pin_ah_summary = summarize(ah_pin_rows, resamples=resamples)
    bfe_ah_summary = summarize(ah_bfe_rows, resamples=resamples)
    report['ah_shadow_gate'] = {
        'blended': False,
        'auto_promote_public': False,
        'thresholds': {
            'min_unique_fixtures': V2_MIN_UNIQUE_FIXTURES,
            'min_mean_clv_pct': V2_MIN_MEAN_CLV_PCT,
            'min_ci95_lower_pct': 0.0,
        },
        'pinnacle': {
            **pin_ah_summary,
            'unique_fixtures_settled': pin_ah_summary['n'],
            'gate_status': (
                'BUILDING_SAMPLE'
                if pin_ah_summary['n'] < V2_MIN_UNIQUE_FIXTURES
                else ('GATE_PASSED_MANUAL_REVIEW' if pin_ah_summary['numerical_gate_passed'] else 'HOLD_OR_FAIL')
            ),
        },
        'betfair_exchange': {
            **bfe_ah_summary,
            'unique_fixtures_settled': bfe_ah_summary['n'],
            'note': 'Separated from Pinnacle (blended: false); AH BFE close is explicitly unsupported.',
        },
    }
    return report


def run(conn):
    conn.execute('SET TRANSACTION READ ONLY')
    keys = ('candidate_id', 'fixture_key', 'league_code', 'home_team', 'away_team', 'kickoff_utc', 'market',
            'selection', 'line_key', 'observed_at', 'ev_bucket', 'timing_bucket', 'soft_median_spread_pct',
            'model_prob', 'model_prob_source', 'ev_vs_sharp_pct', 'ev_vs_model_pct', 'benchmark_source', 'clv_pct')
    query = ', '.join(f'{"s" if k in ("benchmark_source", "clv_pct") else "c"}.{k}' for k in keys)
    rows = [dict(zip(keys, row)) for row in conn.execute(f'''SELECT {query}
        FROM public.salmo_shadow_ev_candidates c JOIN public.salmo_shadow_ev_settlements s USING (candidate_id)
        WHERE s.outcome <> 'VOID' ORDER BY c.observed_at, c.candidate_id''').fetchall()]
    return analyze(rows)


def main(argv=None):
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:
        with get_connection() as conn:
            print(json.dumps(run(conn), indent=2, sort_keys=True))
    except Exception as exc:
        print(f'Shadow analysis unavailable ({type(exc).__name__}); read-only, no network feed requested.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
