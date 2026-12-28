"""Pure pricing and contract normalization. All timestamps are UTC milliseconds."""

import math
import re
from datetime import datetime

HOUR = 3_600_000
YEAR_HOURS = 365 * 24


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, OverflowError):
        return None


def timestamp(value):
    if not isinstance(value, str):
        return None
    try:
        date = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return int(date.timestamp() * 1000) if date.tzinfo else None
    except (ValueError, OverflowError):
        return None


def norm_cdf(x):
    return (1 + math.erf(x / math.sqrt(2))) / 2


def bs_digital_prob_above(spot, strike, t_years, iv, r=0.0):
    if not all(math.isfinite(x) and x > 0 for x in (spot, strike, t_years, iv)) or not math.isfinite(r):
        raise ValueError('Invalid Black–Scholes inputs')
    return norm_cdf((math.log(spot) - math.log(strike) + (r - iv * iv / 2) * t_years) / (iv * math.sqrt(t_years)))


def breeden_litzenberger_prob_above(options_same_expiry, strike, spot):
    left = max((o for o in options_same_expiry if o['strike'] <= strike), key=lambda o: o['strike'], default=None)
    right = min((o for o in options_same_expiry if o['strike'] > strike), key=lambda o: o['strike'], default=None)
    if not left or not right or left['expiry'] != right['expiry']:
        return None
    width = right['strike'] - left['strike']
    if not 0 < width <= strike * 0.10:
        return None

    def usd(option):
        mark = number(option.get('mark_price'))
        underlying = number(option.get('underlying_price'))
        return None if mark is None or mark < 0 else mark * (underlying if underlying and underlying > 0 else spot)

    low, high = usd(left), usd(right)
    if low is None or high is None:
        return None
    slope = (low - high) / width
    return min(0.999, max(0.001, slope)) if 0 <= slope <= 1 else None


BARRIER = re.compile(r'\b(hit|reach|touch|dip|drop[ -]+to|all[ -]+time[ -]+high|ath|before|by|ever)\b', re.I)
ABOVE = re.compile(r'\b(?:above|over|exceed|higher than)\s+\$\s*(\d[\d,]*(?:\.\d+)?)([km])?(?![\w,]|\.\d)', re.I)


def parse_polymarket_crypto_above(question):
    if not isinstance(question, str) or BARRIER.search(question):
        return None
    assets = [asset for asset, pattern in [('BTC', r'\b(btc|bitcoin)\b'), ('ETH', r'\b(eth|ethereum)\b')] if re.search(pattern, question, re.I)]
    matches = list(ABOVE.finditer(question))
    if len(assets) != 1 or len(matches) != 1:
        return None
    amount, unit = matches[0].groups()
    strike = number(amount.replace(',', ''))
    strike = number(strike * {'k': 1000, 'm': 1000000}.get((unit or '').lower(), 1)) if strike else None
    return {'asset': assets[0], 'strike': strike} if strike and strike > 0 else None


def book_price(value):
    price = number(value)
    return price if price is not None and 0 < price < 1 else None


def hours_valid(expiry, now):
    return expiry is not None and 0.5 * HOUR <= expiry - now <= 35 * 24 * HOUR


def parse_kalshi_binary_market(market_dict, asset, now=None):
    m = market_dict
    now = int(datetime.now().timestamp() * 1000) if now is None else now
    strike, expiry = number(m.get('floor_strike')), timestamp(m.get('close_time'))
    if (asset not in ('BTC', 'ETH') or m.get('status') not in ('active', 'open') or
            m.get('market_type', 'binary') != 'binary' or m.get('strike_type', 'greater') != 'greater' or
            m.get('cap_strike') not in (None, '') or not strike or strike <= 0 or not hours_valid(expiry, now)):
        return None

    def price(field):
        dollars = number(m.get(field + '_dollars'))
        cents = number(m.get(field))
        return book_price(dollars if dollars is not None else cents / 100 if cents is not None else None)

    def ask(side):
        size = number(m.get(side + '_ask_size_fp'))
        return price(side + '_ask') if size is None or size > 0 else None

    yes, no = ask('yes'), ask('no')
    if not any(p is not None and 0.05 <= p <= 0.95 for p in (yes, no)):
        return None
    metrics = [(number(m.get(field)), field) for field in ('open_interest_fp', 'volume_24h_fp', 'open_interest', 'volume_24h')]
    liquidity, field = max(((v, f) for v, f in metrics if v is not None and v >= 0), key=lambda row: row[0], default=(None, None))
    if not isinstance(m.get('ticker'), str) or not m['ticker'] or not isinstance(m.get('title'), str):
        return None
    return dict(id=m['ticker'], title=m['title'], venue='Kalshi', asset=asset, strike=strike, expiry=expiry,
                yes_ask=yes, no_ask=no, yes_bid=price('yes_bid'), no_bid=price('no_bid'),
                liquidity=liquidity, liquidity_field=field, liquidity_min=100)


def evaluate_contract(*, bs, bl, side, best_ask, best_bid=None, yes_ask=None, no_ask=None,
                      expiry_gap_hours=0, liquidity=None, liquidity_min=0):
    if side not in ('YES', 'NO') or book_price(best_ask) is None:
        raise ValueError('Invalid side or ask')
    prob = bs if bl is None else min(bs, bl) if side == 'YES' else 1 - max(bs, bl)
    if bl is None and side == 'NO':
        prob = 1 - bs
    ev = (prob / best_ask - 1) * 100
    spread = best_ask - best_bid if best_bid is not None else None
    if abs(expiry_gap_hours) > 48:
        status = 'EXPIRY_GAP'
    elif (spread is not None and (spread > 0.04 + 1e-9 or spread < -1e-9)) or (spread is None and yes_ask is not None and no_ask is not None and yes_ask + no_ask > 1.06 + 1e-9):
        status = 'WIDE_SPREAD'
    elif liquidity_min > 0 and (liquidity is None or liquidity < liquidity_min):
        status = 'THIN_LIQ'
    elif ev > 15 + 1e-9:
        status = 'OUTLIER'
    elif ev >= 2 - 1e-9:
        status = 'PLUS_EV'
    else:
        status = 'EFFICIENT'
    return dict(side=side, best_ask=best_ask, best_bid=best_bid, spread=spread, fair_prob_conservative=prob,
                conservative_ev_pct=ev, quality_status=status, model_basis='bs_only' if bl is None else 'bs_and_call_spread')


def benchmark(options, spot, strike, expiry, now):
    valid = [o for o in options if o['expiry'] > now and o['iv'] > 0]
    if not valid or not spot or expiry <= now:
        return None
    ref = min(valid, key=lambda o: (abs(o['expiry'] - expiry), o['expiry'], abs(math.log(o['strike']) - math.log(strike)), o['strike']))
    return dict(ref_option=ref['name'], ref_iv_pct=ref['iv'] * 100, ref_expiry=ref['expiry'],
                expiry_gap_hours=abs(ref['expiry'] - expiry) / HOUR,
                bs=bs_digital_prob_above(spot, strike, (expiry - now) / HOUR / YEAR_HOURS, ref['iv']),
                bl=breeden_litzenberger_prob_above([o for o in valid if o['expiry'] == ref['expiry']], strike, spot))


def parse_gamma_market(m, asset, now):
    parsed = parse_polymarket_crypto_above(m.get('question'))
    expiry = timestamp(m.get('endDate'))
    description = m.get('description')
    outcomes = m.get('outcomes')
    if isinstance(outcomes, str):
        import json
        try:
            outcomes = json.loads(outcomes)
        except ValueError:
            return None
    # Restrict discovery to confirmed point-in-time closing-price rules.
    if (not parsed or parsed['asset'] != asset or not hours_valid(expiry, now) or not m.get('active') or
            m.get('closed') or m.get('archived') or not m.get('acceptingOrders') or outcomes != ['Yes', 'No'] or
            not isinstance(description, str) or not re.search(r'will resolve to "Yes" if[^\n.]*closing[^\n.]*final "Close" price higher', description, re.I)):
        return None
    yes = book_price(m.get('bestAsk'))
    if yes is None or not isinstance(m.get('id'), str):
        return None
    # Gamma liquidity is market-wide, not executable depth at the ask.
    return dict(id=m['id'], title=m['question'], venue='Polymarket', expiry=expiry, **parsed,
                yes_ask=yes, yes_bid=book_price(m.get('bestBid')), no_ask=None, no_bid=None,
                liquidity=None, liquidity_field=None, liquidity_min=250, reported_market_liquidity=number(m.get('liquidityNum')))


def price_market(market, options, spot, now):
    ref = benchmark(options, spot, market['strike'], market['expiry'], now)
    if not ref or not hours_valid(market['expiry'], now):
        return None
    sides = [evaluate_contract(bs=ref['bs'], bl=ref['bl'], side=side.upper(), best_ask=market[side + '_ask'],
                               best_bid=market[side + '_bid'], yes_ask=market['yes_ask'], no_ask=market['no_ask'],
                               expiry_gap_hours=ref['expiry_gap_hours'], liquidity=market['liquidity'], liquidity_min=market['liquidity_min'])
             for side in ('yes', 'no') if market[side + '_ask'] is not None]
    best = max(sides, key=lambda s: (s['quality_status'] == 'PLUS_EV', s['conservative_ev_pct']), default=None)
    return {**market, **ref, **best, 'hours_left': (market['expiry'] - now) / HOUR} if best else None


def manual_quote(options, spot, asset, strike, hours, ask, now, no_ask=None):
    ref = benchmark(options, spot, strike, now + hours * HOUR, now)
    if not ref:
        return None
    yes = evaluate_contract(bs=ref['bs'], bl=ref['bl'], side='YES', best_ask=ask, expiry_gap_hours=ref['expiry_gap_hours'])
    no_prob = 1 - max(ref['bs'], ref['bl'] if ref['bl'] is not None else ref['bs'])
    return dict(**ref, asset=asset, spot=spot, strike=strike, hours=hours, yes_ask=ask, no_ask=no_ask,
                gross_ev_yes_pct=yes['conservative_ev_pct'], gross_ev_no_pct=(no_prob / no_ask - 1) * 100 if no_ask else None,
                max_playable_yes_ask=yes['fair_prob_conservative'] / 1.02, max_playable_no_ask=no_prob / 1.02,
                model_basis=yes['model_basis'], gross_ev_before_fees=True)
