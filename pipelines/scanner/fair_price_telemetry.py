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

from pipelines.scanner.bookmaker_offers import EXCHANGES, SHARP_BOOKS
from pipelines.scanner.league_registry import LEAGUES, PUBLISHED_LEAGUES
from pipelines.scanner.pricing import SIDES, devig_market, distribution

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


def build_observations(boards, grid, metadata, *, fixture_key, code, home, away, kickoff, observed_at, provider):
    """All sides/lines before PLAYABLE filtering, from already-validated scan boards.

    Pinnacle-only reference avoids silently promoting a consensus/secondary price
    into a Pinnacle product. Missing soft quotes are not fabricated; Radar can
    still contain a fair price when there is no soft-book observation.
    """
    provider = canonical_provider(provider)
    if code not in LEAGUES:
        return [], []
    hours = (kickoff - observed_at).total_seconds() / 3600
    timing = timing_bucket(hours)
    source = ('archive_dc_elo' if grid is not None and metadata.get('model_source') == 'archive_elo'
              else 'sharp_grid_fallback' if grid is not None and metadata.get('model_source') == 'sharp_odds_fallback'
              else 'unavailable')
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
            soft = [float(prices[index]) for book, prices in books.items()
                    if book not in SHARP_BOOKS and book not in EXCHANGES
                    and len(prices) > index and valid_price(prices[index])]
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
            best = max(soft)
            ev = 100 * (prob * best - 1)
            observations.append(dict(side, observed_at=observed_at, provider=provider,
                                     is_public_league=code in PUBLISHED_LEAGUES,
                                     sharp_fair_odds=fair, sharp_prob=prob, best_soft_odds=best,
                                     soft_median_odds=med, soft_book_count=len(soft),
                                     model_vs_sharp_diff_pp=100 * (model_prob - prob) if model_prob else None,
                                     ev_vs_sharp_pct=ev, ev_vs_model_pct=100 * (model_prob * best - 1) if model_prob else None,
                                     ev_bucket=ev_bucket(ev), hours_to_kickoff=hours, timing_bucket=timing,
                                     scan_slot_day=observed_at.astimezone(timezone.utc).date()))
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


def _insert(conn, table, row, conflict):
    # Table and column names originate exclusively in this module, never user data.
    columns = ', '.join(row)
    placeholders = ', '.join(f'%({name})s' for name in row)
    return conn.execute(f'INSERT INTO public.{table} ({columns}) VALUES ({placeholders}) {conflict}', row)


def write_observations(conn, observations, snapshots):
    for row in observations:
        savepoint_write(conn, lambda row=row: _insert(conn, 'salmo_shadow_ev_candidates', row,
                        'ON CONFLICT (fixture_key, market, selection, line_key, provider, observed_at) DO NOTHING'))
    for row in snapshots:
        # Defense in depth independent of collection and database CHECKs.
        if row['source_provider'] != 'the-odds-api' or row['league_code'] not in PUBLISHED_LEAGUES:
            continue

        def upsert(row=row):
            linked = conn.execute('''SELECT pick_id FROM public.salmo_picks_ledger
                WHERE fixture_key = %(fixture_key)s AND market = %(market)s AND selection = %(selection)s
                  AND line IS NOT DISTINCT FROM %(line)s::numeric AND is_published = true
                  AND status = 'ACTIVE' AND confidence_tier IN ('HIGH_CONFIDENCE','STANDARD_VALUE')
                  AND league_code = %(league_code)s AND ev_pct >= 2
                ORDER BY sealed_at LIMIT 1''', row).fetchone()
            values = dict(row, linked_pick_id=linked[0] if linked else None,
                          status='SIGNAL_ACTIVE' if linked else 'MONITORING')
            updates = ', '.join(f'{c} = EXCLUDED.{c}' for c in values
                                if c not in ('fixture_key', 'market', 'selection', 'line_key'))
            _insert(conn, 'salmo_fair_price_snapshots', values,
                    f'ON CONFLICT (fixture_key, market, selection, line_key) DO UPDATE SET {updates} '
                    'WHERE EXCLUDED.updated_at >= salmo_fair_price_snapshots.updated_at')

        savepoint_write(conn, upsert)
