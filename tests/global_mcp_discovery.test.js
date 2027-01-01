const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');
const root = path.resolve(__dirname, '..');
const overrides = {
  '@/app/api/public/proof/route': { GET: async () => Response.json({}) },
  '@/lib/b2b/signals': { SETTLED: ['WIN'], getB2BProof: async () => ({ sample: { records: [{ league_code: 'E0', result: 'WIN', sharp_open_odds: 1.5, sharp_close_odds: 1.8 }] } }) },
  '@/lib/leagues/leagueCatalog': { PUBLIC_PUBLISHED_LEAGUES: ['E0', 'E1', 'I1', 'I2', 'D1', 'T1', 'E2', 'E3'].map(code => ({ code })) },
  '@/lib/ledger/ledgerQueries': { summary: async () => ({ byMarket: [] }) },
  '@/lib/markets/marketLabels': { formatMarketLabel: x => x },
};
function load(file) {
  const abs = path.join(root, file + '.ts');
  const mod = { exports: {} };
  const req = id => overrides[id] || (id.startsWith('@/') ? load('src/' + id.slice(2)) : Module.createRequire(abs)(id));
  const js = ts.transpileModule(fs.readFileSync(abs, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  new Function('require', 'module', 'exports', js)(req, mod, mod.exports);
  return mod.exports;
}
test('offline MCP discovery and redaction', async () => {
  const route = load('src/app/api/mcp/route');
  const get = route.GET();
  assert.match(get.headers.get('content-type'), /charset=utf-8/i);
  const metadata = await get.json();
  assert.equal(metadata.docs_url, 'https://salmo.dev/en/api-docs');
  assert.equal(metadata.openapi_url, 'https://salmo.dev/openapi.json');
  const send = (method, params) => route.POST(new Request('http://localhost/api/mcp', { method: 'POST', body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }) }));
  const ping = await send('ping');
  assert.match(ping.headers.get('content-type'), /charset=utf-8/i);
  assert.deepEqual((await ping.json()).result, {});
  const list = (await (await send('tools/list')).json()).result.tools;
  assert.equal(list.length, 4);
  for (const tool of list) assert.doesNotMatch(tool.description, /placeholder|todo/i);
  const result = (await (await send('tools/call', { name: 'get_salmo_sample_signals', arguments: {} })).json()).result;
  assert.doesNotMatch(JSON.stringify(result), /sharp_open_odds|sharp_close_odds/);
  const sample = result.structuredContent;
  assert.equal(sample.records.length, 1);
  assert.equal('sharp_open_odds' in sample.records[0], false);
  assert.equal('sharp_close_odds' in sample.records[0], false);
  assert.doesNotMatch(JSON.stringify(result.content), /sharp_open_odds|sharp_close_odds/);
  assert.doesNotMatch(JSON.stringify(result.structuredContent), /sharp_open_odds|sharp_close_odds/);
  const bad = await route.POST(new Request('http://localhost/api/mcp', { method: 'POST', headers: { 'x-forwarded-for': 'error-test' }, body: '{' }));
  assert.equal((await bad.json()).error.code, -32700);
  assert.match(bad.headers.get('content-type'), /charset=utf-8/i);
  overrides['@/lib/mcp/publicRest'] = load('src/lib/mcp/publicRest');
  const leagueRoute = load('src/app/api/v1/leagues/route');
  const leagues = leagueRoute.GET(new Request('http://localhost/api/v1/leagues'));
  assert.match(leagues.headers.get('content-type'), /charset=utf-8/i);
  let limited;
  for (let i = 0; i < 61; i++) limited = leagueRoute.GET(new Request('http://localhost/api/v1/leagues'));
  assert.equal(limited.status, 429);
  assert.match(limited.headers.get('content-type'), /charset=utf-8/i);
  let mcpLimited;
  for (let i = 0; i < 61; i++) mcpLimited = await send('ping');
  assert.equal(mcpLimited.status, 429);
  assert.match(mcpLimited.headers.get('content-type'), /charset=utf-8/i);
});
test('discovery assets and manifest', () => {
  const full = fs.readFileSync(path.join(root, 'public/llms-full.txt'), 'utf8');
  for (const term of ['Dixon-Coles', 'Elo', 'Brier', 'PIN', 'BFE', 'SHA-256', '/api/v1/proof', '/api/v1/leagues', '/api/v1/overview', '/openapi.json', '/api/mcp']) assert.ok(full.includes(term), term);
  const manifest = JSON.parse(fs.readFileSync(path.join(root, 'mcp-registry/server.json'), 'utf8'));
  assert.equal(manifest.remotes[0].type, 'streamable-http');
  assert.equal(manifest.remotes[0].url, 'https://salmo.dev/api/mcp');
  assert.match(manifest.description, /DRAFT_SCHEMA_UNVERIFIED_OFFLINE/);
  assert.equal('$schema' in manifest, false);
});

test('executes sitemap offline without duplicate URLs or excluded leagues', async () => {
  const mock = {
    '@/data/blogPosts': { BLOG_POSTS: [], isBlogPostPublished: () => false, getBlogPostPublishTimestamp: () => 0 },
    '@/i18n/locales': { APP_LOCALES: ['en', 'id'] },
    '@/lib/content/blogPosts': { LAUNCH_BLOG_POSTS: [] },
    '@/lib/guides/quantGuides': { QUANT_GUIDES: [] },
    '@/lib/leagues/leagueCatalog': { PUBLIC_PUBLISHED_LEAGUES: [{ code: 'E0', slug: 'england', policyTier: 'GO', group: 'POPULAR' }] },
    '@/lib/ledger/ledgerQueries': { listPublishedPickSlugs: async () => [] },
    '@/lib/ledger/fairPriceQueries': { getActiveFairPriceSlugsForSitemap: async () => [] },
    '@/lib/seo/metadata': { SITE_ORIGIN: 'https://salmo.dev', buildHreflangMap: () => ({}) },
  };
  const saved = { ...overrides };
  try {
    Object.assign(overrides, mock);
    const entries = await load('src/app/sitemap').default();
    const urls = entries.map(entry => entry.url);
    assert.equal(urls.filter(url => url === 'https://salmo.dev/en/mcp').length, 1);
    assert.equal(new Set(urls).size, urls.length);
    assert.doesNotMatch(JSON.stringify(entries), /\b(?:SC0|G1)\b|scottish-premiership|super-league-greece/i);
  } finally {
    for (const key of Object.keys(overrides)) delete overrides[key];
    Object.assign(overrides, saved);
  }
});

test('explicit 405 handlers on /api/mcp return Allow and UTF-8 charset', async () => {
  const route = load('src/app/api/mcp/route');
  for (const method of ['PUT', 'PATCH', 'DELETE']) {
    const res = route[method]();
    assert.equal(res.status, 405, method);
    assert.equal(res.headers.get('allow'), 'GET, POST, OPTIONS', method);
    assert.equal(res.headers.get('cache-control'), 'no-store', method);
    assert.match(res.headers.get('content-type') || '', /application\/json;\s*charset=utf-8/i, method);
    assert.deepEqual(await res.json(), { error: 'Method Not Allowed' }, method);
  }
});

test('leagues error responses retain UTF-8 charset', async () => {
  const old = overrides['@/lib/mcp/salmoMcp'];
  overrides['@/lib/mcp/salmoMcp'] = { publicLeagueCatalog() { throw new Error('failure'); } };
  try {
    const route = load('src/app/api/v1/leagues/route');
    const response = route.GET(new Request('http://localhost/api/v1/leagues', { headers: { 'x-forwarded-for': 'failure-test' } }));
    assert.equal(response.status, 503);
    assert.match(response.headers.get('content-type'), /charset=utf-8/i);
  } finally {
    if (old) overrides['@/lib/mcp/salmoMcp'] = old; else delete overrides['@/lib/mcp/salmoMcp'];
  }
});
