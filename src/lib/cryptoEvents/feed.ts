import { ASSETS, number, parseGammaMarket, parseKalshiBinaryMarket, priceMarket, row, rows } from './pricing';
import type { Asset, Market, Option, Row } from './pricing';

const TTL = 60_000, STALE = 600_000, TIMEOUT = 8_000, RESPONSE_BUDGET = 1_900;
const DERIBIT = 'https://www.deribit.com/api/v2/public/';
const KALSHI = 'https://api.elections.kalshi.com/trade-api/v2/markets';
const GAMMA = 'https://gamma-api.polymarket.com/public-search';
const MONTHS = 'JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split(' ');
type Health = 'ok' | 'stale' | 'loading' | 'unavailable';

function source<T>(load: () => Promise<T>) {
  let cached: { data: T; at: number } | undefined;
  let pending: Promise<void> | undefined;
  let retryAt = 0;
  return {
    refresh() {
      const now = Date.now();
      if (!pending && now >= retryAt && (!cached || now - cached.at >= TTL)) {
        pending = load().then(data => { cached = { data, at: Date.now() }; }, () => {
          retryAt = Date.now() + 10_000;
        }).finally(() => { pending = undefined; });
      }
      return pending ?? Promise.resolve();
    },
    read(): { data: T | null; at: number | null; health: Health } {
      const age = cached ? Date.now() - cached.at : Infinity;
      if (cached && age <= STALE) return { data: cached.data, at: cached.at, health: age < TTL ? 'ok' : 'stale' };
      return { data: null, at: null, health: pending ? 'loading' : 'unavailable' };
    },
  };
}

async function get(url: string, query: Record<string, string>, signal: AbortSignal) {
  const response = await fetch(`${url}?${new URLSearchParams(query)}`, { cache: 'no-store', signal });
  if (!response.ok) throw new Error(`Upstream HTTP ${response.status}`);
  const payload = row(await response.json());
  if (!payload) throw new Error('Invalid upstream payload');
  return payload;
}

function option(m: Row, asset: Asset): Option | null {
  if (typeof m.instrument_name !== 'string') return null;
  const parsed = /^(BTC|ETH)-(\d{1,2})([A-Z]{3})(\d{2})-(\d+(?:\.\d+)?)-C$/.exec(m.instrument_name);
  const iv = number(m.mark_iv);
  if (!parsed || parsed[1] !== asset || iv === null || iv <= 0) return null;
  const [, , day, month, year, strike] = parsed;
  const monthIndex = MONTHS.indexOf(month);
  const expiry = Date.UTC(2000 + Number(year), monthIndex, Number(day), 8);
  if (monthIndex < 0 || new Date(expiry).getUTCDate() !== Number(day) || Number(strike) <= 0) return null;
  return { name: m.instrument_name, strike: Number(strike), expiry, iv: iv / 100,
    mark_price: m.mark_price, underlying_price: m.underlying_price };
}

function assetSources(asset: Asset) {
  return {
    deribit: source(async () => {
      const signal = AbortSignal.timeout(TIMEOUT);
      const [index, summary] = await Promise.all([
        get(`${DERIBIT}get_index_price`, { index_name: `${asset.toLowerCase()}_usd` }, signal),
        get(`${DERIBIT}get_book_summary_by_currency`, { currency: asset, kind: 'option' }, signal),
      ]);
      const spot = number(row(index.result)?.index_price);
      const options = rows(summary.result).flatMap(m => { const o = option(m, asset); return o ? [o] : []; });
      if (spot === null || spot <= 0 || !options.length) throw new Error('Deribit reference unavailable');
      return { spot, options };
    }),
    kalshi: source(async () => {
      const signal = AbortSignal.timeout(TIMEOUT);
      const found: Row[] = [];
      let cursor: string | undefined;
      for (let page = 0; page < 4; page++) {
        const data = await get(KALSHI, { series_ticker: `KX${asset}D`, status: 'open', limit: '100', ...(cursor ? { cursor } : {}) }, signal);
        if (!Array.isArray(data.markets)) throw new Error('Invalid Kalshi markets');
        found.push(...rows(data.markets));
        if (typeof data.cursor !== 'string' || !data.cursor || data.cursor === cursor) break;
        cursor = data.cursor;
        const now = Date.now();
        if (found.filter(m => parseKalshiBinaryMarket(m, asset, now)).length >= 12) break;
      }
      return found;
    }),
    polymarket: source(async () => {
      const data = await get(GAMMA, { q: `${asset === 'BTC' ? 'Bitcoin' : 'Ethereum'} above`, events_status: 'active', limit_per_type: '10' }, AbortSignal.timeout(TIMEOUT));
      if (data.events != null && !Array.isArray(data.events)) throw new Error('Invalid Gamma events');
      return rows(data.events).flatMap(event => rows(event.markets));
    }),
  };
}

const feeds = { BTC: assetSources('BTC'), ETH: assetSources('ETH') };

async function withinBudget(refreshes: Promise<void>[]) {
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    await Promise.race([Promise.all(refreshes), new Promise<void>(resolve => { timer = setTimeout(resolve, RESPONSE_BUDGET); })]);
  } finally { clearTimeout(timer); }
}

export async function getDeribit(asset: Asset) {
  const fetcher = feeds[asset].deribit;
  const pending = fetcher.refresh();
  if (!fetcher.read().data) await withinBudget([pending]);
  return fetcher.read();
}

function combined(status: Health[]): Health | 'partial' {
  return status.every(s => s === status[0]) ? status[0] : 'partial';
}

export async function getRadar() {
  const required = ASSETS.flatMap(asset => {
    const feed = feeds[asset];
    void feed.polymarket.refresh();
    return [feed.deribit, feed.kalshi].flatMap(fetcher => {
      const pending = fetcher.refresh();
      return fetcher.read().data === null ? [pending] : [];
    });
  });
  if (required.length) await withinBudget(required);
  const now = Date.now();
  const snapshots = ASSETS.map(asset => ({ asset, deribit: feeds[asset].deribit.read(), kalshi: feeds[asset].kalshi.read(), polymarket: feeds[asset].polymarket.read() }));
  const contracts = snapshots.flatMap(({ asset, deribit, kalshi, polymarket }) => {
    if (!deribit.data) return [];
    const { spot, options } = deribit.data;
    const markets = new Map<string, Market>();
    for (const m of kalshi.data ?? []) {
      const parsed = parseKalshiBinaryMarket(m, asset, now);
      if (parsed) markets.set(`kalshi:${parsed.id}`, parsed);
    }
    for (const m of polymarket.data ?? []) {
      const parsed = parseGammaMarket(m, asset, now);
      if (parsed) markets.set(`polymarket:${parsed.id}`, parsed);
    }
    return [...markets.values()].flatMap(m => { const priced = priceMarket(m, options, spot, now); return priced ? [priced] : []; });
  }).sort((a, b) => b.conservative_ev_pct - a.conservative_ev_pct);
  const times = snapshots.flatMap(s => [s.deribit.at, s.kalshi.at, s.polymarket.at]).filter((at): at is number => at !== null);
  return { spot_btc: snapshots[0].deribit.data?.spot ?? null, spot_eth: snapshots[1].deribit.data?.spot ?? null,
    deribit_options_count: snapshots.reduce((count, s) => count + (s.deribit.data?.options.filter(o => o.expiry > now).length ?? 0), 0),
    venue_health: { deribit: combined(snapshots.map(s => s.deribit.health)), kalshi: combined(snapshots.map(s => s.kalshi.health)),
      polymarket: combined(snapshots.map(s => s.polymarket.health)) },
    contracts, fetched_at_utc: times.length ? new Date(Math.max(...times)).toISOString() : null, cache_ttl_sec: TTL / 1000, gross_ev_before_fees: true };
}

export type Radar = Awaited<ReturnType<typeof getRadar>>;
