const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const read = f => fs.readFileSync(path.join(__dirname, '..', f), 'utf8');
function load(f, stubs = {}) {
  const { outputText } = ts.transpileModule(read(f), { compilerOptions: {
    target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX,
  } });
  const m = { exports: {} };
  new Function('exports', 'module', 'require', outputText)(m.exports, m, id => stubs[id] ?? require(id));
  return m.exports;
}

const math = load('src/lib/member/trackerMath.ts');
test('settlement recalculates personal PnL and weighted ROI at the member stake and price', () => {
  const outcomes = ['WIN', 'LOSS', 'HALF_WIN', 'HALF_LOSS', 'PUSH', 'VOID', 'PENDING'];
  const values = [3, -2, 1.5, -1, 0, 0, null];
  assert.deepEqual(outcomes.map(s => math.personalPnl(s, 2.5, 2)), values);
  const stats = math.trackerStats(outcomes.map((s, i) => ({ pick_id: `${i}`, settlement_status: s,
    settled_at: `2026-12-${10 + i}T00:00:00Z`, clv_pct: i === 0 ? 2 : null, pnl_units: values[i], stake_units: 2 })));
  assert.equal(stats.settled_count, 6);
  assert.equal(stats.pending_count, 1);
  assert.equal(stats.net_units, 1.5);
  assert.equal(stats.roi_pct, 15);
  assert.equal(stats.win_rate_pct, 50);
  assert.equal(stats.mean_clv_pct, 2);
  assert.equal(stats.curve.at(-1).units, 1.5);
});

test('anonymous dashboard handler returns 401 no-store; page redirects to localized login', async () => {
  const auth = { currentMember: async () => null };
  const server = load('src/lib/member/memberDashboard.ts', { '@/lib/auth/supabaseServer': auth, './trackerMath': math });
  const api = load('src/app/api/member/dashboard/route.ts', { '@/lib/member/memberDashboard': server });
  const res = await api.GET();
  assert.equal(res.status, 401);
  assert.equal(res.headers.get('cache-control'), 'private, no-store');
  const page = load('src/app/[locale]/dashboard/page.tsx', { '@/lib/auth/supabaseServer': auth,
    '@/i18n/locales': { normalizeLocale: s => s }, '@/lib/member/memberDashboard': server,
    '@/components/editorial/MemberDashboardView': {}, 'next/navigation': { redirect: url => { throw new Error(url); } } });
  await assert.rejects(page.default({ params: Promise.resolve({ locale: 'id' }) }), /\/id\/login\?next=\/id\/dashboard/);
  assert.match(read('src/middleware.ts'), /dashboard`, request\.url\), 307/);
  assert.deepEqual(page.metadata.robots, { index: false, follow: false });
});

test('tracker refuses shadow, retired leagues, tennis and non-public markets', async () => {
  for (const row of [{ league_code: 'SC0' }, { league_code: 'G1' }, { market: 'BTTS' },
    { league_code: 'ATP' }, { confidence_tier: 'SHADOW' }]) {
    assert.equal(math.isTrackableFootballPick({ league_code: 'E0', market: 'ML', confidence_tier: 'STANDARD_VALUE', ...row }), false);
  }
  const filters = [];
  const db = { from(table) { assert.equal(table, 'salmo_picks_ledger'); return query; } };
  const query = { select: () => query, eq: (...args) => { filters.push(args); return query; }, or: () => query,
    in: (...args) => { filters.push(args); return query; }, maybeSingle: async () => ({ data: null, error: null }) };
  const auth = { currentMember: async () => ({ id: 'member' }) };
  const server = load('src/lib/member/memberDashboard.ts', { '@/lib/auth/supabaseServer': auth, './trackerMath': math });
  const api = load('src/app/api/member/tracked-picks/route.ts', { '@/lib/member/memberDashboard': { ...server, memberDb: () => db },
    '@/lib/member/trackerMath': math });
  const res = await api.POST(new Request('https://example.test', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ pick_id: '00000000-0000-0000-0000-000000000001' }) }));
  assert.equal(res.status, 404);
  assert.ok(filters.some(([k, v]) => k === 'league_code' && !v.includes('SC0') && v.length === 8));
  assert.ok(filters.some(([k, v]) => k === 'is_published' && v === true));
});

test('SQL assigns stable SLM codes; locales have matching dashboard copy; soft gate and Tennis stay separate', () => {
  const sql = read('db/migrations/ledger/20261216000022_member_tracker_and_public_seal_chain.sql');
  assert.match(sql, /ORDER BY signup_at, user_id/);
  assert.match(sql, /'SLM-' \|\| lpad\(n::text, greatest\(4, length\(n::text\)\), '0'\)/);
  assert.match(sql, /UNIQUE INDEX IF NOT EXISTS salmo_member_code_unique/);
  assert.doesNotMatch(sql, /(?:ALTER|UPDATE|DELETE FROM)\s+public\.salmo_picks_ledger/i);
  const dictionary = locale => JSON.parse(read(`src/i18n/messages/${locale}.json`)).dashboard;
  const en = dictionary('en');
  for (const locale of ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi']) {
    assert.deepEqual(Object.keys(dictionary(locale)), Object.keys(en));
    assert.deepEqual(Object.keys(dictionary(locale).status), Object.keys(en.status));
  }
  const { softGate } = load('src/lib/ledger/softGate.ts');
  const now = Date.now();
  const sealHash = '0123456789abcdef'.repeat(4);
  const picks = Array.from({ length: 6 }, (_, i) => ({ pick_id: `${i}`, kickoff_utc: new Date(now + 60000).toISOString(),
    settlement_status: 'PENDING', confidence_tier: 'STANDARD_VALUE', selection: 'HOME', seal_hash: sealHash }));
  const gated = softGate(picks, false, now, 2);
  assert.equal(gated.length, 6);
  assert.equal(gated.filter(p => !p.isLocked).length, 2);
  for (const pick of gated.slice(2)) {
    assert.equal(pick.isLocked, true);
    assert.equal(pick.selection, null);
    assert.equal(pick.seal_hash, sealHash.slice(0, 12));
  }
  const partialPicks = [{ ...picks[0], seal_hash: undefined }, { ...picks[1], seal_hash: null }];
  assert.deepEqual(softGate(partialPicks, false, now, 0).map(p => [p.isLocked, p.seal_hash]), [[true, ''], [true, '']]);
  assert.doesNotMatch(read('src/lib/member/memberDashboard.ts'), /salmo_tennis/);
  assert.match(read('src/app/api/public/proof/route.ts'), /latest_chain_seal/);
});