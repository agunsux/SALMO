const { test } = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');
const { NextRequest } = require('next/server');

const root = path.resolve(__dirname, '..');
function loader(overrides = {}) {
  const cache = new Map();
  function load(file) {
    const abs = path.resolve(root, file.endsWith('.ts') ? file : `${file}.ts`);
    if (cache.has(abs)) return cache.get(abs).exports;
    const m = { exports: {} };
    cache.set(abs, m);
    const localRequire = Module.createRequire(abs);
    const req = (id) => Object.hasOwn(overrides, id) ? overrides[id] :
      id.startsWith('@/') ? load(`src/${id.slice(2)}`) : id.startsWith('.') ? load(path.resolve(path.dirname(abs), id)) : localRequire(id);
    const { outputText } = ts.transpileModule(readFileSync(abs, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } });
    new Function('require', 'module', 'exports', outputText)(req, m, m.exports);
    return m.exports;
  }
  return load;
}

test('sample GET exposes only the three latest active public settled rows and unchanged hashes', async () => {
  const calls = [];
  const payload = 'untouched|raw|canonical|payload';
  const digest = require('node:crypto').createHash('sha256').update(payload).digest('hex');
  const row = { pick_id: 'win', is_published: true, confidence_tier: 'HIGH_CONFIDENCE', status: 'ACTIVE', settlement_status: 'WIN', settled_at: '2026-12-10', model_version: 'dc-v1', league_code: 'E0', home_team: 'A', away_team: 'B', market: 'AH', line: -0.25, selection: 'HOME', model_prob: 0.75, sharp_fair_odds: 2, closing_sharp_prob: 0.6, ev_pct: 5, clv_pct: 3, pnl_units: 1, sealed_at: '2026-12-09', seal_hash: digest, seal_payload: payload, client_email: 'hidden@example.org' };
  const rows = [{ ...row, confidence_tier: 'SHADOW' }, { ...row, status: 'SHADOW' }, { ...row, settlement_status: 'PENDING' }, { ...row, is_published: false }, row, { ...row, market: 'OU' }, { ...row, market: 'BTTS' }, { ...row, market: 'ML' }];
  const query = new Proxy({}, { get: (_, method) => (...args) => { calls.push([method, ...args]); return method === 'range' ? Promise.resolve({ data: rows }) : query; } });
  const load = loader({ 'next/cache': { unstable_cache: (fn) => fn }, '@supabase/supabase-js': { createClient: () => ({ from: () => query }) } });
  const prev = { SUPABASE_URL: process.env.SUPABASE_URL, SUPABASE_ANON_KEY: process.env.SUPABASE_ANON_KEY };
  process.env.SUPABASE_URL = 'https://unused.example'; process.env.SUPABASE_ANON_KEY = 'unused';
  try {
    const res = await load('src/app/api/v1/signals/sample/route').GET();
    assert.equal(res.status, 200);
    assert.equal(res.headers.get('cache-control'), 'public, s-maxage=300, stale-while-revalidate=600');
    const body = await res.json();
    assert.deepEqual(Object.keys(body), ['schema_version','model_version','data_status','validation_gate_status','records']);
    assert.equal(body.schema_version, 'v1');
    assert.equal(body.model_version, 'dc-v1');
    assert.equal(body.data_status, 'public_settled_sample');
    assert.deepEqual(body.records.map((p) => p.market_label), ['Asian Handicap','Over/Under','Both Teams to Score']);
    assert.ok(body.records.every((p) => p.sha256_hash === digest && p.result === 'WIN' && !p.seal_payload && !p.client_email));
    assert.ok(calls.some(([m, k, v]) => m === 'eq' && k === 'is_published' && v === true));
    assert.ok(calls.some(([m, k, v]) => m === 'in' && k === 'settlement_status' && !v.includes('PENDING')));
    assert.deepEqual(load('src/lib/b2b/signals').buildProof(rows).metrics, { settled: 4, meanClv: 3, brier: 0.0625, brierN: 4, netUnits: 4, validSeals: 4 });
  } finally { for (const [k, v] of Object.entries(prev)) v === undefined ? delete process.env[k] : process.env[k] = v; }
});

test('production signals fails closed; invalid keys are hashed and rejected', async () => {
  const filters = [];
  const query = { select: () => query, eq: (...args) => (filters.push(args), query), or: (filter) => (filters.push(filter), query), maybeSingle: async () => ({ data: null }) };
  const sha256 = (key) => require('node:crypto').createHash('sha256').update(key).digest('hex');
  const { GET } = loader({ '@/lib/b2b/signals': { sha256, b2bDb: () => ({ from: () => query }) } })('src/app/api/v1/signals/route');
  const key = 'dummy-wrong-key';
  const req = new Request('https://salmo.dev/api/v1/signals', { headers: { 'x-salmo-api-key': key } });
  const prev = process.env.B2B_API_ENABLED;
  try {
    delete process.env.B2B_API_ENABLED;
    assert.equal((await GET(req)).status, 503);
    assert.deepEqual(filters, []);
    process.env.B2B_API_ENABLED = 'true';
    assert.equal((await GET(req)).status, 401);
    assert.deepEqual(filters.slice(0, 2), [['key_hash_sha256', sha256(key)], ['is_active', true]]);
    assert.match(filters[2], /expires_at\.is\.null,expires_at\.gt/);
  } finally { prev === undefined ? delete process.env.B2B_API_ENABLED : process.env.B2B_API_ENABLED = prev; }
});

test('inquiry validates email, enums, size and honeypot and limits repeated submissions', async () => {
  const inserts = [];
  const load = loader({ '@/lib/b2b/signals': { b2bDb: () => ({ from: (table) => ({ insert: async (value) => { inserts.push([table, value]); return {}; } }) }) } });
  const { POST } = load('src/app/api/b2b/inquiry/route');
  const base = { email: 'Pilot@example.org', role_type: 'researcher', target_tier: 'entry_150', use_case: 'Read-only research', website: '' };
  const attr = encodeURIComponent(JSON.stringify({ source_group: 'Reddit', utm_source: 'reddit', utm_medium: 'social', utm_campaign: 'pilot' }));
  const send = (patch) => POST(new NextRequest('https://salmo.dev/api/b2b/inquiry', { method: 'POST', headers: { 'Content-Type': 'application/json', 'CF-Connecting-IP': '192.0.2.7', 'CF-IPCountry': 'ID', Cookie: `salmo_attr=${attr}` }, body: JSON.stringify({ ...base, ...patch }) }));
  for (const patch of [{ email: 'bad' }, { role_type: 'bad' }, { target_tier: 'bad' }, { use_case: 'x'.repeat(1001) }, { website: 'bot' }, { use_case: 'x'.repeat(9000) }]) assert.equal((await send(patch)).status, 400);
  assert.equal(inserts.length, 0);
  const res = await send({});
  assert.equal(res.status, 201);
  assert.deepEqual(await res.json(), { ok: true });
  assert.deepEqual(inserts[0], ['salmo_b2b_inquiries', { email: 'pilot@example.org', role_type: 'researcher', target_tier: 'entry_150', name_or_org: null, use_case: 'Read-only research', country_code: 'ID', source_group: 'Reddit', utm_source: 'reddit', utm_medium: 'social', utm_campaign: 'pilot' }]);
  assert.equal((await send({})).status, 201);
  assert.equal((await send({})).status, 429);
  const limit = load('src/lib/b2b/inquiries').makeDailyLimiter(1);
  const headers = new Headers({ 'cf-connecting-ip': '192.0.2.7' });
  assert.equal(limit(headers, new Date('2026-12-10')), true);
  assert.equal(limit(headers, new Date('2026-12-10')), false);
  assert.equal(limit(headers, new Date('2026-12-11')), true);
});

test('all Phase 8C admin methods reject missing sessions and other admin emails before DB access', async () => {
  let session = { state: 'unauthenticated' };
  const load = loader({ '@/lib/auth/adminSession': { getAdminSessionStatus: async () => session }, 'next/cache': { unstable_cache: (fn) => fn } });
  const req = new Request('https://salmo.dev/api/admin');
  const leads = load('src/app/api/admin/b2b-inquiries/route');
  const gates = load('src/app/api/admin/compliance-checklist/route');
  for (const fn of [leads.GET, leads.PATCH, gates.GET, gates.PATCH, load('src/app/api/admin/b2b-inquiries/export/route').GET]) {
    session = { state: 'unauthenticated' };
    assert.equal((await fn(req)).status, 401);
    session = { state: 'authorized', email: 'other-admin@example.org' };
    const res = await fn(req);
    assert.equal(res.status, 403);
    assert.match(res.headers.get('cache-control'), /private, no-store/);
    assert.match(res.headers.get('x-robots-tag'), /noindex/);
  }
  const { csvCell } = load('src/lib/b2b/admin');
  assert.equal(csvCell(' =2+3'), `"' =2+3"`);
});

test('all ten locales have parity on the B2B and pricing copy and sitemap entry', () => {
  const { getB2BCopy } = loader()('src/i18n/b2b');
  const locales = ['en','es','pt-br','id','tr','it','de','fr','vi','th'];
  const expected = Object.keys(getB2BCopy('en'));
  for (const locale of locales) {
    const copy = getB2BCopy(locale);
    assert.deepEqual(Object.keys(copy), expected);
    assert.ok(Object.values(copy).every((v) => typeof v === 'string' && v.trim()));
    assert.match(copy.allocation, /150–200/);
    assert.match(copy.retailTerms, /\$15/);
  }
  assert.match(readFileSync(path.join(root, 'src/app/sitemap.ts'), 'utf8'), /suffix: '\/b2b'/);
});