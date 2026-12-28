const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');
const root = path.resolve(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const codes = ['D1', 'E0', 'E1', 'E2', 'E3', 'I1', 'I2', 'T1'];
const forbidden = /best_odds|best_bookmaker|sharp_open_odds|sharp_close_odds|bookmaker_offers|SC0|G1|Shinerva|secret|@example/i;
const polluted = { best_odds: 2.2, best_bookmaker: 'secret', sharp_open_odds: 1.8, sharp_close_odds: 1.9, bookmaker_offers: [], email: 'private@example.org' };
const benchmark = { matched_count: 8, settled_count: 10, mean_clv_pct: 1.2, ci_95: [-0.5, 2.9], ...polluted };
const inputProof = { ...polluted, generated_at_utc: '2026-12-28T00:00:00Z', live_forward_ledger: {
  settled_bets: 10, pending_sealed_bets: 2, primary_pinnacle_clv: benchmark,
  secondary_bfe_clv: { ...benchmark, mean_clv_pct: 0.7 }, sharp_clv_coverage: { covered_count: 9, settled_count: 10, blended: true, ...polluted },
}, latest_sealed_hashes: [{ league_code: 'SC0', settlement_status: 'PENDING', ...polluted }] };
function loader(extra = {}) {
  const cache = new Map();
  const overrides = {
    '@/app/api/public/proof/route': { GET: async () => Response.json(inputProof) },
    '@/lib/b2b/signals': { SETTLED: ['WIN', 'LOSS'], getB2BProof: async () => ({ metrics: { brier: 0.2, brierN: 10 }, sample: { records: [] } }) },
    '@/lib/ledger/ledgerQueries': { summary: async () => ({ byMarket: [{ market: 'ML', total_settled_bets: 10, mean_clv_pct: 1.2, ...polluted }, { market: 'SC0', ...polluted }] }) },
    ...extra,
  };
  function load(file) {
    const abs = path.join(root, file + '.ts');
    if (cache.has(abs)) return cache.get(abs).exports;
    const mod = { exports: {} }; cache.set(abs, mod);
    const req = id => overrides[id] || (id.startsWith('@/') ? load('src/' + id.slice(2)) : Module.createRequire(abs)(id));
    const js = ts.transpileModule(fs.readFileSync(abs, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
    new Function('require', 'module', 'exports', js)(req, mod, mod.exports);
    return mod.exports;
  }
  return load;
}
const spec = JSON.parse(read('public/openapi.json'));
function validate(value, schema) {
  if (schema.$ref) return validate(value, spec.components.schemas[schema.$ref.split('/').pop()]);
  if (Object.hasOwn(schema, 'const')) assert.deepEqual(value, schema.const);
  if (schema.enum) assert.ok(schema.enum.includes(value));
  if (value === null) { assert.ok([schema.type].flat().includes('null')); return; }
  if (schema.type) assert.ok([schema.type].flat().includes(Array.isArray(value) ? 'array' : Number.isInteger(value) ? 'integer' : typeof value) || (typeof value === 'number' && [schema.type].flat().includes('number')));
  if (Array.isArray(value)) {
    if (schema.minItems) assert.ok(value.length >= schema.minItems);
    if (schema.maxItems) assert.ok(value.length <= schema.maxItems);
    value.forEach(v => validate(v, schema.items));
  } else if (value && typeof value === 'object') {
    for (const key of schema.required || []) assert.ok(Object.hasOwn(value, key), key);
    for (const [key, item] of Object.entries(value)) {
      if (schema.additionalProperties === false) assert.ok(Object.hasOwn(schema.properties, key), key);
      if (schema.properties?.[key]) validate(item, schema.properties[key]);
    }
  }
  if (schema.minimum !== undefined) assert.ok(value >= schema.minimum);
  if (schema.maximum !== undefined) assert.ok(value <= schema.maximum);
  if (schema.format === 'date-time') assert.ok(Number.isFinite(Date.parse(value)));
  if (schema.format === 'uri') assert.ok(new URL(value));
}

test('OpenAPI 3.1: exactly three clean read-only paths and schema-valid examples', () => {
  assert.equal(spec.openapi, '3.1.0');
  assert.deepEqual(Object.keys(spec.paths).sort(), ['/api/v1/leagues', '/api/v1/overview', '/api/v1/proof']);
  assert.doesNotMatch(JSON.stringify(spec), forbidden);
  for (const item of Object.values(spec.paths)) {
    assert.deepEqual(Object.keys(item), ['get']);
    const media = item.get.responses['200'].content['application/json'];
    validate(media.example, media.schema);
  }
});

test('REST handlers: safe derived contracts, CORS, cache, exact catalog and unblended CLV', async () => {
  const load = loader();
  for (const [endpoint, schema] of [['proof', 'Proof'], ['leagues', 'Leagues'], ['overview', 'Overview']]) {
    const route = load(`src/app/api/v1/${endpoint}/route`);
    const response = await route.GET();
    assert.equal(response.status, 200);
    assert.equal(response.headers.get('access-control-allow-origin'), '*');
    assert.equal(response.headers.get('access-control-allow-methods'), 'GET, OPTIONS');
    assert.match(response.headers.get('content-type'), /application\/json/);
    assert.match(response.headers.get('cache-control'), new RegExp(`s-maxage=${endpoint === 'proof' ? 60 : 300}`));
    assert.equal(route.OPTIONS().status, 204);
    const data = await response.json();
    assert.doesNotMatch(JSON.stringify(data), forbidden);
    validate(data, spec.components.schemas[schema]);
    if (endpoint === 'proof') {
      assert.equal(data.sharp_clv_coverage.blended, false);
      assert.equal(data.primary_pinnacle_clv.mean_clv_pct, 1.2);
      assert.equal(data.secondary_bfe_clv.mean_clv_pct, 0.7);
      assert.equal(data.pending_picks, 2);
      assert.equal(data.market_breakdown.length, 1);
    }
    if (endpoint === 'leagues') {
      assert.deepEqual(data.leagues.map(l => l.code).sort(), codes);
      assert.equal(data.leagues.filter(l => l.tier === 'GO').length, 6);
      assert.equal(data.leagues.filter(l => l.tier === 'PILOT' && l.badge === 'Pilot · Building Track Record').length, 2);
    }
  }
});

test('Proof unavailable fails closed, unknown metrics remain null', async () => {
  const failed = loader({ '@/app/api/public/proof/route': { GET: async () => new Response(null, { status: 503 }) } });
  const res = await failed('src/app/api/v1/proof/route').GET();
  assert.equal(res.status, 503); assert.equal(res.headers.get('cache-control'), 'no-store');
  const p = loader()('src/lib/mcp/salmoMcp').projectProof({});
  assert.equal(p.primary_pinnacle_clv.mean_clv_pct, null);
  assert.equal(p.settled_picks, null);
});

test('MCP tools/list has accurate technical descriptions, not generated placeholders', async () => {
  const { POST } = loader()('src/app/api/mcp/route');
  const response = await POST(new Request('https://salmo.dev/api/mcp', { method: 'POST', body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/list' }) }));
  assert.equal(response.status, 200);
  const { result } = await response.json();
  assert.equal(result.tools.length, 4);
  for (const tool of result.tools) {
    assert.notEqual(tool.description, tool.name.replaceAll('_', ' '));
    assert.ok(tool.description.length > 100);
    assert.doesNotMatch(tool.description, /placeholder|betting tips|gambling advice/i);
  }
  assert.match(result.tools[0].description, /8.*unblended.*Pinnacle.*Betfair Exchange.*pre-kickoff SHA-256/);
});

test('OpenAPI middleware bypass executes before locale handling; docs cache is public for anonymous only', async () => {
  const next = { next: () => new Response(null, { status: 200 }), redirect: () => { throw new Error('Unexpected redirect'); } };
  const load = loader({ 'next/server': { NextResponse: next }, './lib/auth/sessionClient': {}, './lib/auth/adminIdentity': {}, './i18n/locales': {}, './lib/ledger/openAccess': {} });
  assert.equal((await load('src/middleware').middleware({ nextUrl: { pathname: '/openapi.json' } })).status, 200);
  const { resolvePublicPageCacheHeader } = loader()('src/lib/ledger/openAccess');
  assert.equal(resolvePublicPageCacheHeader({ method: 'GET', pathname: '/id/api-docs', hasAuthCookie: false }), 'public, s-maxage=300, stale-while-revalidate=600');
  assert.equal(resolvePublicPageCacheHeader({ method: 'GET', pathname: '/id/api-docs', hasAuthCookie: true }), null);
});

test('i18n-parity: all ten complete dictionaries; sitemap, editorial page and discovery links', () => {
  const flatten = (value, prefix = '') => Object.entries(value).flatMap(([k, v]) => v && typeof v === 'object' && !Array.isArray(v) ? flatten(v, `${prefix}${k}.`) : [`${prefix}${k}`]).sort();
  const locales = ['en', 'es', 'pt-br', 'id', 'tr', 'it', 'de', 'fr', 'vi', 'th'];
  const base = JSON.parse(read('src/i18n/messages/en.json'));
  for (const locale of locales) {
    const dict = JSON.parse(read(`src/i18n/messages/${locale}.json`));
    assert.deepEqual(flatten(dict), flatten(base), locale);
    assert.ok(Object.values(dict.apiDocs).every(s => typeof s === 'string' && s.length > 0 && !/\?{3}|\uFFFD/.test(s)));
    if (locale !== 'en') assert.notEqual(dict.apiDocs.title, base.apiDocs.title);
  }
  const page = read('src/app/[locale]/api-docs/page.tsx');
  assert.doesNotMatch(page, /<a\s/);
  assert.match(page, /buildLocalizedMetadata/);
  assert.match(read('src/app/[locale]/layout.tsx'), /EditorialShell/);
  assert.match(read('src/app/sitemap.ts'), /suffix: '\/api-docs'/);
  for (const file of ['public/llms.txt', 'public/.well-known/mcp.json', 'src/app/[locale]/b2b/page.tsx']) {
    assert.match(read(file), /api-docs/); assert.match(read(file), /openapi\.json/);
  }
});
