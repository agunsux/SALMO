from datetime import datetime, timezone

import pytest

from pipelines.crypto_events.pricing import (
    bs_digital_prob_above, breeden_litzenberger_prob_above, evaluate_contract,
    manual_quote, parse_gamma_market, parse_kalshi_binary_market, parse_polymarket_crypto_above,
)

NOW = int(datetime(2030, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)
KALSHI = dict(status='active', strike_type='greater', floor_strike=100, close_time='2030-01-02T00:00:00Z',
              ticker='TEST-BTC', title='Bitcoin above threshold', yes_ask_dollars='0.4500',
              no_ask_dollars='0.5700', yes_bid_dollars='0.4300', open_interest_fp='125.00', volume_24h_fp='15.00')
CALLS = [dict(strike=k, mark_price=p, expiry=NOW + 86400000, underlying_price=100, iv=0.3, name=str(k))
         for k, p in [(95, 0.06), (105, 0.01)]]


def test_bs_and_call_spread():
    assert bs_digital_prob_above(100, 100, 1, 0.2) == pytest.approx(0.4601721627)
    with pytest.raises(ValueError):
        bs_digital_prob_above(100, 0, 1, 0.2)
    assert breeden_litzenberger_prob_above(CALLS, 100, 100) == pytest.approx(0.5)
    assert breeden_litzenberger_prob_above([CALLS[0], {**CALLS[1], 'mark_price': 0.07}], 100, 100) is None
    assert breeden_litzenberger_prob_above([CALLS[0], {**CALLS[1], 'expiry': 0}], 100, 100) is None


def test_kalshi_greater_normalizes_observed_schema():
    market = parse_kalshi_binary_market(KALSHI, 'BTC', NOW)
    assert (market['yes_ask'], market['yes_bid'], market['liquidity'], market['liquidity_field']) == (0.45, 0.43, 125, 'open_interest_fp')
    assert parse_kalshi_binary_market({**KALSHI, 'no_ask_dollars': None, 'no_ask': 52}, 'BTC', NOW)['no_ask'] == 0.52


@pytest.mark.parametrize('changes', [dict(strike_type='between'), dict(strike_type='less'), dict(cap_strike=110),
                                     dict(yes_ask_dollars='0.01', no_ask_dollars='1.00'), dict(status='closed'),
                                     dict(close_time='2030-01-01T00:15:00Z'), dict(yes_ask_size_fp='0', no_ask_size_fp='0')])
def test_reject_kalshi(changes):
    assert parse_kalshi_binary_market({**KALSHI, **changes}, 'BTC', NOW) is None


@pytest.mark.parametrize('word', ['hit', 'reach', 'touch', 'dip', 'drop to', 'all-time high', 'ATH', 'before'])
def test_reject_barrier(word):
    assert parse_polymarket_crypto_above(f'Will Bitcoin {word} or close above $100k?') is None


def test_gamma_does_not_invent_depth_or_quote():
    question = 'Will Ethereum close above $2.5k on January 2?'
    assert parse_polymarket_crypto_above(question) == dict(asset='ETH', strike=2500)
    row = dict(id='test', question=question, description='This market will resolve to "Yes" if the candle closing at noon has a final "Close" price higher than the specified price.',
               active=True, acceptingOrders=True, endDate='2030-01-02T00:00:00Z', outcomes='["Yes","No"]', bestAsk=.5, liquidityNum=500)
    market = parse_gamma_market(row, 'ETH', NOW)
    assert (market['yes_ask'], market['no_ask'], market['liquidity'], market['reported_market_liquidity']) == (.5, None, None, 500)


@pytest.mark.parametrize('status,override', [
    ('PLUS_EV', {}), ('THIN_LIQ', dict(liquidity=99)), ('WIDE_SPREAD', dict(best_bid=.44)),
    ('WIDE_SPREAD', dict(best_bid=None, yes_ask=.50, no_ask=.57)), ('EXPIRY_GAP', dict(expiry_gap_hours=49)),
    ('OUTLIER', dict(best_ask=.47)), ('EFFICIENT', dict(bs=.505)),
])
def test_guards(status, override):
    args = dict(side='YES', bs=.55, bl=.58, best_ask=.50, best_bid=.47, liquidity=100, liquidity_min=100)
    assert evaluate_contract(**{**args, **override})['quality_status'] == status


def test_conservative_both_sides_and_manual_quote():
    args = dict(bs=.55, bl=.58, best_ask=.4)
    assert evaluate_contract(side='YES', **args)['fair_prob_conservative'] == .55
    assert evaluate_contract(side='NO', **args)['fair_prob_conservative'] == pytest.approx(.42)
    assert evaluate_contract(side='NO', **{**args, 'bl': None})['model_basis'] == 'bs_only'
    quote = manual_quote(CALLS, 100, 'BTC', 100, 24, .4, NOW)
    assert quote['gross_ev_no_pct'] is None
    assert quote['max_playable_yes_ask'] == pytest.approx(min(quote['bs'], quote['bl']) / 1.02)
