const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const { test } = require('node:test');
const ts = require('typescript');

const root = path.resolve(__dirname, '..');
const source = file => fs.readFileSync(path.join(root, file), 'utf8');
function load(name, dependencies = {}) {
  const filename = path.join(root, 'src/lib/cryptoEvents', `${name}.ts`);
  const compiled = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const m = new Module(filename, module);
  const requireNative = m.require.bind(m);
  m.require = request => Object.hasOwn(dependencies, request) ? dependencies[request] : requireNative(request);
  m._compile(compiled, filename);
  return m.exports;
}
const p = load('pricing');
const now = Date.parse('2030-01-01T00:00:00Z');
const expiry = now + 24 * p.HOUR;
const market = { status: 'active', strike_type: 'greater', ticker: 'TEST-BTC', title: 'Test Bitcoin',
  floor_strike: 100, close_time: new Date(expiry).toISOString(), yes_ask_dollars: '0.45', no_ask_dollars: '0.57',
  yes_bid_dollars: '0.43', open_interest_fp: '125.00', volume_24h_fp: '15.00' };
const calls = [[95, 0.06], [105, 0.01]].map(([strike, mark_price]) => ({ name: String(strike), strike, mark_price, underlying_price: 100, expiry, iv: 0.30 }));

test('digital BS, USD call spread, and tight monotone bracket', () => {
  assert.ok(Math.abs(p.bsDigitalProbAbove(100, 100, 1, 0.2) - 0.4601721627) < 1e-7);
  assert.equal(p.breedenLitzenbergerProbAbove(calls, 100, 100), 0.5);
  assert.equal(p.breedenLitzenbergerProbAbove([calls[0], { ...calls[1], mark_price: 0.09 }], 100, 100), null);
  assert.equal(p.breedenLitzenbergerProbAbove([calls[0], { ...calls[1], expiry: expiry + 1 }], 100, 100), null);
});

test('Kalshi uses observed fixed-point fields, rejects unsupported and nontradable contracts', () => {
  const normalized = p.parseKalshiBinaryMarket(market, 'BTC', now);
  assert.deepEqual([normalized.yes_ask, normalized.yes_bid, normalized.liquidity, normalized.liquidity_field], [0.45, 0.43, 125, 'open_interest_fp']);
  for (const patch of [{ strike_type: 'between' }, { strike_type: 'less' }, { cap_strike: 110 },
    { yes_ask_dollars: '0.01', no_ask_dollars: '1.00' }, { yes_ask_size_fp: '0', no_ask_size_fp: '0' }, { status: 'closed' }]) {
    assert.equal(p.parseKalshiBinaryMarket({ ...market, ...patch }, 'BTC', now), null);
  }
});

test('Polymarket rejects barriers and does not invent NO ask or executable depth', () => {
  const question = 'Will Ethereum close above $2.5k on January 2?';
  assert.deepEqual(p.parsePolymarketCryptoAbove(question), { asset: 'ETH', strike: 2500 });
  for (const word of ['hit', 'reach', 'touch', 'dip', 'drop to', 'all-time high', 'ATH', 'before']) {
    assert.equal(p.parsePolymarketCryptoAbove(`Will Ethereum ${word} or close above $2.5k?`), null);
  }
  const normalized = p.parseGammaMarket({ id: 'test', question, active: true, acceptingOrders: true, outcomes: '["Yes","No"]',
    bestAsk: 0.5, liquidityNum: 500, endDate: new Date(expiry).toISOString(),
    description: 'This market will resolve to "Yes" if the candle closing at noon has a final "Close" price higher than the specified price.' }, 'ETH', now);
  assert.deepEqual([normalized.yes_ask, normalized.no_ask, normalized.liquidity, normalized.reported_market_liquidity], [0.5, null, null, 500]);
});

test('worst model for each side, all guards, no fabricated manual NO EV', () => {
  const args = { bs: 0.55, bl: 0.58, side: 'YES', best_ask: 0.50, best_bid: 0.47, liquidity: 100, liquidity_min: 100 };
  for (const [status, delta] of [['PLUS_EV', {}], ['EXPIRY_GAP', { expiry_gap_hours: 49 }], ['WIDE_SPREAD', { best_bid: 0.44 }],
    ['WIDE_SPREAD', { best_bid: null, yes_ask: 0.50, no_ask: 0.57 }], ['THIN_LIQ', { liquidity: 99 }],
    ['OUTLIER', { best_ask: 0.47 }], ['EFFICIENT', { bs: 0.505 }]]) {
    assert.equal(p.evaluateContract({ ...args, ...delta }).quality_status, status);
  }
  assert.equal(p.evaluateContract(args).fair_prob_conservative, 0.55);
  assert.ok(Math.abs(p.evaluateContract({ ...args, side: 'NO' }).fair_prob_conservative - 0.42) < 1e-12);
  const quote = p.manualQuote(calls, 100, 'BTC', 100, 24, 0.4, now);
  assert.equal(quote.gross_ev_no_pct, null);
  assert.equal(quote.max_playable_yes_ask, Math.min(quote.bs, quote.bl) / 1.02);
});

test('radar is non-blocking on Gamma 403 and caps stale retention', async t => {
  const fetch = global.fetch;
  const originalNow = Date.now;
  t.after(() => { global.fetch = fetch; Date.now = originalNow; });
  let clock = now, fail = false, count = 0, rejectGamma;
  Date.now = () => clock;
  global.fetch = async input => {
    count++;
    const url = new URL(input);
    if (url.hostname.startsWith('gamma')) return new Promise(resolve => { rejectGamma = () => resolve(new Response(null, { status: 403 })); });
    if (fail) return new Response(null, { status: 503 });
    if (url.pathname.endsWith('get_index_price')) return Response.json({ result: { index_price: 100 } });
    if (url.pathname.endsWith('get_book_summary_by_currency')) {
      const asset = url.searchParams.get('currency');
      return Response.json({ result: calls.map(o => ({ instrument_name: `${asset}-2JAN30-${o.strike}-C`, mark_iv: 30, ...o })) });
    }
    return Response.json({ markets: [market] });
  };
  const f = load('feed', { './pricing': p });
  const fresh = await f.getRadar();
  assert.equal(fresh.contracts.length, 2);
  assert.equal(fresh.venue_health.polymarket, 'loading');
  rejectGamma();
  const freshCount = count;
  await f.getRadar();
  assert.equal(count, freshCount);
  fail = true; clock += 61_000;
  assert.equal((await f.getRadar()).venue_health.deribit, 'stale');
  clock += 600_000;
  const unavailable = await f.getRadar();
  assert.equal(unavailable.venue_health.deribit, 'unavailable');
  assert.equal(unavailable.spot_btc, null);
});

test('ten locale labels, localized SEO, four adjacent nav positions and protected pages', () => {
  const locales = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];
  for (const locale of locales) assert.match(JSON.parse(source(`src/i18n/messages/${locale}.json`)).nav.cryptoEvents, /\S/u);
  const shell = source('src/components/editorial/EditorialShell.tsx');
  for (const [tennis, crypto] of [['sidebar-tennis-beta-link', 'sidebar-crypto-lab-link'],
    ['mobile-tennis-beta-link', 'mobile-crypto-lab-link'], ['header-sport-switcher', 'header-crypto-lab-link'],
    ['${dict.nav.tennis} [BETA]', '${dict.nav.cryptoEvents} · LAB']]) {
    assert.ok(shell.indexOf(tennis) >= 0 && shell.indexOf(crypto) > shell.indexOf(tennis));
  }
  assert.match(shell, /showCrypto = !\['\/ledger', '\/picks', '\/tennis\/ledger'\]/);
  assert.match(source('src/app/sitemap.ts'), /suffix: '\/crypto-events'/);
  assert.match(source('src/app/[locale]/crypto-events/page.tsx'), /buildLocalizedMetadata\(\{ locale, pathSuffix: '\/crypto-events'/);
  for (const name of ['pricing', 'feed', 'rateLimit']) assert.doesNotMatch(source(`src/lib/cryptoEvents/${name}.ts`), /from ['"].*(tennis|ledger|mcp|scanner|football)/i);
});
