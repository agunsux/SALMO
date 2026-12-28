const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');

const root = path.resolve(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
const excludedEntity = ['shin', 'erva'].join('');
const forbidden = new RegExp(`best_odds|best_bookmaker|sharp_open_odds|sharp_close_odds|bookmaker_offers|SC0|G1|${excludedEntity}|hello\\.${excludedEntity}|secret|@example`, 'i');

const baseBenchmark = {
  matched_count: 30,
  settled_count: 60,
  mean_clv_pct: 2.1,
  median_clv_pct: 1.9,
  beat_close_pct: 58.3,
  std_error_pct: 0.7,
  ci_95: [0.7, 3.5],
  best_odds: 2.2,
  best_bookmaker: 'secret',
  sharp_open_odds: 1.8,
  sharp_close_odds: 1.9,
  bookmaker_offers: [],
};

function makeLoader(extra = {}) {
  const cache = new Map();
  const overrides = {
    '@/app/api/public/proof/route': {
      GET: async () => Response.json({
        generated_at_utc: '2026-12-28T12:00:00Z',
        live_forward_ledger: {
          settled_bets: 60,
          pending_sealed_bets: 4,
          primary_pinnacle_clv: baseBenchmark,
          secondary_bfe_clv: { ...baseBenchmark, matched_count: 24, mean_clv_pct: 1.5 },
          sharp_clv_coverage: {
            covered_count: 54,
            settled_count: 60,
            coverage_pct: 90,
            pin_only_count: 30,
            bfe_only_count: 24,
            overlap_count: 0,
            unmatched_count: 6,
            blended: true,
          },
        },
        latest_sealed_hashes: [{ league_code: 'SC0', settlement_status: 'PENDING', best_odds: 2.0 }],
      }),
    },
    '@/lib/b2b/signals': {
      SETTLED: ['WIN', 'LOSS'],
      getB2BProof: async () => ({ metrics: { brier: 0.21, brierN: 58 }, sample: { records: [] } }),
      b2bDb: () => { throw new Error('Should not query DB when B2B_API_ENABLED is false'); },
      sha256: () => 'deadbeef',
    },
    '@/lib/ledger/ledgerQueries': {
      summary: async () => ({
        byMarket: [
          { market: 'ML', total_settled_bets: 52, mean_clv_pct: 2.0, best_odds: 2.1 },
          { market: 'AH', total_settled_bets: 8, mean_clv_pct: 1.4, sharp_close_odds: 1.9 },
        ],
      }),
    },
    ...extra,
  };

  function load(file) {
    const abs = path.join(root, `${file}.ts`);
    if (cache.has(abs)) return cache.get(abs).exports;
    const mod = { exports: {} };
    cache.set(abs, mod);
    const req = (id) =>
      overrides[id] || (id.startsWith('@/') ? load(`src/${id.slice(2)}`) : Module.createRequire(abs)(id));
    const js = ts.transpileModule(fs.readFileSync(abs, 'utf8'), {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
    }).outputText;
    new Function('require', 'module', 'exports', js)(req, mod, mod.exports);
    return mod.exports;
  }

  return load;
}

const spec = JSON.parse(read('public/openapi.json'));

test('Stage A contracts: schema_version, UTC freshness, coverage_ratio, league counts, market_status, zero raw odds', async () => {
  const load = makeLoader();
  const rest = load('src/lib/mcp/publicRest');
  rest.resetPublicRateLimitForTests();

  const proofRes = await load('src/app/api/v1/proof/route').GET(
    new Request('https://salmo.dev/api/v1/proof', { headers: { 'cf-connecting-ip': '203.0.113.10' } }),
  );
  assert.equal(proofRes.status, 200);
  assert.equal(proofRes.headers.get('x-ratelimit-limit'), '60');
  assert.equal(proofRes.headers.get('x-ratelimit-remaining'), '59');
  assert.match(proofRes.headers.get('cache-control'), /s-maxage=60/);
  const proof = await proofRes.json();
  assert.doesNotMatch(JSON.stringify(proof), forbidden);
  assert.equal(proof.schema_version, '1.0');
  assert.ok(Number.isFinite(Date.parse(proof.generated_at_utc)));
  assert.ok(proof.freshness_note.length > 10);
  assert.equal(proof.sharp_clv_coverage.blended, false);
  assert.equal(proof.primary_pinnacle_clv.blended, false);
  assert.equal(proof.secondary_bfe_clv.blended, false);
  assert.equal(proof.primary_pinnacle_clv.coverage_ratio, 0.5);
  assert.equal(proof.secondary_bfe_clv.coverage_ratio, 0.4);

  const leaguesRes = await load('src/app/api/v1/leagues/route').GET(
    new Request('https://salmo.dev/api/v1/leagues', { headers: { 'cf-connecting-ip': '203.0.113.10' } }),
  );
  assert.equal(leaguesRes.status, 200);
  assert.match(leaguesRes.headers.get('cache-control'), /s-maxage=300/);
  const leagues = await leaguesRes.json();
  assert.doesNotMatch(JSON.stringify(leagues), forbidden);
  assert.equal(leagues.schema_version, '1.0');
  assert.equal(leagues.registered_leagues_count, 10);
  assert.equal(leagues.public_leagues_count, 8);
  assert.equal(leagues.shadow_leagues_count, 2);
  assert.deepEqual(leagues.market_status, {
    moneyline_1x2: 'active',
    asian_handicap: 'active_gated',
    over_under_2_5: 'disabled_legacy',
    btts: 'shadow_only',
  });

  const overviewRes = await load('src/app/api/v1/overview/route').GET(
    new Request('https://salmo.dev/api/v1/overview', { headers: { 'cf-connecting-ip': '203.0.113.10' } }),
  );
  assert.equal(overviewRes.status, 200);
  const overview = await overviewRes.json();
  assert.doesNotMatch(JSON.stringify(overview), forbidden);
  assert.equal(overview.schema_version, '1.0');
  assert.equal(overview.validation_gate, '150-200 settled picks');
  assert.ok(Number.isFinite(Date.parse(overview.generated_at_utc)));
  assert.ok(overview.freshness_note.length > 10);

  // Zero-settled denominator returns null coverage_ratio (never NaN or Infinity)
  const emptyProof = load('src/lib/mcp/salmoMcp').projectProof({
    live_forward_ledger: {
      primary_pinnacle_clv: { matched_count: 0, settled_count: 0 },
    },
  });
  assert.equal(emptyProof.primary_pinnacle_clv.coverage_ratio, null);

  rest.resetPublicRateLimitForTests();
});

test('Rate limiter enforces 60 req/min/IP with 429 + Retry-After and isolates CF-Connecting-IP / XFF', async () => {
  const load = makeLoader();
  const rest = load('src/lib/mcp/publicRest');
  const overviewRoute = load('src/app/api/v1/overview/route');
  rest.resetPublicRateLimitForTests();

  const ipAReq = () => new Request('https://salmo.dev/api/v1/overview', {
    headers: { 'cf-connecting-ip': '198.51.100.1', 'x-forwarded-for': '127.0.0.1' },
  });
  const ipBReq = () => new Request('https://salmo.dev/api/v1/overview', {
    headers: { 'x-forwarded-for': '198.51.100.2, 10.0.0.1' },
  });

  for (let i = 0; i < 60; i++) {
    const res = overviewRoute.GET(ipAReq());
    assert.equal(res.status, 200);
  }
  const blocked = overviewRoute.GET(ipAReq());
  assert.equal(blocked.status, 429);
  assert.equal(blocked.headers.get('cache-control'), 'no-store');
  assert.equal(blocked.headers.get('x-ratelimit-remaining'), '0');
  const retryAfter = Number(blocked.headers.get('retry-after'));
  assert.ok(Number.isInteger(retryAfter) && retryAfter >= 1 && retryAfter <= 60);
  const body = await blocked.json();
  assert.equal(body.code, 'RATE_LIMITED');
  assert.equal(body.retry_after_seconds, retryAfter);

  // Distinct IP via X-Forwarded-For first hop must remain unaffected
  const other = overviewRoute.GET(ipBReq());
  assert.equal(other.status, 200);
  assert.equal(other.headers.get('x-ratelimit-remaining'), '59');

  rest.resetPublicRateLimitForTests();
});

test('GET /api/v1/signals remains locked HTTP 503 with private, no-store', async () => {
  const prev = process.env.B2B_API_ENABLED;
  delete process.env.B2B_API_ENABLED;
  try {
    const route = makeLoader()('src/app/api/v1/signals/route');
    const res = await route.GET(new Request('https://salmo.dev/api/v1/signals'));
    assert.equal(res.status, 503);
    assert.equal(res.headers.get('cache-control'), 'private, no-store');
  } finally {
    if (prev === undefined) delete process.env.B2B_API_ENABLED;
    else process.env.B2B_API_ENABLED = prev;
  }
});

test('OpenAPI 3.1 documents 429 response, Retry-After, MCP/503 notes, and zero hardcoded live stats', () => {
  const raw = read('public/openapi.json');
  assert.equal(spec.openapi, '3.1.0');
  assert.deepEqual(Object.keys(spec.paths).sort(), ['/api/v1/leagues', '/api/v1/overview', '/api/v1/proof']);
  assert.doesNotMatch(raw, forbidden);
  assert.doesNotMatch(raw, /13,446|2,061|\+6\.63%|3\.6015|3\.4414/);
  assert.match(spec.info.description, /POST \/api\/mcp/);
  assert.match(spec.info.description, /503/);
  assert.match(spec.info.description, /429/);
  assert.ok(spec.components.responses.TooManyRequests.headers['Retry-After']);
  for (const p of Object.values(spec.paths)) {
    assert.equal(p.get.responses['429'].$ref, '#/components/responses/TooManyRequests');
  }
});

test('Discovery bypass covers all public endpoints and sitemap excludes gated/shadow paths', async () => {
  const next = { next: () => new Response(null, { status: 200 }), redirect: () => { throw new Error('Unexpected redirect'); } };
  const load = makeLoader({
    'next/server': { NextResponse: next },
    './lib/auth/sessionClient': {},
    './lib/auth/adminIdentity': {},
    './i18n/locales': {},
    './lib/ledger/openAccess': {},
  });
  const mw = load('src/middleware').middleware;
  for (const pathname of ['/openapi.json', '/llms.txt', '/.well-known/mcp.json', '/api/v1/proof', '/api/v1/leagues', '/api/v1/overview', '/api/mcp']) {
    const res = await mw({ nextUrl: { pathname } });
    assert.equal(res.status, 200, pathname);
  }
  const sitemapSrc = read('src/app/sitemap.ts');
  assert.doesNotMatch(sitemapSrc, /api\/v1\/signals|\/admin/);
});

test('Copy consistency across 10 locales, llms.txt, quantGuides, and Phase 11L badge preserved', () => {
  const locales = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];
  for (const loc of locales) {
    const raw = read(`src/i18n/messages/${loc}.json`);
    assert.doesNotMatch(raw, new RegExp(`13[.,\\s]446|2[.,\\s]061|\\+6[.,]63%|${excludedEntity}|hello\\.${excludedEntity}`, 'i'), loc);
    const dict = JSON.parse(raw);
    assert.ok(dict.picks.latestPickBadge && dict.picks.latestPickBadge.length > 0, `${loc}: missing latestPickBadge`);
    assert.ok(dict.apiDocs.limitationsTitle && dict.apiDocs.limitations && dict.apiDocs.disclaimer, `${loc}: missing apiDocs limitation/disclaimer`);
    assert.match(dict.apiDocs.transport, /429/);
    assert.match(dict.apiDocs.transport, /Retry-After/);
  }
  const llms = read('public/llms.txt');
  assert.doesNotMatch(llms, new RegExp(`${excludedEntity}|hello\\.${excludedEntity}|13,446|2,061|\\+6\\.63%`, 'i'));
  assert.match(llms, /schema_version 1\.0/);
  assert.match(llms, /60 requests\/minute/);
  assert.doesNotMatch(read('src/lib/guides/quantGuides.ts'), /2[.,]061|13[.,]446/);
});
