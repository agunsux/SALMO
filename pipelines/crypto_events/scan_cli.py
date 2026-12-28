"""No-auth, read-only CLI for the Crypto Events research lab."""

import argparse
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import urlopen

from .pricing import HOUR, manual_quote, number, parse_gamma_market, parse_kalshi_binary_market, price_market

DERIBIT = 'https://www.deribit.com/api/v2/public/'
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2/markets'
GAMMA = 'https://gamma-api.polymarket.com/public-search'
MONTHS = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split()


def get(url, **query):
    with urlopen(f'{url}?{urlencode(query)}', timeout=8) as response:
        return json.load(response)


def option(row, asset):
    name = row.get('instrument_name', '')
    match = re.fullmatch(rf'{asset}-(\d{{1,2}})([A-Z]{{3}})(\d{{2}})-(\d+(?:\.\d+)?)-C', name)
    iv = number(row.get('mark_iv'))
    if not match or not iv or iv <= 0:
        return None
    day, month, year, strike = match.groups()
    try:
        expiry = datetime(2000 + int(year), MONTHS.index(month) + 1, int(day), 8, tzinfo=timezone.utc)
    except ValueError:
        return None
    return dict(name=name, strike=float(strike), expiry=int(expiry.timestamp() * 1000), iv=iv / 100,
                mark_price=row.get('mark_price'), underlying_price=row.get('underlying_price')) if float(strike) > 0 else None


def kalshi(asset):
    rows, cursor = [], ''
    for _ in range(4):
        response = get(KALSHI, series_ticker=f'KX{asset}D', status='open', limit=100, **({'cursor': cursor} if cursor else {}))
        rows.extend(response['markets'])
        cursor = response.get('cursor')
        if not cursor:
            break
    return rows


def gamma(asset):
    response = get(GAMMA, q=f'{"Bitcoin" if asset == "BTC" else "Ethereum"} above', events_status='active', limit_per_type=10)
    return [market for event in response.get('events', []) for market in event.get('markets', [])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--asset', choices=['BTC', 'ETH'])
    for name in ('strike', 'hours', 'ask', 'no-ask'):
        parser.add_argument(f'--{name}', type=float)
    args = parser.parse_args()
    if any(v is not None for v in vars(args).values()) and not (
        args.asset and number(args.strike) and args.strike > 0 and args.hours is not None and 0.5 <= args.hours <= 840
        and args.ask is not None and 0.01 <= args.ask <= 0.99 and (args.no_ask is None or 0.01 <= args.no_ask <= 0.99)
    ):
        parser.error('Manual mode requires asset, positive strike, hours in 0.5–840 and ask in 0.01–0.99.')
    assets = [args.asset] if args.asset else ['BTC', 'ETH']
    with ThreadPoolExecutor(max_workers=8) as pool:
        jobs = {}
        for asset in assets:
            jobs['spot', asset] = pool.submit(get, DERIBIT + 'get_index_price', index_name=f'{asset.lower()}_usd')
            jobs['calls', asset] = pool.submit(get, DERIBIT + 'get_book_summary_by_currency', currency=asset, kind='option')
            if not args.asset:
                jobs['kalshi', asset] = pool.submit(kalshi, asset)
                jobs['polymarket', asset] = pool.submit(gamma, asset)
        results, health = {}, {}
        for key, job in jobs.items():
            try:
                results[key] = job.result()
                health['/'.join(key)] = 'ok'
            except (OSError, ValueError, KeyError):
                health['/'.join(key)] = 'unavailable'
    now = int(time.time() * 1000)
    spots, contracts, count = {}, [], 0
    for asset in assets:
        spot = number(results.get(('spot', asset), {}).get('result', {}).get('index_price'))
        options = [parsed for row in results.get(('calls', asset), {}).get('result', []) if (parsed := option(row, asset)) and parsed['expiry'] > now]
        spots[asset] = spot
        count += len(options)
        if args.asset:
            quote = manual_quote(options, spot, asset, args.strike, args.hours, args.ask, now, args.no_ask)
            print(json.dumps(quote or {'error': 'Deribit reference unavailable', 'venue_health': health}, indent=2))
            return 0 if quote else 1
        seen = set()
        for venue, mapper in [('kalshi', parse_kalshi_binary_market), ('polymarket', parse_gamma_market)]:
            for raw in results.get((venue, asset), []):
                m = mapper(raw, asset, now)
                if m and m['id'] not in seen and (priced := price_market(m, options, spot, now)):
                    contracts.append(priced)
                    seen.add(m['id'])
    print(json.dumps(dict(spot=spots, deribit_options_count=count, venue_health=health, gross_ev_before_fees=True,
                          contracts=sorted(contracts, key=lambda m: -m['conservative_ev_pct'])), indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
