const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const root = path.join(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');

function loadTs(file) {
  const { outputText } = ts.transpileModule(read(file), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  new Function('exports', 'module', 'require', outputText)(mod.exports, mod, require);
  return mod.exports;
}

const openAccess = loadTs('src/lib/ledger/openAccess.ts');
const { softGate } = loadTs('src/lib/ledger/softGate.ts');

test('isPublicOpenAccess defaults to false and enables cleanly with PUBLIC_OPEN_ACCESS=true', () => {
  assert.equal(openAccess.isPublicOpenAccess({}), false);
  assert.equal(openAccess.isPublicOpenAccess({ PUBLIC_OPEN_ACCESS: 'false' }), false);
  assert.equal(openAccess.isPublicOpenAccess({ PUBLIC_OPEN_ACCESS: 'true' }), true);
  assert.equal(openAccess.isPublicOpenAccess({ PUBLIC_OPEN_ACCESS: ' TRUE ' }), true);
  assert.equal(openAccess.isPublicOpenAccess({ NEXT_PUBLIC_PUBLIC_OPEN_ACCESS: 'true' }), true);
});

test('when PUBLIC_OPEN_ACCESS=true, softGate bypass unlocks 100% of upcoming picks without redacting execution fields', () => {
  const now = Date.UTC(2026, 11, 5);
  const picks = Array.from({ length: 10 }, (_, idx) => ({
    pick_id: `pick-${idx}`,
    kickoff_utc: new Date(now + (idx + 1) * 3600_000).toISOString(),
    settlement_status: 'PENDING',
    confidence_tier: idx < 2 ? 'HIGH_CONFIDENCE' : 'STANDARD_VALUE',
    selection: `SEL_${idx}`,
    line: -0.25,
    best_odds: 1.95,
    best_bookmaker: 'Pinnacle',
    seal_hash: 'abcdef1234567890',
    seal_payload: 'canonical',
    offers: [{ bookmaker_key: 'pinnacle', decimal_odds: 1.95 }],
  }));

  const openRows = softGate(picks, openAccess.isPublicOpenAccess({ PUBLIC_OPEN_ACCESS: 'true' }), now);
  assert.equal(openRows.length, 10);
  assert.ok(openRows.every((p) => !p.isLocked && p.best_bookmaker === 'Pinnacle' && p.selection.startsWith('SEL_')));

  // Default gated mode remains intact when flag is off
  const gatedRows = softGate(picks, openAccess.isPublicOpenAccess({ PUBLIC_OPEN_ACCESS: 'false' }), now);
  assert.equal(gatedRows.filter((p) => !p.isLocked).length, 2);
  assert.equal(gatedRows.filter((p) => p.isLocked).length, 8);
});

test('resolvePublicPageCacheHeader emits public 60s/300s SWR only for anonymous read-only public routes', () => {
  const envOpen = { PUBLIC_OPEN_ACCESS: 'true' };
  const envGated = { PUBLIC_OPEN_ACCESS: 'false' };

  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/en', hasAuthCookie: false, env: envOpen }),
    'public, s-maxage=60, stale-while-revalidate=300'
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/en/picks', hasAuthCookie: false, env: envOpen }),
    'public, s-maxage=60, stale-while-revalidate=300'
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/id/ledger', hasAuthCookie: false, env: envOpen }),
    'public, s-maxage=60, stale-while-revalidate=300'
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/en/match/arsenal-vs-chelsea-12345678', hasAuthCookie: false, env: envOpen }),
    'public, s-maxage=60, stale-while-revalidate=300'
  );

  // Authenticated visitors, POST requests, login, and admin routes are NEVER publicly cached
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/en/picks', hasAuthCookie: true, env: envOpen }),
    null
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'POST', pathname: '/en/picks', hasAuthCookie: false, env: envOpen }),
    null
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/en/login', hasAuthCookie: false, env: envOpen }),
    null
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/admin', hasAuthCookie: false, env: envOpen }),
    null
  );

  // When open access is OFF, member-gated /picks and /match/* must not be publicly cached
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/en/picks', hasAuthCookie: false, env: envGated }),
    null
  );
  assert.equal(
    openAccess.resolvePublicPageCacheHeader({ method: 'GET', pathname: '/en/ledger', hasAuthCookie: false, env: envGated }),
    'public, s-maxage=60, stale-while-revalidate=300'
  );
});

test('UI and API routes wire PUBLIC_OPEN_ACCESS cleanly while preserving Magic Link auth for future use', () => {
  const memberAccess = read('src/components/editorial/MemberAccess.tsx');
  assert.match(memberAccess, /openAccess \? \[\] : picks\.filter/);
  assert.match(memberAccess, /UnlockCard/);

  const picksView = read('src/components/editorial/EditorialPicksView.tsx');
  assert.match(picksView, /previewMode && !openAccess && lockedCount > 0/);
  assert.match(picksView, /previewMode && openAccess && remainingPreviewCount > 0/);

  const upcomingApi = read('src/app/api/picks/upcoming/route.ts');
  assert.match(upcomingApi, /isPublicOpenAccess/);
  assert.match(upcomingApi, /PUBLIC_READ_CACHE_CONTROL/);

  const ledgerSummaryApi = read('src/app/api/ledger/summary/route.ts');
  assert.match(ledgerSummaryApi, /PUBLIC_READ_CACHE_CONTROL/);

  const proofApi = read('src/app/api/public/proof/route.ts');
  assert.match(proofApi, /isPublicOpenAccess/);
  assert.match(proofApi, /public, s-maxage=300, stale-while-revalidate=600/);

  // Magic Link auth route remains intact
  assert.ok(fs.existsSync(path.join(root, 'src/app/api/auth/magic-link/route.ts')));
  assert.ok(fs.existsSync(path.join(root, 'src/app/[locale]/login/page.tsx')));
});
