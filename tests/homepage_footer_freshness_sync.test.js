'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const ROOT = path.resolve(__dirname, '..');

function loadTsModule(relPath) {
  const fullPath = path.join(ROOT, relPath);
  const src = fs.readFileSync(fullPath, 'utf8');
  const transpiled = ts.transpileModule(src, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
    fileName: fullPath,
  }).outputText;

  const mod = { exports: {} };
  const localRequire = (specifier) => {
    if (specifier.startsWith('@/')) {
      const target = specifier.replace(/^@\//, 'src/');
      if (fs.existsSync(path.join(ROOT, target + '.ts'))) {
        return loadTsModule(target + '.ts');
      }
      if (fs.existsSync(path.join(ROOT, target))) {
        return loadTsModule(target);
      }
    }
    if (specifier.startsWith('.')) {
      const base = path.relative(ROOT, path.resolve(path.dirname(fullPath), specifier));
      if (fs.existsSync(path.join(ROOT, base + '.ts'))) {
        return loadTsModule(base + '.ts');
      }
    }
    return require(specifier);
  };
  const fn = new Function('require', 'module', 'exports', transpiled);
  fn(localRequire, mod, mod.exports);
  return mod.exports;
}

test('Single source of truth: leagueCatalog separates 6 Core GO, 2 Public Pilots (E2, E3), and 2 Shadow leagues with zero B1/SP1/F1 active', () => {
  const catalog = loadTsModule('src/lib/leagues/leagueCatalog.ts');

  assert.equal(catalog.ACTIVE_10_LEAGUES.length, 10);
  assert.deepEqual(
    catalog.CORE_GO_LEAGUES.map((l) => l.code),
    ['I1', 'T1', 'E1', 'I2', 'E0', 'D1']
  );
  assert.deepEqual(
    catalog.PUBLIC_PILOT_LEAGUES.map((l) => l.code),
    ['E2', 'E3']
  );
  assert.deepEqual(
    catalog.PUBLIC_PUBLISHED_LEAGUES.map((l) => l.code),
    ['I1', 'T1', 'E1', 'I2', 'E2', 'E0', 'D1', 'E3']
  );
  assert.deepEqual(
    catalog.SHADOW_OBSERVATION_LEAGUES.map((l) => l.code),
    ['SC0', 'G1']
  );

  const activeSet = new Set(catalog.ACTIVE_10_LEAGUES.map((l) => l.code));
  for (const retired of ['B1', 'SP1', 'F1', 'P1']) {
    assert.equal(activeSet.has(retired), false, `${retired} must not be in ACTIVE_10_LEAGUES`);
    assert.equal(catalog.findLeagueBySlugOrCode(retired)?.policyTier, 'ARCHIVED');
  }
});

test('Homepage and Footer sync from leagueCatalog with honest Pilot and Shadow badges and zero hardcoded retired leagues', () => {
  const homeSrc = fs.readFileSync(path.join(ROOT, 'src/app/[locale]/page.tsx'), 'utf8');
  const shellSrc = fs.readFileSync(path.join(ROOT, 'src/components/editorial/EditorialShell.tsx'), 'utf8');
  const sitemapSrc = fs.readFileSync(path.join(ROOT, 'src/app/sitemap.ts'), 'utf8');

  // Homepage must use catalog single source of truth & label Pilot + Shadow transparently
  assert.match(homeSrc, /PUBLIC_PUBLISHED_LEAGUES/);
  assert.match(homeSrc, /SHADOW_OBSERVATION_LEAGUES/);
  assert.match(homeSrc, /pilotTrackRecordLabel\(locale\)/);
  assert.match(homeSrc, /Shadow · Private Observation/);
  assert.doesNotMatch(homeSrc, /La Liga|Ligue 1|Belgian Pro League/);

  // Footer & Mobile Drawer must use catalog single source of truth & label Pilot + Shadow
  assert.match(shellSrc, /PUBLIC_PUBLISHED_LEAGUES/);
  assert.match(shellSrc, /SHADOW_OBSERVATION_LEAGUES/);
  assert.match(shellSrc, /data-testid="footer-active-leagues"/);
  assert.match(shellSrc, /pilotTrackRecordLabel\(locale\)/);
  assert.match(shellSrc, /Shadow · Private Observation/);
  assert.doesNotMatch(shellSrc, /La Liga|Ligue 1|Belgian Pro League/);

  // Sitemap uses PUBLIC_PUBLISHED_LEAGUES (excluding shadow leagues)
  assert.match(sitemapSrc, /PUBLIC_PUBLISHED_LEAGUES/);
});

test('Homepage live freshness: force-dynamic SSR, <= 60s server/HTTP cache, latestSealedAtUtc helper, and Soft-Gate no-store safety', () => {
  const homeSrc = fs.readFileSync(path.join(ROOT, 'src/app/[locale]/page.tsx'), 'utf8');
  const queriesSrc = fs.readFileSync(path.join(ROOT, 'src/lib/ledger/ledgerQueries.ts'), 'utf8');
  const openAccess = loadTsModule('src/lib/ledger/openAccess.ts');

  // 1. Live SSR from Supabase (never static at build time) + Latest Sealed Update indicator
  assert.match(homeSrc, /export const dynamic = ['"]force-dynamic['"]/);
  assert.match(homeSrc, /data-testid="latest-sealed-update"/);
  assert.match(homeSrc, /Latest Sealed Update:/);

  // 2. Next.js server cache TTL <= 60s (30s)
  const ttlMatch = queriesSrc.match(/export const PUBLIC_UPCOMING_REVALIDATE_SECONDS\s*=\s*(\d+)/);
  assert.ok(ttlMatch, 'Expected PUBLIC_UPCOMING_REVALIDATE_SECONDS constant');
  const revalidateSec = Number(ttlMatch[1]);
  assert.ok(revalidateSec > 0 && revalidateSec <= 60, `Revalidate TTL ${revalidateSec}s must be <= 60s`);

  // 3. HTTP Cache-Control safety: public 60s/300s when open access, private no-store when soft-gated or authenticated
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({
      method: 'GET',
      pathname: '/en',
      hasAuthCookie: false,
      env: { PUBLIC_OPEN_ACCESS: 'true' },
    }),
    'public, s-maxage=60, stale-while-revalidate=300'
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({
      method: 'GET',
      pathname: '/en/picks',
      hasAuthCookie: false,
      env: { PUBLIC_OPEN_ACCESS: 'true' },
    }),
    'public, s-maxage=60, stale-while-revalidate=300'
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({
      method: 'GET',
      pathname: '/en/picks',
      hasAuthCookie: false,
      env: { PUBLIC_OPEN_ACCESS: 'false' },
    }),
    null,
    'Soft-Gate mode MUST NOT emit public cache header for /picks'
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({
      method: 'GET',
      pathname: '/en',
      hasAuthCookie: true,
      env: { PUBLIC_OPEN_ACCESS: 'true' },
    }),
    null,
    'Authenticated users MUST always get private, no-store'
  );

  // 4. getLatestSealedTimestamp returns freshest sealed_at across upcoming (I2/E2) & settled picks
  const safeSrc = fs.readFileSync(path.join(ROOT, 'src/lib/ledger/safeLedgerData.ts'), 'utf8');
  assert.match(safeSrc, /export function getLatestSealedTimestamp/);
  const fnMatch = safeSrc.match(/export function getLatestSealedTimestamp[\s\S]*?\n\}/);
  assert.ok(fnMatch);
  const transpiled = ts.transpileModule(fnMatch[0], {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const mod = { exports: {} };
  new Function('exports', transpiled)(mod.exports);
  const { getLatestSealedTimestamp } = mod.exports;

  assert.equal(getLatestSealedTimestamp([], []), null);
  assert.equal(
    getLatestSealedTimestamp(
      [
        { sealed_at: '2026-12-06T09:15:00.000Z' },
        { sealed_at: '2026-12-06T13:02:11.000Z' },
      ],
      [{ sealed_at: '2026-12-05T18:00:00.000Z' }]
    ),
    '2026-12-06T13:02:11.000Z'
  );
});
