from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipelines.quant.analyze_shadow_ev_buckets import analyze, attribution, deduplicate
from pipelines.quant.score_matrix import dixon_coles_matrix
from pipelines.scanner import fair_price_telemetry as telemetry
from pipelines.scanner.settle_shadow_ev_zero_credit import load_csv, run, settlement_evidence, supplement_closes


NOW = datetime(2026, 12, 23, 9, tzinfo=timezone.utc)
ROOT = Path(__file__).resolve().parents[3]


def observations(provider='the_odds_api', code='E0', grid=None, metadata=None, boards=None):
    return telemetry.build_observations(
        boards or {('ML', None): {'pinnacle': [2.0, 3.4, 4.0],
                                  'retail_a': [2.05, 3.1, 4.0], 'retail_b': [2.1, 3.2, 4.1],
                                  'retail_c': [2.2, 3.3, 4.2]}},
        grid, metadata or {}, fixture_key=f'{provider}:one', code=code, home='Home FC', away='Away FC',
        kickoff=NOW + timedelta(hours=50), observed_at=NOW, provider=provider,
    )


@pytest.mark.parametrize('value,expected', [(-0.1, 'LT_0'), (0, 'EV_0_05'), (.499, 'EV_0_05'),
    (.5, 'EV_05_10'), (1, 'EV_10_15'), (1.5, 'EV_15_20'), (2, 'EV_20_30'),
    (3, 'EV_30_50'), (5, 'EV_GT_50'), (50, 'EV_GT_50')])
def test_ev_bucket_boundaries(value, expected):
    assert telemetry.ev_bucket(value) == expected


@pytest.mark.parametrize('hours,expected', [(73, 'GT_72H'), (72, 'H48_72'), (48, 'H48_72'),
                                          (47.99, 'H24_48'), (24, 'H24_48'), (23.99, 'LT_24H')])
def test_timing_bucket_boundaries(hours, expected):
    assert telemetry.timing_bucket(hours) == expected


@pytest.mark.parametrize('bad', [float('nan'), float('inf'), 0, -1])
def test_invalid_timing_rejected(bad):
    with pytest.raises(ValueError):
        telemetry.timing_bucket(bad)


def test_null_ml_key_and_signed_ah_canonical_key():
    assert telemetry.line_key(None) == 'NONE'
    assert telemetry.line_key(-0.5) == '-0.500'
    assert telemetry.line_key(-0.0) == '0.000'
    with pytest.raises(ValueError):
        telemetry.line_key(0.0001)
    obs, radar = observations(boards={('AH', -0.5): {'pinnacle': [1.9, 2.0], 'retail': [2, 2]}})
    assert [r['line_key'] for r in radar] == ['-0.500', '0.500']
    assert all(r['line_key'] == 'NONE' for r in observations()[1])


def test_derived_formulas_and_soft_median_excludes_sharp_and_exchange():
    obs, radar = observations()
    row = obs[0]
    assert row['soft_book_count'] == 3
    assert row['soft_median_odds'] == 2.1
    assert row['soft_median_spread_pct'] == pytest.approx(100 * (2.1 / row['sharp_fair_odds'] - 1))
    assert row['best_soft_odds'] == 2.2
    assert row['ev_vs_sharp_pct'] == pytest.approx(100 * (row['sharp_prob'] * 2.2 - 1))
    for price in radar:
        assert price['min_playable_odds'] == pytest.approx(price['sharp_fair_odds'] * 1.02)
        assert price['strong_value_odds'] == pytest.approx(price['sharp_fair_odds'] * 1.05)
        assert price['fair_prob'] == pytest.approx(1 / price['sharp_fair_odds'])
    obs, _ = observations(boards={('ML', None): {'pinnacle': [2, 3.4, 4], 'retail': [2, 3, 4],
                                               'betfair-ex': [99, 99, 99], 'singbet': [100, 100, 100]}})
    assert obs[0]['soft_book_count'] == 1
    assert obs[0]['soft_median_odds'] is obs[0]['soft_median_spread_pct'] is None
    assert obs[0]['best_soft_odds'] == 2


def test_radar_oddspapi_hard_false_even_with_environment_flag(monkeypatch):
    monkeypatch.setenv('RADAR_ALLOW_ODDSPAPI', 'true')
    assert telemetry.RADAR_ALLOW_ODDSPAPI is False
    obs, radar = observations(provider='oddspapi')
    assert len(obs) == 3 and radar == []
    assert observations(provider='the-odds-api')[1]
    for code in ('SC0', 'G1', 'POL', 'SWZ', 'DNK', 'JPN', 'AUT'):
        obs, radar = observations(code=code)
        assert radar == [] and all(not r['is_public_league'] for r in obs)


def test_pinnacle_only_board_has_radar_but_no_retail_observations():
    obs, radar = observations(boards={('ML', None): {'pinnacle': [2, 3.4, 4],
        'pinnacle+30': [2.1, 3.5, 4.1], 'betfair-ex': [99, 99, 99]}})
    assert obs == []
    assert len(radar) == 3
    assert all(r['soft_median_spread_pct'] is None for r in radar)
    assert [r['fair_prob'] for r in radar] == pytest.approx(telemetry.devig_market('ML', [2, 3.4, 4]))


def test_other_sharp_book_is_not_silently_used_as_pinnacle_reference():
    obs, radar = observations(boards={('ML', None): {'singbet': [2, 3.4, 4], 'retail': [2.2, 3.5, 4]}})
    assert obs == radar == []


def test_all_sides_including_negative_and_marginal_without_playable_filter():
    probabilities = telemetry.devig_market('ML', [2, 3.4, 4])
    prices = [(1 + ev / 100) / prob for ev, prob in zip((-1, 1.25, 1.75), probabilities)]
    obs, radar = observations(boards={('ML', None): {'pinnacle': [2, 3.4, 4], 'retail': prices}})
    assert {r['ev_bucket'] for r in obs} == {'LT_0', 'EV_10_15', 'EV_15_20'}
    assert len(radar) == 3
    assert all('published' not in r and 'tier' not in r for r in obs)


@pytest.mark.parametrize('source,expected', [('archive_elo', 'archive_dc_elo'),
    ('sharp_odds_fallback', 'sharp_grid_fallback'), ('unavailable', 'unavailable')])
def test_model_provenance_not_mislabeled(source, expected):
    obs, _ = observations(grid=dixon_coles_matrix(1.4, 1.1), metadata={'model_source': source})
    assert {r['model_prob_source'] for r in obs} == {expected}
    if expected != 'archive_dc_elo':
        assert all(attribution(r) == expected for r in obs)
    if expected == 'unavailable':
        assert all(r['model_prob'] is None and r['ev_vs_model_pct'] is None
                   and r['model_vs_sharp_diff_pp'] is None for r in obs)


class Connection:
    def __init__(self):
        self.calls = []
        self.aborted = False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        if sql.startswith('ROLLBACK TO SAVEPOINT'):
            self.aborted = False
        elif self.aborted:
            raise RuntimeError('transaction aborted')
        if sql.startswith('INSERT INTO public.salmo_shadow_ev_candidates'):
            self.aborted = True
            raise RuntimeError('simulated missing table')
        if sql.startswith('SELECT pick_id'):
            return self
        return self

    def fetchone(self):
        return None


def test_savepoint_failure_rolls_back_and_preserves_later_sealing(caplog):
    conn = Connection()
    obs, radar = observations()
    telemetry.write_observations(conn, obs[:1], radar[:1])
    texts = [sql for sql, _ in conn.calls]
    assert 'ROLLBACK TO SAVEPOINT sp_phase11_telemetry' in texts
    assert texts.count('RELEASE SAVEPOINT sp_phase11_telemetry') == 2
    assert any('INSERT INTO public.salmo_fair_price_snapshots' in sql for sql in texts)
    assert not any('INSERT INTO public.salmo_picks_ledger' in sql for sql in texts)
    conn.execute('SEALING_TRANSACTION_STILL_USABLE')
    assert not conn.aborted
    assert 'simulated missing table' not in caplog.text


def test_snapshot_upsert_uses_line_key_and_guards_provider():
    conn = Connection()
    _, radar = observations()
    telemetry.write_observations(conn, [], radar[:1])
    sql, params = next((s, p) for s, p in conn.calls if s.startswith('INSERT INTO public.salmo_fair_price_snapshots'))
    assert 'ON CONFLICT (fixture_key, market, selection, line_key) DO UPDATE' in sql
    assert 'LEFT JOIN LATERAL' in sql
    assert "CASE WHEN lp.pick_id IS NULL THEN 'MONITORING' ELSE 'SIGNAL_ACTIVE' END" in sql
    assert params['line_key'] == 'NONE'
    conn.calls.clear()
    telemetry.write_observations(conn, [], [dict(radar[0], source_provider='oddspapi')])
    assert not conn.calls


def test_sql_strict_isolation_append_only_and_no_legacy_mutation():
    sql = (ROOT / 'db/migrations/ledger/20261223000025_phase11_fair_price_and_shadow_ev.sql').read_text()
    assert "CHECK (source_provider = 'the-odds-api')" in sql
    assert 'UNIQUE (fixture_key, market, selection, line_key)' in sql
    assert 'UNIQUE (candidate_id, benchmark_source)' in sql
    assert 'BEFORE UPDATE OR DELETE' in sql and 'BEFORE TRUNCATE' in sql
    for table in ('salmo_fair_price_snapshots', 'salmo_shadow_ev_candidates', 'salmo_shadow_ev_settlements'):
        assert f'ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY' in sql
    assert 'GRANT SELECT, INSERT ON public.salmo_shadow_ev_candidates, public.salmo_shadow_ev_settlements TO service_role' in sql
    assert 'UPDATE public.salmo_picks_ledger' not in sql
    assert 'ALTER TABLE public.salmo_picks_ledger' not in sql
    assert 'salmo_guard_sealed_pick' not in sql and 'salmo_guard_clv_evidence_append_only' not in sql


def test_zero_transport_modules_and_no_public_exposure():
    for path in ('pipelines/scanner/fair_price_telemetry.py', 'pipelines/scanner/settle_shadow_ev_zero_credit.py',
                 'pipelines/quant/analyze_shadow_ev_buckets.py'):
        source = (ROOT / path).read_text()
        assert 'import httpx' not in source and 'import requests' not in source
        assert 'telegram_notify' not in source and 'from pipelines.scanner.providers' not in source
    for path in (ROOT / 'src/app/api/public', ROOT / 'src/app/api/mcp'):
        files = path.rglob('*.ts') if path.is_dir() else []
        assert all('salmo_shadow_ev_' not in p.read_text() for p in files)


def test_zero_credit_settlement_and_unsupported_ah_bfe():
    candidate = dict(observations()[0][0], candidate_id='candidate')
    candidate['kickoff_utc'] = NOW - timedelta(days=1)
    rows = [dict(date=candidate['kickoff_utc'].date(), home='Home FC', away='Away FC',
                 home_goals=2, away_goals=1, PIN=[2, 3.4, 4], BFE=[2.1, 3.5, 4.1], source_dataset='test')]
    evidence = settlement_evidence(candidate, rows, 'BFE', NOW)
    assert evidence['status'] == 'matched' and evidence['outcome'] == 'WIN'
    assert float(evidence['unit_pnl']) == pytest.approx(candidate['best_soft_odds'] - 1)
    assert evidence['clv_pct'] == pytest.approx(100 * (candidate['best_soft_odds'] / evidence['closing_sharp_odds'] - 1))
    assert settlement_evidence(dict(candidate, market='AH'), rows, 'BFE')['status'] == 'unsupported_bfe_ah'
    assert settlement_evidence(candidate, rows * 2, 'PIN')['status'] == 'ambiguous_match'


def test_clustered_analysis_does_not_inflate_n_or_blend_benchmarks():
    rows = []
    base = dict(observations()[0][0], candidate_id='a', benchmark_source='PIN', clv_pct=2)
    for i in range(250):
        rows.append(dict(base, candidate_id=str(i), observed_at=NOW + timedelta(seconds=i)))
    rows.append(dict(base, candidate_id='bfe', benchmark_source='BFE', clv_pct=-2))
    assert len(deduplicate(rows)) == 2
    report = analyze(rows, resamples=100)
    assert report['groups']['benchmark']['PIN/PIN']['n'] == 1
    assert report['groups']['benchmark']['PIN/PIN']['numerical_gate_passed'] is False
    assert report['groups']['benchmark']['BFE/BFE']['mean_clv_pct'] == -2
    assert report['groups']['benchmark']['PIN/PIN']['fixture_clustered_ci95'] is None


def test_csv_uses_closing_not_opening_prices(tmp_path):
    path = tmp_path / 'E0.csv'
    path.write_text('Date,HomeTeam,AwayTeam,FTHG,FTAG,PSH,PSD,PSA,PSCH,PSCD,PSCA,BFECH,BFECD,BFECA\n'
                    '22/12/2026,Home FC,Away FC,2,1,9,9,9,2,3.4,4,2.1,3.5,4.1\n', encoding='utf-8')
    row = load_csv(path)[0]
    assert row['PIN'] == ['2', '3.4', '4']
    assert row['BFE'] == ['2.1', '3.5', '4.1']


def test_local_supplement_preserves_provider_provenance_and_archive_prices():
    candidate = dict(observations()[0][0], candidate_id='candidate', kickoff_utc=NOW - timedelta(days=1))
    archived = dict(date=candidate['kickoff_utc'].date(), home='Home FC', away='Away FC',
                    home_goals=2, away_goals=1, PIN=[2, 3.4, 4], BFE=[None, None, None],
                    source_dataset='archive.matches_canonical')
    local = dict(archived, PIN=[9, 9, 9], BFE=[2.1, 3.5, 4.1], source_dataset='local_football_data_csv')
    rows = supplement_closes([archived], [local])
    assert len(rows) == 1 and rows[0]['PIN'] == archived['PIN']
    assert archived['BFE'] == [None, None, None]
    assert settlement_evidence(candidate, rows, 'PIN')['source_dataset'] == 'archive.matches_canonical'
    assert settlement_evidence(candidate, rows, 'BFE')['source_dataset'] == 'local_football_data_csv'
    assert supplement_closes([archived], [local, local])[0]['BFE'] == [None, None, None]
    assert supplement_closes([archived], [dict(local, home_goals=3)])[0]['BFE'] == [None, None, None]
    partial = dict(archived, BFE=[2.1, None, None])
    assert supplement_closes([partial], [local])[0]['BFE'] == [2.1, None, None]
    assert len(supplement_closes([], [local, local])) == 2


def test_settlement_run_queries_actual_canonical_columns_without_writes():
    from pipelines.archive.db import CANONICAL_COLUMNS

    candidate = ('candidate', 'E0', NOW - timedelta(days=1), 'Home FC', 'Away FC', 'ML', 'HOME', None, 2.2)

    class ArchiveConnection:
        def __init__(self):
            self.calls = []
            self.rows = []

        def execute(self, sql, params=None):
            self.calls.append(sql)
            if 'FROM public.salmo_shadow_ev_candidates' in sql:
                self.rows = [candidate]
            elif 'FROM archive.matches_canonical' in sql:
                columns = sql.split('SELECT', 1)[1].split('FROM', 1)[0].split(',')
                assert all(c.strip() in CANONICAL_COLUMNS for c in columns)
                self.rows = [(candidate[2].date(), 'Home FC', 'Away FC', 2, 1, 2, 3.4, 4, 2.1, 3.5, 4.1)]
            return self

        def fetchall(self):
            return self.rows

    conn = ArchiveConnection()
    assert run(conn) == {'matched': 2}
    assert conn.calls[0] == 'SET TRANSACTION READ ONLY'
    assert not any('INSERT' in sql or 'UPDATE' in sql or 'DELETE' in sql for sql in conn.calls)


def test_production_path_still_excludes_subthreshold_and_nonplayable():
    from collections import Counter
    from pipelines.scanner.run_7day_scan import prices_for_fixture
    from pipelines.scanner.telegram_notify import filter_public_football_picks
    board = {('ML', None): {'pinnacle': [2, 3.4, 4], 'retail': [1.9, 3, 3.5]}}
    assert prices_for_fixture(board, None, 'E0', 'MID_SEASON', {('E0', 'ML'): {'status': 'GO'}}, {}, Counter()) == []
    row = dict(league_code='SC0', market='ML', confidence_tier='SHADOW', is_published=False, status='SHADOW')
    assert filter_public_football_picks([row]) == []


def test_telemetry_failure_in_real_evaluate_does_not_change_sealing(monkeypatch):
    # Reuse existing production-seal regression fixture rather than reproducing
    # its canonical payload. Real integration invokes savepoints on its stub DB.
    from pipelines.scanner.tests.test_p0_policy import test_versioned_seal_payload_and_explainability_metadata
    test_versioned_seal_payload_and_explainability_metadata(monkeypatch, 'E0', 'ACTIVE', 'GO')
