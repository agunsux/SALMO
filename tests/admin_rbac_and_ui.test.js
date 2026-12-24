const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const root = path.join(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');

function loadTs(file, mocks = {}) {
  const { outputText } = ts.transpileModule(read(file), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      jsx: ts.JsxEmit.ReactJSX,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  const customRequire = (req) => (req in mocks ? mocks[req] : require(req));
  new Function('exports', 'module', 'require', outputText)(mod.exports, mod, customRequire);
  return mod.exports;
}

const adminIdentity = loadTs('src/lib/auth/adminIdentity.ts');

test('parseAdminEmails & isAdminUser handle whitespace, casing, quotes, app_metadata.role, and reject user_metadata', () => {
  assert.deepEqual(adminIdentity.parseAdminEmails('admin@salmo.dev'), ['admin@salmo.dev']);
  assert.deepEqual(adminIdentity.parseAdminEmails(' "admin@salmo.dev" '), ['admin@salmo.dev']);
  assert.deepEqual(adminIdentity.parseAdminEmails("'admin@salmo.dev'"), ['admin@salmo.dev']);
  assert.deepEqual(
    adminIdentity.parseAdminEmails(' "ADMIN@salmo.dev" , \'owner@salmo.dev\' , '),
    ['admin@salmo.dev', 'owner@salmo.dev']
  );

  // Quoted ADMIN_EMAILS cases
  assert.equal(
    adminIdentity.isAdminUser(
      { email: '  Admin@Salmo.Dev ', app_metadata: {} },
      { ADMIN_EMAILS: '"admin@salmo.dev"' }
    ),
    true
  );
  assert.equal(
    adminIdentity.isAdminUser(
      { email: 'admin@salmo.dev', app_metadata: {} },
      { ADMIN_EMAILS: "'other@salmo.dev', 'admin@salmo.dev'" }
    ),
    true
  );

  // app_metadata.role ('admin' / 'superadmin') works even when ADMIN_EMAILS is unset
  assert.equal(
    adminIdentity.isAdminUser(
      { email: 'admin@salmo.dev', app_metadata: { role: 'admin' } },
      { ADMIN_EMAILS: '' }
    ),
    true
  );
  assert.equal(
    adminIdentity.isAdminUser(
      { email: 'admin@salmo.dev', app_metadata: { role: 'superadmin' } },
      { ADMIN_EMAILS: '' }
    ),
    true
  );

  // Fails closed for guests, regular members, and user_metadata spoofing
  assert.equal(adminIdentity.isAdminUser(null, { ADMIN_EMAILS: 'admin@salmo.dev' }), false);
  assert.equal(adminIdentity.isAdminUser({ email: '', app_metadata: {} }, { ADMIN_EMAILS: 'admin@salmo.dev' }), false);
  assert.equal(
    adminIdentity.isAdminUser(
      { email: 'user@example.com', app_metadata: {}, user_metadata: { role: 'admin' } },
      { ADMIN_EMAILS: 'admin@salmo.dev' }
    ),
    false
  );
});

test('Admin analytics API and CSV export enforce 401/403/200 and private no-store headers', async () => {
  let state = 'unauthenticated';
  let reads = 0;

  const analyticsRoute = loadTs('src/app/api/admin/analytics/route.ts', {
    'next/server': {
      NextResponse: Object.assign(Response, {
        json: (body, init = {}) =>
          new Response(JSON.stringify(body), {
            status: init.status || 200,
            headers: { 'content-type': 'application/json', ...(init.headers || {}) },
          }),
      }),
    },
    '@/lib/auth/adminSession': { getAdminSessionStatus: async () => ({ state }) },
    '@/lib/analytics/analyticsCore': { parseAnalyticsRange: () => '7d' },
    '@/lib/ledger/fairPriceQueries': { getShadowEvTelemetrySummary: async () => ({ available: false, uniqueUnitsByBucket: {}, settledCount: 0, target: 200 }) },
      '@/lib/analytics/analyticsQueries': { getAdminAnalyticsSummary: async () => (++reads, { ok: true }) },
  });

  const csvRoute = loadTs('src/app/api/admin/analytics/members-csv/route.ts', {
    'next/server': {
      NextResponse: Object.assign(Response, {
        json: (body, init = {}) =>
          new Response(JSON.stringify(body), {
            status: init.status || 200,
            headers: { 'content-type': 'application/json', ...(init.headers || {}) },
          }),
      }),
    },
    '@/lib/auth/adminSession': { getAdminSessionStatus: async () => ({ state }) },
    '@/lib/auth/adminIdentity': adminIdentity,
    '@/lib/onboarding/memberProfileService': {
      listAllMemberProfiles: async () => [
        { email: 'admin@salmo.dev' },
        { email: 'a@salmo.dev' },
      ],
    },
    '@/lib/onboarding/gtmAnalytics': {
      buildMemberProfilesCsv: (rows) => `email\n${rows.map((r) => r.email).join('\n')}\n`,
    },
  });

  const reqAnalytics = {
    nextUrl: new URL('https://salmo.dev/api/admin/analytics'),
    headers: new Headers(),
  };
  const reqCsv = {
    nextUrl: new URL('https://salmo.dev/api/admin/analytics/members-csv'),
    headers: new Headers(),
  };

  // Guest -> 401
  assert.equal((await analyticsRoute.GET(reqAnalytics)).status, 401);
  assert.equal((await csvRoute.GET(reqCsv)).status, 401);

  // Regular member -> 403
  state = 'forbidden';
  const deniedJson = await analyticsRoute.GET(reqAnalytics);
  const deniedCsv = await csvRoute.GET(reqCsv);
  assert.equal(deniedJson.status, 403);
  assert.equal(deniedCsv.status, 403);
  assert.match(deniedJson.headers.get('cache-control'), /private, no-store/);
  assert.match(deniedCsv.headers.get('cache-control'), /private, no-store/);
  assert.equal(reads, 0);

  // Admin -> 200 (and admin@salmo.dev is excluded from CSV export)
  const prevAdmins = process.env.ADMIN_EMAILS;
  process.env.ADMIN_EMAILS = 'admin@salmo.dev';
  try {
    state = 'authorized';
    const okJson = await analyticsRoute.GET(reqAnalytics);
    const okCsv = await csvRoute.GET(reqCsv);
    assert.equal(okJson.status, 200);
    assert.equal(okCsv.status, 200);
    assert.match(okCsv.headers.get('content-type'), /text\/csv/);
    const csvText = await okCsv.text();
    assert.doesNotMatch(csvText, /admin@salmo\.dev/);
    assert.match(csvText, /a@salmo\.dev/);
    assert.equal(reads, 1);
  } finally {
    process.env.ADMIN_EMAILS = prevAdmins;
  }
});

test('Admin analytics page enforces guest redirect, non-admin 403 UI, and admin dashboard load', async () => {
  let state = 'unauthenticated';
  let summaryCalls = 0;

  const pageMod = loadTs('src/app/admin/analytics/page.tsx', {
    react: { createElement: (type, props, ...children) => ({ type, props, children }) },
    'react/jsx-runtime': {
      jsx: (type, props) => ({ type, props }),
      jsxs: (type, props) => ({ type, props }),
    },
    'next/link': 'Link',
    'next/navigation': {
      redirect: (url) => {
        const err = new Error(`NEXT_REDIRECT:${url}`);
        err.redirectUrl = url;
        throw err;
      },
    },
    'lucide-react': { ShieldAlert: 'ShieldAlert' },
    '@/lib/auth/adminSession': {
      getAdminSessionStatus: async () => ({
        state,
        email: state === 'authorized' ? 'admin@salmo.dev' : 'member@example.com',
      }),
    },
    '@/lib/ledger/fairPriceQueries': { getShadowEvTelemetrySummary: async () => ({ available: false, uniqueUnitsByBucket: {}, settledCount: 0, target: 200 }) },
      '@/lib/analytics/analyticsQueries': {
      getAdminAnalyticsSummary: async () => {
        summaryCalls += 1;
        return { kpis: {} };
      },
    },
    '@/components/admin/AdminAnalyticsDashboard': {
      AdminAnalyticsDashboard: 'AdminAnalyticsDashboard',
    },
    '@/lib/b2b/admin': {
      isPhaseAdmin: (status) => status.state === 'authorized' && status.email === 'admin@salmo.dev',
      countFreeMembers: async () => 42,
    },
    '@/lib/b2b/signals': { getB2BProof: async () => ({ metrics: { settled: 5 } }) },
  });

  await assert.rejects(
    () => pageMod.default(),
    (err) => err.redirectUrl === '/en/login?next=/admin/analytics'
  );
  assert.equal(summaryCalls, 0);

  state = 'forbidden';
  const forbiddenTree = await pageMod.default();
  assert.match(JSON.stringify(forbiddenTree), /403 — Admin Access Required/);
  assert.equal(summaryCalls, 0);

  state = 'authorized';
  const adminTree = await pageMod.default();
  assert.equal(summaryCalls, 1);
  assert.equal(adminTree.props.adminEmail, 'admin@salmo.dev');
  assert.equal(adminTree.props.hybrid.members, 42);
  assert.equal(adminTree.props.hybrid.metrics.settled, 5);
});

test('Server-computed isAdmin wiring, Admin Panel UI gating, onboarding skip, and zero client secret leaks', () => {
  const layoutSrc = read('src/app/[locale]/layout.tsx');
  assert.match(layoutSrc, /isAdminUser/);
  assert.match(layoutSrc, /isAdmin=\{isAdmin\}/);

  const shellSrc = read('src/components/editorial/EditorialShell.tsx');
  assert.match(shellSrc, /isAdmin = false/);
  assert.match(shellSrc, /href="\/admin\/analytics"/);
  assert.match(shellSrc, /data-testid="admin-role-badge"/);
  assert.match(shellSrc, /data-testid="admin-panel-link"/);
  assert.match(shellSrc, /data-testid="sidebar-admin-panel-link"/);
  assert.match(shellSrc, /data-testid="mobile-admin-role-badge"/);
  assert.match(shellSrc, /data-testid="mobile-admin-panel-link"/);
  assert.match(shellSrc, /isAdmin && \(/);
  assert.match(shellSrc, /<OnboardingSurveyModal locale=\{locale\} member=\{member\} isAdmin=\{isAdmin\} \/>/);

  const picksPageSrc = read('src/app/[locale]/picks/page.tsx');
  assert.match(picksPageSrc, /isAdmin/);

  const memberSlateLib = read('src/lib/ledger/memberSlate.ts');
  assert.match(memberSlateLib, /isAdminUser/);

  const memberAccessSrc = read('src/components/editorial/MemberAccess.tsx');
  assert.match(memberAccessSrc, /isAdmin = false/);
  assert.match(memberAccessSrc, /data-testid="member-slate-admin-badge"/);
  assert.match(memberAccessSrc, /data-testid="member-slate-admin-link"/);

  const modalSrc = read('src/components/editorial/OnboardingSurveyModal.tsx');
  assert.match(modalSrc, /isAdmin = false/);
  assert.match(modalSrc, /if \(!member \|\| isAdmin\)/);
  assert.match(modalSrc, /if \(!member \|\| isAdmin \|\| !open\) return null/);

  const middlewareSrc = read('src/middleware.ts');
  assert.match(middlewareSrc, /if \(isAdminPath && user\?\.email_confirmed_at/);

  // Zero ADMIN_EMAILS, NEXT_PUBLIC_ADMIN*, or hardcoded admin email literals in client components
  for (const clientFile of [
    'src/components/editorial/EditorialShell.tsx',
    'src/components/editorial/MemberAccess.tsx',
    'src/components/editorial/OnboardingSurveyModal.tsx',
  ]) {
    const content = read(clientFile);
    assert.doesNotMatch(content, /ADMIN_EMAILS/);
    assert.doesNotMatch(content, /NEXT_PUBLIC_ADMIN/);
    assert.doesNotMatch(content, /admin@salmo\.dev/i);
  }
});
