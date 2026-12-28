export type Asset = 'BTC' | 'ETH';
export type Side = 'YES' | 'NO';
export type Row = Record<string, unknown>;
export const HOUR = 3_600_000;
export const ASSETS = ['BTC', 'ETH'] as const;
export type Option = { name: string; strike: number; expiry: number; iv: number; mark_price: unknown; underlying_price: unknown };
export type Market = {
  id: string; title: string; asset: Asset; venue: 'Kalshi' | 'Polymarket'; strike: number; expiry: number;
  yes_ask: number | null; yes_bid: number | null; no_ask: number | null; no_bid: number | null;
  liquidity: number | null; liquidity_field: string | null; liquidity_min: number; reported_market_liquidity?: number | null;
};

export function row(value: unknown): Row | null {
  return value !== null && typeof value === 'object' && !Array.isArray(value) ? value as Row : null;
}
export function rows(value: unknown): Row[] {
  return Array.isArray(value) ? value.flatMap((item: unknown) => { const parsed = row(item); return parsed ? [parsed] : []; }) : [];
}
export function number(value: unknown): number | null {
  if (typeof value !== 'number' && (typeof value !== 'string' || !/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[+-]?\d+)?$/i.test(value.trim()))) return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}
function timestamp(value: unknown) {
  if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value)) return null;
  return number(Date.parse(value));
}
export function hoursValid(expiry: number | null, now: number): expiry is number {
  return expiry !== null && expiry - now >= HOUR / 2 && expiry - now <= 840 * HOUR;
}
function bookPrice(value: unknown) {
  const p = number(value);
  return p !== null && p > 0 && p < 1 ? p : null;
}

// JS has no native erf. This normal CDF approximation is within 8e-8 absolute error.
export function normCdf(x: number) {
  if (x === 0) return 0.5;
  const a = Math.abs(x);
  const t = 1 / (1 + 0.2316419 * a);
  const tail = Math.exp(-a * a / 2) / Math.sqrt(2 * Math.PI) * t *
    (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
  return x > 0 ? 1 - tail : tail;
}
export function bsDigitalProbAbove(spot: number, strike: number, tYears: number, iv: number, r = 0) {
  if (![spot, strike, tYears, iv].every(x => Number.isFinite(x) && x > 0) || !Number.isFinite(r)) throw new RangeError('Invalid Black–Scholes inputs');
  return normCdf((Math.log(spot) - Math.log(strike) + (r - iv * iv / 2) * tYears) / (iv * Math.sqrt(tYears)));
}
export function breedenLitzenbergerProbAbove(options: Option[], strike: number, spot: number) {
  let left: Option | undefined, right: Option | undefined;
  for (const option of options) {
    if (option.strike <= strike && (!left || option.strike > left.strike)) left = option;
    if (option.strike > strike && (!right || option.strike < right.strike)) right = option;
  }
  if (!left || !right || left.expiry !== right.expiry) return null;
  const width = right.strike - left.strike;
  if (width <= 0 || width > strike * 0.10) return null;
  function usd(o: Option) {
    const mark = number(o.mark_price), underlying = number(o.underlying_price);
    return mark === null || mark < 0 ? null : mark * (underlying !== null && underlying > 0 ? underlying : spot);
  }
  const low = usd(left), high = usd(right);
  if (low === null || high === null) return null;
  const slope = (low - high) / width;
  return slope >= 0 && slope <= 1 ? Math.min(0.999, Math.max(0.001, slope)) : null;
}

export function parsePolymarketCryptoAbove(question: unknown) {
  if (typeof question !== 'string' || /\b(hit|reach|touch|dip|drop[ -]+to|all[ -]+time[ -]+high|ath|before|by|ever)\b/i.test(question)) return null;
  const btc = /\b(btc|bitcoin)\b/i.test(question), eth = /\b(eth|ethereum)\b/i.test(question);
  const matches = [...question.matchAll(/\b(?:above|over|exceed|higher than)\s+\$\s*(\d[\d,]*(?:\.\d+)?)([km])?(?![\w,]|\.\d)/gi)];
  if (btc === eth || matches.length !== 1) return null;
  const [, amount, suffix] = matches[0];
  const strike = Number(amount.replace(/,/g, '')) * (suffix?.toLowerCase() === 'k' ? 1000 : suffix?.toLowerCase() === 'm' ? 1e6 : 1);
  return Number.isFinite(strike) && strike > 0 ? { asset: (btc ? 'BTC' : 'ETH') as Asset, strike } : null;
}
export function parseKalshiBinaryMarket(m: Row, asset: Asset, now = Date.now()): Market | null {
  const strike = number(m.floor_strike), expiry = timestamp(m.close_time);
  if ((m.status !== 'active' && m.status !== 'open') || (m.market_type !== undefined && m.market_type !== 'binary') ||
      (m.strike_type !== undefined && m.strike_type !== 'greater') || (m.cap_strike != null && m.cap_strike !== '') ||
      strike === null || strike <= 0 || !hoursValid(expiry, now) || typeof m.ticker !== 'string' || !m.ticker || typeof m.title !== 'string') return null;
  function price(field: string) {
    const dollars = number(m[`${field}_dollars`]), cents = number(m[field]);
    return bookPrice(dollars ?? (cents === null ? null : cents / 100));
  }
  function ask(side: string) {
    const size = number(m[`${side}_ask_size_fp`]);
    return size === null || size > 0 ? price(`${side}_ask`) : null;
  }
  const yes_ask = ask('yes'), no_ask = ask('no');
  if (![yes_ask, no_ask].some(p => p !== null && p >= 0.05 && p <= 0.95)) return null;
  let liquidity: number | null = null, liquidity_field: string | null = null;
  for (const field of ['open_interest_fp', 'volume_24h_fp', 'open_interest', 'volume_24h']) {
    const value = number(m[field]);
    if (value !== null && value >= 0 && (liquidity === null || value > liquidity)) [liquidity, liquidity_field] = [value, field];
  }
  return { id: m.ticker, title: m.title, asset, venue: 'Kalshi', strike, expiry, yes_ask, no_ask,
    yes_bid: price('yes_bid'), no_bid: price('no_bid'), liquidity, liquidity_field, liquidity_min: 100 };
}
export function parseGammaMarket(m: Row, asset: Asset, now: number): Market | null {
  const parsed = parsePolymarketCryptoAbove(m.question), expiry = timestamp(m.endDate);
  let outcomes = m.outcomes;
  if (typeof outcomes === 'string') {
    try { outcomes = JSON.parse(outcomes) as unknown; } catch { return null; }
  }
  const yes_ask = bookPrice(m.bestAsk);
  if (!parsed || parsed.asset !== asset || !hoursValid(expiry, now) || m.active !== true || m.closed || m.archived ||
      m.acceptingOrders !== true || !Array.isArray(outcomes) || outcomes.length !== 2 || outcomes[0] !== 'Yes' || outcomes[1] !== 'No' ||
      typeof m.description !== 'string' || !/will resolve to "Yes" if[^\n.]*closing[^\n.]*final "Close" price higher/i.test(m.description) ||
      yes_ask === null || typeof m.id !== 'string' || typeof m.question !== 'string') return null;
  return { id: m.id, title: m.question, venue: 'Polymarket', expiry, ...parsed, yes_ask, yes_bid: bookPrice(m.bestBid),
    no_ask: null, no_bid: null, liquidity: null, liquidity_field: null, liquidity_min: 250, reported_market_liquidity: number(m.liquidityNum) };
}

type Evaluation = { bs: number; bl: number | null; side: Side; best_ask: number; best_bid?: number | null;
  yes_ask?: number | null; no_ask?: number | null; expiry_gap_hours?: number; liquidity?: number | null; liquidity_min?: number };
export function evaluateContract({ bs, bl, side, best_ask, best_bid = null, yes_ask = null, no_ask = null,
  expiry_gap_hours = 0, liquidity = null, liquidity_min = 0 }: Evaluation) {
  if (!['YES', 'NO'].includes(side) || bookPrice(best_ask) === null) throw new RangeError('Invalid side or ask');
  const fair_prob_conservative = side === 'YES' ? Math.min(bs, bl ?? bs) : 1 - Math.max(bs, bl ?? bs);
  const conservative_ev_pct = (fair_prob_conservative / best_ask - 1) * 100;
  const spread = best_bid === null ? null : best_ask - best_bid;
  const quality_status = Math.abs(expiry_gap_hours) > 48 ? 'EXPIRY_GAP'
    : (spread !== null && (spread > 0.04 + 1e-9 || spread < -1e-9)) || (spread === null && yes_ask !== null && no_ask !== null && yes_ask + no_ask > 1.06 + 1e-9) ? 'WIDE_SPREAD'
    : liquidity_min > 0 && (liquidity === null || liquidity < liquidity_min) ? 'THIN_LIQ'
    : conservative_ev_pct > 15 + 1e-9 ? 'OUTLIER' : conservative_ev_pct >= 2 - 1e-9 ? 'PLUS_EV' : 'EFFICIENT';
  return { side, best_ask, best_bid, spread, fair_prob_conservative, conservative_ev_pct, quality_status,
    model_basis: bl === null ? 'bs_only' : 'bs_and_call_spread' } as const;
}
export function benchmark(options: Option[], spot: number | null, strike: number, expiry: number, now: number) {
  if (!spot || spot < 0 || expiry <= now) return null;
  const valid = options.filter(o => o.expiry > now && o.iv > 0);
  const strikeGap = (o: Option) => Math.abs(Math.log(o.strike) - Math.log(strike));
  const [ref] = valid.sort((a, b) => Math.abs(a.expiry - expiry) - Math.abs(b.expiry - expiry) || a.expiry - b.expiry || strikeGap(a) - strikeGap(b) || a.strike - b.strike);
  if (!ref) return null;
  return { ref_option: ref.name, ref_iv_pct: ref.iv * 100, ref_expiry: ref.expiry, expiry_gap_hours: Math.abs(ref.expiry - expiry) / HOUR,
    bs: bsDigitalProbAbove(spot, strike, (expiry - now) / HOUR / 8760, ref.iv),
    bl: breedenLitzenbergerProbAbove(valid.filter(o => o.expiry === ref.expiry), strike, spot) };
}
export function priceMarket(market: Market, options: Option[], spot: number | null, now: number) {
  const ref = benchmark(options, spot, market.strike, market.expiry, now);
  if (!ref || !hoursValid(market.expiry, now)) return null;
  const sides = (['YES', 'NO'] as const).flatMap(side => {
    const best_ask = side === 'YES' ? market.yes_ask : market.no_ask;
    const best_bid = side === 'YES' ? market.yes_bid : market.no_bid;
    return best_ask === null ? [] : [evaluateContract({ ...market, ...ref, side, best_ask, best_bid })];
  });
  const [best] = sides.sort((a, b) => Number(b.quality_status === 'PLUS_EV') - Number(a.quality_status === 'PLUS_EV') || b.conservative_ev_pct - a.conservative_ev_pct);
  return best ? { ...market, ...ref, ...best, hours_left: (market.expiry - now) / HOUR } : null;
}
export function manualQuote(options: Option[], spot: number | null, asset: Asset, strike: number, hours: number, ask: number, now: number, no_ask: number | null = null) {
  const ref = benchmark(options, spot, strike, now + hours * HOUR, now);
  if (!ref) return null;
  const yes = evaluateContract({ ...ref, side: 'YES', best_ask: ask });
  const noProb = 1 - Math.max(ref.bs, ref.bl ?? ref.bs);
  return { ...ref, asset, spot, strike, hours, yes_ask: ask, no_ask, model_basis: yes.model_basis, gross_ev_before_fees: true,
    gross_ev_yes_pct: yes.conservative_ev_pct, gross_ev_no_pct: no_ask === null ? null : (noProb / no_ask - 1) * 100,
    max_playable_yes_ask: yes.fair_prob_conservative / 1.02, max_playable_no_ask: noProb / 1.02 };
}
