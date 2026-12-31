"""In-memory Phase 11 telemetry. No transport, credentials, or public notifications.

Radar is locked to The Odds API even if a caller attempts to enable OddsPapi.
Asian probabilities and EV are effective per-unit-at-risk, not win probabilities.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
import logging
from math import isfinite
import re
from statistics import median
import unicodedata

from pipelines.scanner.bookmaker_offers import EXCHANGES, SHARP_BOOKS, is_exchange
from pipelines.scanner.league_registry import ALL_SCAN_LEAGUES, LEAGUES, PUBLISHED_LEAGUES
from pipelines.scanner.pricing import SIDES, devig_market, distribution
from pipelines.scanner.sharp_matrix_v2 import build_phase11k_shadow_signals

logger = logging.getLogger(__name__)
RADAR_ALLOW_ODDSPAPI = False  # Written provider approval and a SQL migration required.
V2_MIN_UNIQUE_FIXTURES = 200
V2_MIN_MEAN_CLV_PCT = 1.5
V2_ELIGIBLE_BUCKETS = frozenset({'EV_10_15', 'EV_15_20'})
MODEL_SOURCES = frozenset({'archive_dc_elo', 'sharp_grid_fallback', 'unavailable'})


def canonical_provider(value):
    provider = {'the_odds_api': 'the-odds-api', 'the-odds-api': 'the-odds-api', 'oddspapi': 'oddspapi'}.get(value)
    if provider is None:
        raise ValueError('unsupported telemetry provider')
    return provider


def line_key(line):
    if line is None:
        return 'NONE'
    value = Decimal(str(line))
    if not value.is_finite() or value != value.quantize(Decimal('0.001')):
        raise ValueError('invalid line precision')
    return format(abs(value) if value == 0 else value, '.3f')


def ev_bucket(ev):
    if not isfinite(ev):
        raise ValueError('non-finite EV')
    for bound, name in ((0, 'LT_0'), (0.5, 'EV_0_05'), (1, 'EV_05_10'),
                        (1.5, 'EV_10_15'), (2, 'EV_15_20'), (3, 'EV_20_30'), (5, 'EV_30_50')):
        if ev < bound:
            return name
    return 'EV_GT_50'  # Includes exactly 5%; all buckets are lower-inclusive.


def timing_bucket(hours):
    if not isfinite(hours) or hours <= 0:
        raise ValueError('observation must precede kickoff')
    if hours > 72:
        return 'GT_72H'
    if hours >= 48:
        return 'H48_72'
    if hours >= 24:
        return 'H24_48'
    return 'LT_24H'


def fixture_slug(kickoff, code, home, away):
    def slug(text):
        ascii_text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
        return re.sub(r'[^a-z0-9]+', '-', ascii_text).strip('-') or 'team'
    return f'{kickoff.astimezone(timezone.utc):%Y-%m-%d}-{code.lower()}-{slug(home)}-vs-{slug(away)}'


def valid_price(value):
    return not isinstance(value, bool) and isinstance(value, (float, int)) and isfinite(value) and value > 1


def _valid_finite_num(value):
    return not isinstance(value, bool) and isinstance(value, (float, int)) and isfinite(value)


def _extract_lambdas(metadata, source):
    """Extract optional (lam_home, lam_away) rounded for NUMERIC(8,5) without changing model logic."""
    lh = metadata.get('lam_home')
    la = metadata.get('lam_away')
    if _valid_finite_num(lh) and _valid_finite_num(la) and 0 < lh < 999.99999 and 0 < la < 999.99999:
        return round(float(lh), 5), round(float(la), 5)
    if source == 'archive_dc_elo':
        mu = metadata.get('mu')
        home_elo = metadata.get('home_elo')
        away_elo = metadata.get('away_elo')
        if _valid_finite_num(mu) and _valid_finite_num(home_elo) and _valid_finite_num(away_elo) and mu > 0:
            share = min(0.75, max(0.25, 1.0 / (1.0 + 10.0 ** ((away_elo - home_elo - 65.0) / 700.0))))
            est_h = float(mu) * share
            est_a = float(mu) * (1.0 - share)
            if 0 < est_h < 999.99999 and 0 < est_a < 999.99999:
                return round(est_h, 5), round(est_a, 5)
    return None, None


def build_observations(boards, grid, metadata, *, fixture_key, code, home, away, kickoff, observed_at, provider):
    """All sides/lines before PLAYABLE filtering, from already-validated scan boards.

    Pinnacle-only reference avoids silently promoting a consensus/secondary price
    into a Pinnacle product. Missing soft quotes are not fabricated; Radar can
    still contain a fair price when there is no soft-book observation.
    """
    provider = canonical_provider(provider)
    if code not in ALL_SCAN_LEAGUES:
        return [], []
    hours = (kickoff - observed_at).total_seconds() / 3600
    timing = timing_bucket(hours)
    source = ('archive_dc_elo' if grid is not None and metadata.get('model_source') == 'archive_elo'
              else 'sharp_grid_fallback' if grid is not None and metadata.get('model_source') == 'sharp_odds_fallback'
              else 'unavailable')
    lam_home, lam_away = _extract_lambdas(metadata, source)
    common = dict(fixture_key=fixture_key, league_code=code, home_team=home, away_team=away, kickoff_utc=kickoff)
    observations, snapshots = [], []
    for (market, raw_line), books in boards.items():
        if market not in SIDES:
            continue
        sharp = next((b for b in ('pinnacle', 'pinnacle+30')
                      if b in books and len(books[b]) == len(SIDES[market])
                      and all(valid_price(v) for v in books[b])), None)
        if sharp is None:
            continue
        probabilities = devig_market(market, books[sharp])
        for index, selection in enumerate(SIDES[market]):
            prob = probabilities[index]
            if not 0 < prob < 1:
                continue
            signed = -raw_line if market == 'AH' and selection == 'AWAY' else raw_line
            key = line_key(signed)
            model_prob = None
            if grid is not None and source != 'unavailable':
                dist = distribution(grid, market, signed, selection)
                risk = 1 - dist['PUSH'] - 0.5 * (dist['HALF_WIN'] + dist['HALF_LOSS'])
                value = (dist['WIN'] + 0.5 * dist['HALF_WIN']) / risk if risk > 1e-9 else None
                if value is not None and 0 < value < 1:
                    model_prob = value
            model_source = source if model_prob is not None else 'unavailable'
            # One quote per actual retail bookmaker; exchanges/sharp books excluded.
            soft_quotes = [
                (book, float(prices[index]))
                for book, prices in books.items()
                if book.strip().lower() not in SHARP_BOOKS and not is_exchange(book)
                and len(prices) > index and valid_price(prices[index])
            ]
            soft = [price for _, price in soft_quotes]
            med = median(soft) if len(soft) >= 3 else None
            fair = 1 / prob
            spread = 100 * (med / fair - 1) if med is not None else None
            side = dict(common, market=market, selection=selection, line=signed, line_key=key,
                        model_prob=model_prob, model_prob_source=model_source, soft_median_spread_pct=spread)
            if provider == 'the-odds-api' and code in PUBLISHED_LEAGUES and market in ('ML', 'AH'):
                snapshots.append(dict(side, slug=fixture_slug(kickoff, code, home, away),
                                      sharp_fair_odds=fair, fair_prob=prob,
                                      min_playable_odds=fair * 1.02, strong_value_odds=fair * 1.05,
                                      model_fair_odds=1 / model_prob if model_prob else None,
                                      source_provider=provider, updated_at=observed_at))
            if not soft:
                continue
            best_bookmaker, best = min(soft_quotes, key=lambda item: (-item[1], item[0]))
            ev = 100 * (prob * best - 1)
            observations.append(dict(side, observed_at=observed_at, provider=provider,
                                     is_public_league=code in PUBLISHED_LEAGUES,
                                     sharp_fair_odds=fair, sharp_prob=prob, best_soft_odds=best,
                                     soft_median_odds=med, soft_book_count=len(soft),
                                     model_vs_sharp_diff_pp=100 * (model_prob - prob) if model_prob else None,
                                     ev_vs_sharp_pct=ev, ev_vs_model_pct=100 * (model_prob * best - 1) if model_prob else None,
                                     ev_bucket=ev_bucket(ev), hours_to_kickoff=hours, timing_bucket=timing,
                                     scan_slot_day=observed_at.astimezone(timezone.utc).date(),
                                     sharp_source=sharp, best_bookmaker=best_bookmaker,
                                     lam_home=lam_home, lam_away=lam_away))
    return observations, snapshots


def savepoint_write(conn, operation):
    """Explicit savepoint inside the caller's existing scanner transaction.

    Never log exception messages (which may contain credentials or payloads).
    Rollback failure is fatal: continuing an aborted transaction would be unsafe.
    """
    started = False
    try:
        conn.execute('SAVEPOINT sp_phase11_telemetry')
        started = True
        operation()
        conn.execute('RELEASE SAVEPOINT sp_phase11_telemetry')
        return True
    except Exception as exc:
        if started:
            conn.execute('ROLLBACK TO SAVEPOINT sp_phase11_telemetry')
            conn.execute('RELEASE SAVEPOINT sp_phase11_telemetry')
        logger.warning('Phase11 telemetry skipped (%s); public sealing unchanged', type(exc).__name__)
        return False


BATCH_CHUNK_SIZE = 250

_SNAPSHOT_VALUE_COLS = (
    ('fixture_key', 'text'),
    ('slug', 'text'),
    ('league_code', 'text'),
    ('home_team', 'text'),
    ('away_team', 'text'),
    ('kickoff_utc', 'timestamptz'),
    ('market', 'text'),
    ('selection', 'text'),
    ('line', 'numeric(6,3)'),
    ('line_key', 'text'),
    ('sharp_fair_odds', 'numeric'),
    ('fair_prob', 'numeric'),
    ('min_playable_odds', 'numeric'),
    ('strong_value_odds', 'numeric'),
    ('model_fair_odds', 'numeric'),
    ('model_prob', 'numeric'),
    ('model_prob_source', 'text'),
    ('soft_median_spread_pct', 'numeric'),
    ('source_provider', 'text'),
    ('updated_at', 'timestamptz'),
)
_SNAPSHOT_CONFLICT_COLS = ('fixture_key', 'market', 'selection', 'line_key')

_SHADOW_CONFLICT_COLS = ('fixture_key', 'market', 'selection', 'line_key', 'provider', 'observed_at')
_MATRIX_SIGNAL_CONFLICT_COLS = (
    'fixture_key', 'market', 'selection', 'line_key', 'pricing_type', 'provider', 'observed_at'
)


def build_matrix_signals(
    boards,
    grid,
    metadata,
    *,
    fixture_key,
    code,
    home,
    away,
    kickoff,
    observed_at,
    provider,
    quote_times=None,
):
    """Build isolated Phase 11K SHADOW-only matrix signals (non-blocking helper).

    Never alters public picks, fair_price_snapshots, or salmo_shadow_ev_candidates.
    """
    provider = canonical_provider(provider)
    if code not in ALL_SCAN_LEAGUES or kickoff <= observed_at:
        return []
    source = (
        'archive_dc_elo' if grid is not None and metadata.get('model_source') == 'archive_elo'
        else 'sharp_grid_fallback' if grid is not None and metadata.get('model_source') == 'sharp_odds_fallback'
        else 'unavailable'
    )
    archive_lh, archive_la = _extract_lambdas(metadata, source)
    return build_phase11k_shadow_signals(
        boards,
        fixture_key=fixture_key,
        league_code=code,
        home_team=home,
        away_team=away,
        kickoff_utc=kickoff,
        observed_at=observed_at,
        provider=provider,
        quote_times=quote_times,
        fallback_grid=grid,
        archive_lh=archive_lh,
        archive_la=archive_la,
    )


def _dedupe_first(rows, key_cols):
    seen = set()
    out = []
    for row in rows:
        key = tuple(row[c] for c in key_cols)
        if key not in seen:
            seen.add(key)
            out.append(row)
    return out


def _dedupe_snapshots(rows):
    # Match sequential ON CONFLICT DO UPDATE WHERE EXCLUDED.updated_at >= existing.updated_at.
    chosen = {}
    order = []
    for row in rows:
        if row['source_provider'] != 'the-odds-api' or row['league_code'] not in PUBLISHED_LEAGUES:
            continue
        key = tuple(row[c] for c in _SNAPSHOT_CONFLICT_COLS)
        if key not in chosen:
            order.append(key)
            chosen[key] = row
        elif row['updated_at'] >= chosen[key]['updated_at']:
            chosen[key] = row
    return [chosen[k] for k in order]


def _chunks(rows, size=BATCH_CHUNK_SIZE):
    for start in range(0, len(rows), size):
        yield rows[start:start + size]


def _insert_shadow_chunk(conn, chunk):
    # Table and column names originate exclusively in this module, never user data.
    cols = tuple(chunk[0].keys())
    col_sql = ', '.join(cols)
    params = {}
    tuples_sql = []
    for i, row in enumerate(chunk):
        suffix = '' if len(chunk) == 1 else f'_{i}'
        placeholders = []
        for col in cols:
            pname = f'{col}{suffix}'
            placeholders.append(f'%({pname})s')
            params[pname] = row[col]
        tuples_sql.append(f"({', '.join(placeholders)})")
    conflict = ', '.join(_SHADOW_CONFLICT_COLS)
    return conn.execute(
        f'INSERT INTO public.salmo_shadow_ev_candidates ({col_sql}) '
        f"VALUES {', '.join(tuples_sql)} "
        f'ON CONFLICT ({conflict}) DO NOTHING',
        params,
    )


def _upsert_snapshot_chunk(conn, chunk):
    # Single atomic round-trip: resolve linked_pick_id and status via LEFT JOIN LATERAL.
    col_names = tuple(name for name, _ in _SNAPSHOT_VALUE_COLS)
    params = {}
    tuples_sql = []
    for i, row in enumerate(chunk):
        suffix = '' if len(chunk) == 1 else f'_{i}'
        placeholders = []
        for name, pg_type in _SNAPSHOT_VALUE_COLS:
            pname = f'{name}{suffix}'
            placeholders.append(f'%({pname})s::{pg_type}')
            params[pname] = row[name]
        tuples_sql.append(f"({', '.join(placeholders)})")

    insert_cols = ', '.join((*col_names, 'linked_pick_id', 'status'))
    select_cols = ', '.join(f'v.{name}' for name in col_names)
    alias_cols = ', '.join(col_names)
    update_cols = [c for c in col_names if c not in _SNAPSHOT_CONFLICT_COLS] + ['linked_pick_id', 'status']
    updates = ', '.join(f'{c} = EXCLUDED.{c}' for c in update_cols)

    return conn.execute(
        f'INSERT INTO public.salmo_fair_price_snapshots ({insert_cols}) '
        f'SELECT {select_cols}, lp.pick_id, '
        f"CASE WHEN lp.pick_id IS NULL THEN 'MONITORING' ELSE 'SIGNAL_ACTIVE' END "
        f"FROM (VALUES {', '.join(tuples_sql)}) AS v({alias_cols}) "
        'LEFT JOIN LATERAL ('
        'SELECT p.pick_id FROM public.salmo_picks_ledger p '
        'WHERE p.fixture_key = v.fixture_key AND p.market = v.market '
        'AND p.selection = v.selection AND p.line IS NOT DISTINCT FROM v.line '
        "AND p.is_published = true AND p.status = 'ACTIVE' "
        "AND p.confidence_tier IN ('HIGH_CONFIDENCE','STANDARD_VALUE') "
        'AND p.league_code = v.league_code AND p.ev_pct >= 2 '
        'ORDER BY p.sealed_at LIMIT 1'
        ') lp ON true '
        f"ON CONFLICT ({', '.join(_SNAPSHOT_CONFLICT_COLS)}) DO UPDATE SET {updates} "
        'WHERE EXCLUDED.updated_at >= salmo_fair_price_snapshots.updated_at',
        params,
    )


def _insert_matrix_signal_chunk(conn, chunk):
    # Table and column names originate exclusively in sharp_matrix_v2, never user data.
    cols = tuple(chunk[0].keys())
    col_sql = ', '.join(cols)
    params = {}
    tuples_sql = []
    for i, row in enumerate(chunk):
        suffix = '' if len(chunk) == 1 else f'_{i}'
        placeholders = []
        for col in cols:
            pname = f'{col}{suffix}'
            placeholders.append(f'%({pname})s')
            params[pname] = row[col]
        tuples_sql.append(f"({', '.join(placeholders)})")
    conflict = ', '.join(_MATRIX_SIGNAL_CONFLICT_COLS)
    return conn.execute(
        f'INSERT INTO public.salmo_shadow_matrix_signals ({col_sql}) '
        f"VALUES {', '.join(tuples_sql)} "
        f'ON CONFLICT ({conflict}) DO NOTHING',
        params,
    )


def write_matrix_signals(conn, signals, *, chunk_size=BATCH_CHUNK_SIZE):
    """Non-blocking batched multi-row insert into isolated public.salmo_shadow_matrix_signals."""
    if chunk_size < 1:
        raise ValueError('chunk_size must be >= 1')
    if not signals:
        return
    deduped = _dedupe_first(signals, _MATRIX_SIGNAL_CONFLICT_COLS)
    for chunk in _chunks(deduped, chunk_size):
        savepoint_write(conn, lambda chunk=chunk: _insert_matrix_signal_chunk(conn, chunk))


def write_observations(conn, observations, snapshots, *, chunk_size=BATCH_CHUNK_SIZE, matrix_signals=None):
    if chunk_size < 1:
        raise ValueError('chunk_size must be >= 1')
    deduped_obs = _dedupe_first(observations, _SHADOW_CONFLICT_COLS)
    for chunk in _chunks(deduped_obs, chunk_size):
        savepoint_write(conn, lambda chunk=chunk: _insert_shadow_chunk(conn, chunk))

    deduped_snaps = _dedupe_snapshots(snapshots)
    for chunk in _chunks(deduped_snaps, chunk_size):
        savepoint_write(conn, lambda chunk=chunk: _upsert_snapshot_chunk(conn, chunk))

    if matrix_signals:
        write_matrix_signals(conn, matrix_signals, chunk_size=chunk_size)
