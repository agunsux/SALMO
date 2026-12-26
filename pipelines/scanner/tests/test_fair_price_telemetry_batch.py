from datetime import datetime, timedelta, timezone

from pipelines.scanner import fair_price_telemetry as telemetry


NOW = datetime(2026, 12, 27, 0, 0, tzinfo=timezone.utc)


class RecordingConn:
    def __init__(self, fail_prefix=None):
        self.calls = []
        self.fail_prefix = fail_prefix
        self.aborted = False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        if sql.startswith('ROLLBACK TO SAVEPOINT'):
            self.aborted = False
            return self
        if self.aborted:
            raise RuntimeError('current transaction is aborted')
        if self.fail_prefix and sql.startswith(self.fail_prefix):
            self.aborted = True
            raise RuntimeError('simulated batch failure')
        return self


def _make_shadow(i, *, fixture_key='the-odds-api:f1', league='E0', market='ML', selection='HOME', line=None, observed_at=NOW, ev=1.5):
    return {
        'fixture_key': fixture_key,
        'league_code': league,
        'is_public_league': league in ('E0', 'E1', 'E2', 'E3', 'I1', 'I2', 'D1', 'T1'),
        'home_team': f'Home {i}',
        'away_team': f'Away {i}',
        'kickoff_utc': NOW + timedelta(hours=36),
        'market': market,
        'selection': selection,
        'line': line,
        'line_key': telemetry.line_key(line),
        'model_prob': 0.5,
        'model_prob_source': 'archive_dc_elo',
        'soft_median_spread_pct': 1.0,
        'observed_at': observed_at,
        'provider': 'the-odds-api',
        'sharp_fair_odds': 2.0,
        'sharp_prob': 0.5,
        'best_soft_odds': 2.05,
        'soft_median_odds': 2.02,
        'soft_book_count': 4,
        'model_vs_sharp_diff_pp': 0.0,
        'ev_vs_sharp_pct': ev,
        'ev_vs_model_pct': ev,
        'ev_bucket': telemetry.ev_bucket(ev),
        'hours_to_kickoff': 36.0,
        'timing_bucket': 'H24_48',
        'scan_slot_day': NOW.date(),
    }


def _make_snapshot(i, *, fixture_key='the-odds-api:f1', league='E0', market='ML', selection='HOME', line=None, updated_at=NOW, provider='the-odds-api', fair_odds=2.0):
    return {
        'fixture_key': fixture_key,
        'slug': f'2026-12-28-{league.lower()}-home-{i}-vs-away-{i}',
        'league_code': league,
        'home_team': f'Home {i}',
        'away_team': f'Away {i}',
        'kickoff_utc': NOW + timedelta(hours=36),
        'market': market,
        'selection': selection,
        'line': line,
        'line_key': telemetry.line_key(line),
        'sharp_fair_odds': fair_odds,
        'fair_prob': 1.0 / fair_odds,
        'min_playable_odds': fair_odds * 1.02,
        'strong_value_odds': fair_odds * 1.05,
        'model_fair_odds': 2.0,
        'model_prob': 0.5,
        'model_prob_source': 'archive_dc_elo',
        'soft_median_spread_pct': 1.0,
        'source_provider': provider,
        'updated_at': updated_at,
    }


def test_120_rows_execute_in_at_most_6_round_trips():
    conn = RecordingConn()
    obs = [_make_shadow(i, fixture_key=f'the-odds-api:f{i}') for i in range(80)]
    snaps = [_make_snapshot(i, fixture_key=f'the-odds-api:f{i}') for i in range(40)]

    telemetry.write_observations(conn, obs, snaps)

    assert len(conn.calls) == 6
    shadow_sql, shadow_params = conn.calls[1]
    snap_sql, snap_params = conn.calls[4]
    assert shadow_sql.startswith('INSERT INTO public.salmo_shadow_ev_candidates')
    assert len(shadow_params) == 80 * len(obs[0])
    assert snap_sql.startswith('INSERT INTO public.salmo_fair_price_snapshots')
    assert 'LEFT JOIN LATERAL' in snap_sql
    assert len(snap_params) == 40 * len(telemetry._SNAPSHOT_VALUE_COLS)


def test_deduplication_handles_null_ml_line_and_preserves_conflict_semantics():
    conn = RecordingConn()
    # Shadow: first-write-wins (DO NOTHING)
    obs = [
        _make_shadow(1, fixture_key='f:ml', market='ML', selection='HOME', line=None, ev=1.1),
        _make_shadow(2, fixture_key='f:ml', market='ML', selection='HOME', line=None, ev=4.9),
    ]
    # Snapshots: latest updated_at wins; ties broken by last write (DO UPDATE)
    t1 = NOW
    t2 = NOW + timedelta(minutes=5)
    snaps = [
        _make_snapshot(1, fixture_key='f:ml', market='ML', selection='HOME', line=None, updated_at=t2, fair_odds=2.2),
        _make_snapshot(2, fixture_key='f:ml', market='ML', selection='HOME', line=None, updated_at=t1, fair_odds=9.9),
        _make_snapshot(3, fixture_key='f:ml', market='ML', selection='HOME', line=None, updated_at=t2, fair_odds=2.5),
    ]

    telemetry.write_observations(conn, obs, snaps)

    shadow_params = conn.calls[1][1]
    assert shadow_params['ev_vs_sharp_pct'] == 1.1
    assert shadow_params['line'] is None and shadow_params['line_key'] == 'NONE'

    snap_params = conn.calls[4][1]
    assert snap_params['sharp_fair_odds'] == 2.5
    assert snap_params['line'] is None and snap_params['line_key'] == 'NONE'


def test_batch_savepoint_failure_rolls_back_and_isolates_sealing_tx(caplog):
    conn = RecordingConn(fail_prefix='INSERT INTO public.salmo_shadow_ev_candidates')
    obs = [_make_shadow(i, fixture_key=f'f:{i}') for i in range(10)]
    snaps = [_make_snapshot(i, fixture_key=f'f:{i}') for i in range(5)]

    telemetry.write_observations(conn, obs, snaps)

    sqls = [s for s, _ in conn.calls]
    assert 'ROLLBACK TO SAVEPOINT sp_phase11_telemetry' in sqls
    assert sqls.count('RELEASE SAVEPOINT sp_phase11_telemetry') == 2
    assert any(s.startswith('INSERT INTO public.salmo_fair_price_snapshots') for s in sqls)
    assert not conn.aborted
    assert 'simulated batch failure' not in caplog.text


def test_league_and_provider_isolation_and_chunk_splitting():
    conn = RecordingConn()
    obs = [_make_shadow(i, fixture_key=f'f:{i}') for i in range(505)]
    snaps = [
        _make_snapshot(1, fixture_key='f:bad_league', league='SC0'),
        _make_snapshot(2, fixture_key='f:bad_league2', league='G1'),
        _make_snapshot(3, fixture_key='f:bad_prov', league='E0', provider='oddspapi'),
        *[_make_snapshot(i + 10, fixture_key=f'f:ok:{i}', league='E0') for i in range(251)],
    ]

    telemetry.write_observations(conn, obs, snaps)

    shadow_inserts = [s for s, _ in conn.calls if s.startswith('INSERT INTO public.salmo_shadow_ev_candidates')]
    snap_inserts = [s for s, _ in conn.calls if s.startswith('INSERT INTO public.salmo_fair_price_snapshots')]
    assert len(shadow_inserts) == 3  # 250 + 250 + 5
    assert len(snap_inserts) == 2    # 250 + 1 (SC0, G1, oddspapi filtered out)
    all_snap_params = [p for s, p in conn.calls if s.startswith('INSERT INTO public.salmo_fair_price_snapshots')]
    for p in all_snap_params:
        assert not any(v in ('SC0', 'G1', 'oddspapi') for v in p.values())
