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
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  const customRequire = (req) => (req in mocks ? mocks[req] : require(req));
  new Function('exports', 'module', 'require', outputText)(mod.exports, mod, customRequire);
  return mod.exports;
}

const analytics = loadTs('src/lib/analytics/analyticsCore.ts', {
  './trafficAttribution': loadTs('src/lib/analytics/trafficAttribution.ts'),
});
const chartMetrics = loadTs('src/lib/analytics/chartMetrics.ts');
const adminSession = loadTs('src/lib/auth/adminSession.ts', {
  './supabaseServer': { currentMember: async () => null },
  './adminIdentity': loadTs('src/lib/auth/adminIdentity.ts'),
});
const { softGate, resolveFreePreviewPickCount } = loadTs('src/lib/ledger/softGate.ts');

test('Analytics API accepts verified admin sessions only', async () => {
  let state = 'unauthenticated';
  let reads = 0;
  const { GET } = loadTs('src/app/api/admin/analytics/route.ts', {
    'next/server': { NextResponse: Response },
    '@/lib/auth/adminSession': { getAdminSessionStatus: async () => ({ state }) },
    '@/lib/analytics/analyticsCore': { parseAnalyticsRange: () => '7d' },
    '@/lib/analytics/analyticsQueries': { getAdminAnalyticsSummary: async () => (++reads, {}) },
  });
  const request = { nextUrl: new URL('https://salmo.dev/api/admin/analytics'),
    headers: new Headers({ authorization: 'Bearer not-a-session' }) };
  assert.equal((await GET(request)).status, 401);
  state = 'forbidden';
  const denied = await GET(request);
  assert.equal(denied.status, 403);
  assert.match(denied.headers.get('cache-control'), /private, no-store/);
  assert.equal(reads, 0);
  state = 'authorized';
  assert.equal((await GET(request)).status, 200);
  assert.equal(reads, 1);
});

test('Analytics: CF-IPCountry normalization and bot UA filter', () => {
  assert.equal(analytics.normalizeCountryCode({ cfIpCountry: 'id' }), 'ID');
  assert.equal(analytics.normalizeCountryCode({ cfIpCountry: 'US', vercelIpCountry: 'GB' }), 'US');
  assert.equal(analytics.normalizeCountryCode({ cfIpCountry: 'T1' }), 'XX');
  assert.equal(analytics.normalizeCountryCode({ cfIpCountry: null, vercelIpCountry: null }), 'XX');
  assert.equal(analytics.countryCodeToName('XX'), 'Unknown');
  assert.equal(analytics.countryCodeToName('ID'), 'Indonesia');

  assert.equal(analytics.isBotUserAgent('Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'), true);
  assert.equal(analytics.isBotUserAgent('curl/8.5.0'), true);
  assert.equal(analytics.isBotUserAgent('python-requests/2.32.3'), true);
  assert.equal(analytics.isBotUserAgent(''), true);
  assert.equal(
    analytics.isBotUserAgent('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36'),
    false
  );
});

test('Analytics: path normalization rejects admin, api, auth, and static asset paths', () => {
  assert.equal(analytics.normalizeAnalyticsPath('/en/picks?utm_source=reddit'), '/en/picks');
  assert.equal(analytics.normalizeAnalyticsPath('/en/ledger/'), '/en/ledger');
  assert.equal(analytics.normalizeAnalyticsPath('/'), '/');
  assert.equal(analytics.normalizeAnalyticsPath('/admin/analytics'), null);
  assert.equal(analytics.normalizeAnalyticsPath('/api/picks/upcoming'), null);
  assert.equal(analytics.normalizeAnalyticsPath('/auth/callback'), null);
  assert.equal(analytics.normalizeAnalyticsPath('/_next/static/chunk.js'), null);
  assert.equal(analytics.normalizeAnalyticsPath('/icon.svg'), null);
});

test('Analytics: traffic source parser detects Reddit subreddits, Telegram, Discord, X, Google, Direct, Other', () => {
  const r1 = analytics.classifyTrafficSource({
    referrer: 'https://www.reddit.com/r/SoccerBetting/comments/xyz/salmo/',
  });
  assert.equal(r1.sourceGroup, 'Reddit');
  assert.equal(r1.sourceDetail, 'r/soccerbetting');

  const r2 = analytics.classifyTrafficSource({
    referrer: '',
    utmSource: 'reddit',
    utmCampaign: 'r/sportsbook',
  });
  assert.equal(r2.sourceGroup, 'Reddit');
  assert.equal(r2.sourceDetail, 'r/sportsbook');

  const tg = analytics.classifyTrafficSource({ referrer: 'https://t.me/salmo_dev' });
  assert.equal(tg.sourceGroup, 'Telegram');
  assert.equal(tg.sourceDetail, '@salmo_dev');

  const dc = analytics.classifyTrafficSource({ referrer: 'https://discord.com/channels/1/2' });
  assert.equal(dc.sourceGroup, 'Discord');

  const x = analytics.classifyTrafficSource({ referrer: 'https://t.co/abc123' });
  assert.equal(x.sourceGroup, 'X / Twitter');

  const g = analytics.classifyTrafficSource({ referrer: 'https://www.google.co.id/search?q=salmo' });
  assert.equal(g.sourceGroup, 'Google Search');

  const selfRef = analytics.classifyTrafficSource({ referrer: 'https://salmo.dev/en/picks' });
  assert.equal(selfRef.sourceGroup, 'Direct');

  const direct = analytics.classifyTrafficSource({ referrer: '' });
  assert.equal(direct.sourceGroup, 'Direct');

  const other = analytics.classifyTrafficSource({ referrer: 'https://news.ycombinator.com/item?id=1' });
  assert.equal(other.sourceGroup, 'Other');
  assert.equal(other.sourceDetail, 'news.ycombinator.com');
});

test('Analytics: daily visitor hash rotates per day, stores zero raw IP, and aggregates KPIs accurately', () => {
  const h1 = analytics.computeDailyVisitorHash({ ip: '203.0.113.42', userAgent: 'Chrome', utcDate: '2026-12-05', salt: 's3cr3t-salt-value-123456' });
  const h2 = analytics.computeDailyVisitorHash({ ip: '203.0.113.42', userAgent: 'Chrome', utcDate: '2026-12-05', salt: 's3cr3t-salt-value-123456' });
  const hNextDay = analytics.computeDailyVisitorHash({ ip: '203.0.113.42', userAgent: 'Chrome', utcDate: '2026-12-06', salt: 's3cr3t-salt-value-123456' });
  assert.equal(h1, h2);
  assert.notEqual(h1, hNextDay);
  assert.equal(h1.length, 32);
  assert.ok(!h1.includes('203.0.113.42'));

  const nowMs = Date.UTC(2026, 11, 5, 12, 0, 0);
  const summary = analytics.aggregateAnalyticsEvents({
    range: '7d',
    nowMs,
    events: [
      { created_at: '2026-12-05T08:00:00Z', event_date: '2026-12-05', event_type: 'pageview', visitor_hash: 'v1', path: '/en/picks', country_code: 'ID', source_group: 'Reddit', source_detail: 'r/soccerbetting' },
      { created_at: '2026-12-05T08:05:00Z', event_date: '2026-12-05', event_type: 'pageview', visitor_hash: 'v1', path: '/en/ledger', country_code: 'ID', source_group: 'Direct', source_detail: null },
      { created_at: '2026-12-05T09:00:00Z', event_date: '2026-12-05', event_type: 'pageview', visitor_hash: 'v2', path: '/en/picks', country_code: 'GB', source_group: 'Reddit', source_detail: 'r/soccerbetting' },
      { created_at: '2026-12-05T09:10:00Z', event_date: '2026-12-05', event_type: 'signup', visitor_hash: 'v2', path: '/en/picks', country_code: 'GB', source_group: 'Direct', source_detail: 'magic_link' },
    ],
  });

  assert.equal(summary.kpis.totalPageviews, 3);
  assert.equal(summary.kpis.uniqueVisitors, 2);
  assert.equal(summary.kpis.freeSignups, 1);
  assert.equal(summary.kpis.conversionRatePct, 50);
  assert.equal(summary.countries[0].code, 'ID');
  assert.equal(summary.countries[0].count, 2);
  assert.equal(summary.sources[0].group, 'Reddit');
  assert.equal(summary.sources[0].topDetails[0].detail, 'r/soccerbetting');
  assert.equal(summary.topPages[0].path, '/en/picks');
  assert.equal(summary.dailyTrend.length, 7);
});

test('Admin Guard: isAdminUser fails closed and ignores user_metadata escalation', () => {
  assert.equal(adminSession.isAdminUser(null, { ADMIN_EMAILS: 'owner@salmo.dev' }), false);
  assert.equal(adminSession.isAdminUser({ email: 'guest@example.com' }, { ADMIN_EMAILS: '' }), false);
  assert.equal(
    adminSession.isAdminUser(
      { email: 'guest@example.com', user_metadata: { role: 'admin' }, app_metadata: {} },
      { ADMIN_EMAILS: 'owner@salmo.dev' }
    ),
    false
  );
  assert.equal(
    adminSession.isAdminUser(
      { email: 'OWNER@salmo.dev', app_metadata: {} },
      { ADMIN_EMAILS: 'other@salmo.dev, owner@salmo.dev' }
    ),
    true
  );
  assert.equal(
    adminSession.isAdminUser(
      { email: 'staff@salmo.dev', app_metadata: { role: 'admin' } },
      { ADMIN_EMAILS: '' }
    ),
    true
  );
});

test('Soft-Gate 2-pick preview, unified Magic Link login, Pricing Coming Soon, and private no-store middleware', () => {
  assert.equal(resolveFreePreviewPickCount({}), 2);
  assert.equal(resolveFreePreviewPickCount({ FREE_PREVIEW_PICKS: '2' }), 2);
  assert.equal(resolveFreePreviewPickCount({ FREE_PREVIEW_PICKS: 'invalid' }), 2);

  const now = Date.UTC(2026, 11, 5);
  const picks = Array.from({ length: 5 }, (_, i) => ({
    pick_id: `p-${i}`,
    league_code: 'E0',
    league_name: 'Premier League',
    home_team: `Home ${i}`,
    away_team: `Away ${i}`,
    kickoff_utc: new Date(now + (i + 1) * 3600_000).toISOString(),
    settlement_status: 'PENDING',
    confidence_tier: i < 2 ? 'HIGH_CONFIDENCE' : 'STANDARD_VALUE',
    market: 'ML',
    selection: `SECRET_SEL_${i}`,
    line: null,
    best_bookmaker: 'SECRET_BOOK',
    best_odds: 2.1,
    ev_pct: 4.2,
    seal_hash: 'abcdef1234567890',
    seal_payload: 'SECRET_PAYLOAD',
    offers: [{ bookmaker_key: 'bet365', decimal_odds: 2.1 }],
  }));

  const gated = softGate(picks, false, now);
  assert.equal(gated.filter((p) => !p.isLocked).length, 2);
  assert.equal(gated.filter((p) => p.isLocked).length, 3);
  assert.doesNotMatch(JSON.stringify(gated.filter((p) => p.isLocked)), /SECRET_/);

  const memberAccess = read('src/components/editorial/MemberAccess.tsx');
  assert.match(memberAccess, /Sign up \/ Log in Free to Unlock All Picks/);
  assert.match(memberAccess, /blur-\[5px\]/);

  const pricingSection = read('src/components/editorial/PricingSection.tsx');
  assert.match(pricingSection, /if \(!MONETIZATION_ENABLED\)/);
  assert.match(pricingSection, /Pro Plans Coming Soon/);
  assert.match(pricingSection, /18\+ Informational & Quantitative Analytics Disclaimer/);

  const middleware = read('src/middleware.ts');
  assert.match(middleware, /private, no-store/);
  assert.match(middleware, /\/admin\/:path\*/);

  assert.match(read('src/app/login/page.tsx'), /permanentRedirect\('\/en\/login'\)/);
  assert.match(read('src/app/signup/page.tsx'), /permanentRedirect\('\/en\/login'\)/);
  assert.match(read('src/app/pricing/page.tsx'), /permanentRedirect\('\/en\/pricing'\)/);
});

test('Analytics collect & KPIs exclude admin logins and rollout_smoke traffic while keeping real geo pageviews', async () => {
  assert.equal(analytics.isInternalOrSmokeTraffic({ utmSource: 'rollout_smoke' }), true);
  assert.equal(analytics.isInternalOrSmokeTraffic({ sourceDetail: 'ROLLOUT_SMOKE_CHECK' }), true);
  assert.equal(analytics.isInternalOrSmokeTraffic({ utmSource: 'reddit', sourceDetail: 'r/soccer' }), false);

  const nowMs = Date.UTC(2026, 11, 6, 12, 0, 0);
  const filteredSummary = analytics.aggregateAnalyticsEvents({
    range: '7d',
    nowMs,
    events: [
      { created_at: '2026-12-06T10:00:00Z', event_date: '2026-12-06', event_type: 'pageview', visitor_hash: 'v-smoke', path: '/en', country_code: 'ID', source_group: 'Other', source_detail: 'rollout_smoke', utm_source: 'rollout_smoke' },
      { created_at: '2026-12-06T11:00:00Z', event_date: '2026-12-06', event_type: 'pageview', visitor_hash: 'v-real', path: '/en/picks', country_code: 'ID', source_group: 'Reddit', source_detail: 'r/soccerbetting' },
    ],
  });
  assert.equal(filteredSummary.kpis.totalPageviews, 1);
  assert.equal(filteredSummary.kpis.uniqueVisitors, 1);
  assert.equal(filteredSummary.countries[0].code, 'ID');

  // Test /api/analytics/collect handler behavior
  const prevUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const prevKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
  const prevAdmins = process.env.ADMIN_EMAILS;
  process.env.NEXT_PUBLIC_SUPABASE_URL = 'https://example.supabase.co';
  process.env.SUPABASE_SERVICE_ROLE_KEY = 'dummy-service-role-key-for-test';
  process.env.ADMIN_EMAILS = 'admin@salmo.dev';

  let currentUser = null;
  const insertedRows = [];

  try {
    const collectRoute = loadTs('src/app/api/analytics/collect/route.ts', {
      'next/server': {
        NextResponse: Object.assign(Response, {
          json: (body, init = {}) =>
            new Response(JSON.stringify(body), {
              status: init.status || 200,
              headers: { 'content-type': 'application/json', ...(init.headers || {}) },
            }),
        }),
      },
      '@supabase/supabase-js': {
        createClient: () => ({
          from: () => ({
            insert: async (row) => {
              insertedRows.push(row);
              return { error: null };
            },
          }),
        }),
      },
      '@/lib/auth/supabaseServer': { currentMember: async () => currentUser },
      '@/lib/auth/adminIdentity': loadTs('src/lib/auth/adminIdentity.ts'),
      '@/lib/gtm/subscribeValidation': loadTs('src/lib/gtm/subscribeValidation.ts', {
        '@/i18n/locales': { normalizeLocale: (l) => l || 'en' },
      }),
      '@/lib/analytics/analyticsCore': analytics,
    });

    const makeCollectReq = (body, extraHeaders = {}) => ({
      headers: new Headers({
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36',
        'cf-connecting-ip': '203.0.113.55',
        'cf-ipcountry': 'ID',
        ...extraHeaders,
      }),
      text: async () => JSON.stringify(body),
    });

    // 1. Admin visitor must record 0 pageviews
    const reddit = analytics.classifyTrafficSource({ referrer: 'https://www.reddit.com/r/algobetting/', utmSource: 'reddit', utmMedium: 'social', utmCampaign: 'dec_ledger' });
    const cookie = analytics.serializeAttributionCookie(reddit, true).split(';', 1)[0];
    currentUser = { email: 'admin@salmo.dev', app_metadata: { role: 'admin' } };
    const adminRes = await collectRoute.POST(makeCollectReq({ path: '/en' }, { cookie }));
    assert.equal(adminRes.status, 202);
    assert.equal((await adminRes.json()).tracked, false);
    assert.equal(insertedRows.length, 0);

    // 2. Guest with rollout_smoke utm_source or source_detail must record 0 pageviews
    currentUser = null;
    const smokeRes1 = await collectRoute.POST(makeCollectReq({ path: '/en', utm_source: 'rollout_smoke' }));
    const smokeRes2 = await collectRoute.POST(makeCollectReq({ path: '/en', source_detail: 'rollout_smoke' }));
    const smokeRes3 = await collectRoute.POST(makeCollectReq({ path: '/en?utm_content=rollout_smoke' }, { cookie }));
    const botRes = await collectRoute.POST(makeCollectReq({ path: '/en' }, { cookie, 'user-agent': 'Mozilla/5.0 (compatible; Googlebot/2.1)' }));
    assert.equal((await smokeRes1.json()).tracked, false);
    assert.equal((await smokeRes2.json()).tracked, false);
    assert.equal((await smokeRes3.json()).tracked, false);
    assert.equal(botRes.status, 204);
    assert.match(botRes.headers.get('cache-control'), /no-store/);
    assert.equal(insertedRows.length, 0);

    // 3. Incognito guest visitor must record exact 1 pageview with real CF-IPCountry
    const guestRes = await collectRoute.POST(makeCollectReq({ path: '/en', referrer: 'https://www.reddit.com/r/algobetting/', utm_source: 'reddit', utm_medium: 'social', utm_campaign: 'dec_ledger' }));
    assert.equal(guestRes.status, 202);
    assert.equal((await guestRes.json()).tracked, true);
    assert.equal(insertedRows.length, 1);
    assert.equal(insertedRows[0].country_code, 'ID');
    assert.equal(insertedRows[0].source_group, 'Reddit');
    assert.equal(insertedRows[0].source_detail, 'r/algobetting');

    const cases = [
      [{ path: '/en/picks', referrer: 'https://salmo.dev/en/ledger' }, cookie, 'Reddit', 'r/algobetting', 'reddit', 'social', 'dec_ledger'],
      [{ path: '/en/picks', referrer: 'https://www.salmo.dev/en/ledger' }, cookie, 'Reddit', 'r/algobetting', 'reddit', 'social', 'dec_ledger'],
      [{ path: '/en/picks', referrer: '' }, cookie, 'Reddit', 'r/algobetting', 'reddit', 'social', 'dec_ledger'],
      [{ path: '/en/picks?utm_source=twitter', referrer: 'https://reddit.com/r/algobetting' }, cookie, 'X / Twitter', null, 'twitter', null, null],
      [{ path: '/en/picks?utm_source=reddit', utm_source: 'twitter' }, cookie, 'X / Twitter', null, 'twitter', null, null],
      [{ path: '/en/picks', referrer: 'https://www.google.com/' }, cookie, 'Google Search', null, null, null, null],
      [{ path: '/en/picks', utm_campaign: 'new_campaign' }, cookie, 'Other', 'new_campaign', null, null, 'new_campaign'],
      [{ path: '/en/picks' }, 'salmo_attr=%E0%A4%A', 'Direct', null, null, null, null],
      [{ path: '/en/picks' }, `salmo_attr=${encodeURIComponent('{"source_group":"Unknown","utm_source":"reddit"}')}`, 'Direct', null, null, null, null],
      [{ path: '/en/picks' }, 'salmo_attr={"source_group":"Direct"}', 'Direct', null, null, null, null],
    ];
    for (const [body, attr, ...expected] of cases) {
      const response = await collectRoute.POST(makeCollectReq(body, { cookie: `unrelated=yes; ${attr}` }));
      assert.equal(response.status, 202);
      assert.match(response.headers.get('cache-control'), /no-store/);
      assert.equal((await response.json()).tracked, true);
      const row = insertedRows.at(-1);
      assert.equal(row.path, '/en/picks');
      assert.deepEqual([row.source_group, row.source_detail, row.utm_source, row.utm_medium, row.utm_campaign], expected);
    }
  } finally {
    process.env.NEXT_PUBLIC_SUPABASE_URL = prevUrl;
    process.env.SUPABASE_SERVICE_ROLE_KEY = prevKey;
    process.env.ADMIN_EMAILS = prevAdmins;
  }

  // Test analyticsQueries PG query excludes ADMIN_EMAILS & rollout_smoke and GTM filters admin profiles
  const prevDbUrl = process.env.SUPABASE_DB_URL;
  process.env.SUPABASE_DB_URL = 'postgres://user:pass@localhost:5432/db';
  process.env.ADMIN_EMAILS = 'admin@salmo.dev';
  const capturedQueries = [];

  try {
    const queriesMod = loadTs('src/lib/analytics/analyticsQueries.ts', {
      '@supabase/supabase-js': { createClient: () => ({}) },
      pg: {
        Pool: class MockPool {
          async query(sql, params) {
            capturedQueries.push({ sql, params });
            if (sql.includes('FROM auth.users')) {
              return { rows: [{ day_str: '2026-12-06', cnt: 0 }] };
            }
            if (sql.includes('total_pageviews')) {
              return { rows: [{ total_pageviews: 1, unique_visitors: 1, event_signups: 0 }] };
            }
            return { rows: [] };
          }
        },
      },
      './analyticsCore': analytics,
      '@/lib/onboarding/memberProfileService': {
        listAllMemberProfiles: async () => [
          {
            user_id: 'u-admin',
            email: 'admin@salmo.dev',
            country_code: 'ID',
            city: null,
            ppp_tier: 4,
            device_type: 'desktop',
            discovery_source: 'Reddit',
            favorite_market: null,
            experience_level: null,
            primary_goal: null,
            willingness_to_pay: null,
            login_count: 2,
            last_login_at: '2026-12-06T12:00:00Z',
            onboarding_completed_at: '2026-12-06T12:00:00Z',
            onboarding_skipped: false,
            created_at: '2026-12-06T12:00:00Z',
            updated_at: '2026-12-06T12:00:00Z',
          },
        ],
      },
      '@/lib/onboarding/gtmAnalytics': loadTs('src/lib/onboarding/gtmAnalytics.ts', {
        '@/lib/analytics/analyticsCore': analytics,
        '@/lib/pppTier': loadTs('src/lib/pppTier.ts'),
      }),
      '@/lib/auth/adminIdentity': loadTs('src/lib/auth/adminIdentity.ts'),
    });

    const summary = await queriesMod.getAdminAnalyticsSummary('7d');
    assert.equal(summary.kpis.freeSignups, 0);
    assert.equal(summary.kpis.conversionRatePct, 0);
    assert.equal(summary.gtm.kpis.totalMembers, 0);

    const authQuery = capturedQueries.find((q) => q.sql.includes('FROM auth.users'));
    assert.ok(authQuery);
    assert.match(authQuery.sql, /NOT \(LOWER\(COALESCE\(email, ''\)\) = ANY\(\$2::text\[\]\)\)/);
    assert.deepEqual(authQuery.params[1], ['admin@salmo.dev']);

    const pageviewQuery = capturedQueries.find((q) => q.sql.includes('total_pageviews'));
    assert.ok(pageviewQuery);
    assert.match(pageviewQuery.sql, /rollout_smoke/);
  } finally {
    process.env.SUPABASE_DB_URL = prevDbUrl;
    process.env.ADMIN_EMAILS = prevAdmins;
  }

  // Static wiring checks on AnalyticsBeacon, EditorialShell, and Auth Callback
  const beaconSrc = read('src/components/editorial/AnalyticsBeacon.tsx');
  assert.match(beaconSrc, /isAdmin = false/);
  assert.match(beaconSrc, /rollout_smoke/);
  assert.match(beaconSrc, /credentials:\s*'same-origin'/);
  assert.match(read('src/components/editorial/EditorialShell.tsx'), /<AnalyticsBeacon isAdmin=\{isAdmin\} \/>/);
  assert.match(read('src/app/auth/callback/route.ts'), /isAdminUser/);
});

test('First-touch cookie only carries bounded campaign labels, not URLs, emails, raw IPs or extra fields', () => {
  const raw = { source_group: 'Other', source_detail: '203.0.113.15', utm_source: 'https://example.com/path',
    utm_medium: 'a'.repeat(120), utm_campaign: 'guest@example.com', user_id: 'untrusted' };
  const attr = analytics.readAttributionCookie(`salmo_attr=${encodeURIComponent(JSON.stringify(raw))}`);
  assert.deepEqual(attr, { sourceGroup: 'Other', sourceDetail: null, utmSource: null, utmMedium: 'a'.repeat(80), utmCampaign: null });
  const header = analytics.serializeAttributionCookie({ ...attr, utmSource: 'guest@example.com', sourceDetail: '2001:db8::1' }, true);
  assert.match(header, /^salmo_attr=.*; Path=\/; Max-Age=2592000; SameSite=Lax; Secure$/);
  assert.deepEqual(analytics.readAttributionCookie(header), attr);
  assert.doesNotMatch(analytics.serializeAttributionCookie(attr, false), /; Secure/);
});

test('AI / LLM source classification, magic_link funnel tracking, campaigns, retention metrics, and dashboard UI', () => {
  const aiFromChatgpt = analytics.classifyTrafficSource({
    referrer: 'https://chatgpt.com/?q=salmo',
    utmCampaign: 'ai_discovery',
  });
  assert.equal(aiFromChatgpt.sourceGroup, 'AI / LLM');
  assert.equal(aiFromChatgpt.utmCampaign, 'ai_discovery');

  const aiFromPerplexity = analytics.classifyTrafficSource({
    referrer: 'https://www.perplexity.ai/search/123',
  });
  assert.equal(aiFromPerplexity.sourceGroup, 'AI / LLM');

  const aiFromUtm = analytics.classifyTrafficSource({
    referrer: '',
    utmSource: 'claude',
    utmCampaign: 'launch_promo',
  });
  assert.equal(aiFromUtm.sourceGroup, 'AI / LLM');
  assert.equal(aiFromUtm.utmCampaign, 'launch_promo');

  const nowMs = Date.parse('2026-12-08T12:00:00Z');
  const agg = analytics.aggregateAnalyticsEvents({
    range: '7d',
    nowMs,
    events: [
      {
        created_at: '2026-12-08T09:00:00Z',
        event_date: '2026-12-08',
        event_type: 'pageview',
        visitor_hash: 'v_1234567890abcdef',
        path: '/en/ledger',
        country_code: 'ID',
        source_group: 'AI / LLM',
        source_detail: 'launch_promo',
        utm_source: 'claude',
        utm_campaign: 'launch_promo',
      },
      {
        created_at: '2026-12-08T09:05:00Z',
        event_date: '2026-12-08',
        event_type: 'pageview',
        visitor_hash: 'v_1234567890abcdef',
        path: '/en/login',
        country_code: 'ID',
        source_group: 'Direct',
        source_detail: null,
      },
      {
        created_at: '2026-12-08T09:06:00Z',
        event_date: '2026-12-08',
        event_type: 'magic_link',
        visitor_hash: 'v_1234567890abcdef',
        path: '/en/login',
        country_code: 'ID',
        source_group: 'Direct',
        source_detail: null,
      },
      {
        created_at: '2026-12-08T09:08:00Z',
        event_date: '2026-12-08',
        event_type: 'signup',
        visitor_hash: 'v_1234567890abcdef',
        path: '/en/picks',
        country_code: 'ID',
        source_group: 'Direct',
        source_detail: null,
      },
    ],
  });

  // magic_link must NOT inflate pageviews or uniqueVisitors
  assert.equal(agg.kpis.totalPageviews, 2);
  assert.equal(agg.kpis.uniqueVisitors, 1);
  assert.equal(agg.funnel.visitors, 1);
  assert.equal(agg.funnel.loginPageVisitors, 1);
  assert.equal(agg.funnel.magicLinkRequests, 1);
  assert.equal(agg.funnel.freeSignups, 1);
  assert.equal(agg.funnel.ledgerBeforeSignupPct, 100);
  assert.equal(agg.campaigns[0].campaign, 'launch_promo');
  assert.equal(agg.campaigns[0].sourceGroup, 'AI / LLM');

  const retention = analytics.computeMemberRetentionMetrics(
    [
      { login_count: 3, last_login_at: '2026-12-08T08:00:00Z', onboarding_completed_at: '2026-12-07T08:00:00Z' },
      { login_count: 1, last_login_at: '2026-11-20T08:00:00Z', onboarding_completed_at: null },
    ],
    nowMs
  );
  assert.equal(retention.nonAdminMembers, 2);
  assert.equal(retention.returningMembers, 1);
  assert.equal(retention.returningRatePct, 50.0);
  assert.equal(retention.active7dMembers, 1);
  assert.equal(retention.avgLoginsPerMember, 2.0);
  assert.equal(retention.onboardingCompleted, 1);

  const dashboardSrc = read('src/components/admin/AdminAnalyticsDashboard.tsx');
  assert.match(dashboardSrc, /admin-conversion-funnel/);
  assert.match(dashboardSrc, /admin-retention-metrics/);
  assert.match(dashboardSrc, /Promo Campaigns \(utm_campaign\)/);
  assert.match(read('src/app/api/auth/magic-link/route.ts'), /event_type:\s*'magic_link'/);
});

test('Daily trend: exact 7d/30d UTC buckets, proportional Pageviews vs Sign-ups bar metrics, and Top Countries Other row', () => {
  const nowMs = Date.parse('2026-12-08T16:43:00Z');
  const buckets7d = analytics.buildUtcDateBuckets('7d', nowMs);
  assert.equal(buckets7d.length, 7);
  assert.equal(buckets7d[0], '2026-12-02');
  assert.equal(buckets7d[6], '2026-12-08');

  const buckets30d = analytics.buildUtcDateBuckets('30d', nowMs);
  assert.equal(buckets30d.length, 30);
  assert.equal(buckets30d[0], '2026-11-09');
  assert.equal(buckets30d[29], '2026-12-08');

  // Build 18 distinct countries totaling 71 pageviews (21 on Dec 7, 50 on Dec 8) + 1 pre-window Dec 1 signup
  const countryCodes18 = [
    'PT', 'US', 'DE', 'CA', 'CH', 'ID', 'HK', 'GR', 'CZ', 'SE',
    'AU', 'ES', 'MY', 'PL', 'FI', 'BE', 'RS', 'NG',
  ];
  const counts18 = [14, 14, 7, 5, 5, 3, 3, 3, 2, 2, 2, 2, 2, 2, 2, 1, 1, 1]; // sum = 71
  const events = [];
  let idx = 0;
  for (let c = 0; c < countryCodes18.length; c++) {
    for (let k = 0; k < counts18[c]; k++) {
      const isDec7 = idx < 21;
      events.push({
        created_at: isDec7 ? '2026-12-07T14:00:00Z' : '2026-12-08T10:00:00Z',
        event_date: isDec7 ? '2026-12-07' : '2026-12-08',
        event_type: 'pageview',
        visitor_hash: `v-${idx}`,
        path: '/en/ledger',
        country_code: countryCodes18[c],
        source_group: 'Reddit',
        source_detail: 'r/soccerbetting',
      });
      idx += 1;
    }
  }
  events.push({
    created_at: '2026-12-08T11:00:00Z',
    event_date: '2026-12-08',
    event_type: 'signup',
    visitor_hash: 'v-new',
    path: '/en/picks',
    country_code: 'PT',
    source_group: 'Direct',
    source_detail: 'magic_link',
  });

  const summary = analytics.aggregateAnalyticsEvents({
    range: '7d',
    nowMs,
    events,
    authSignupTimestampsUtc: ['2026-12-01T18:05:29Z', '2026-12-08T11:00:00Z'],
  });

  assert.equal(summary.dailyTrend.length, 7);
  assert.equal(summary.kpis.totalPageviews, 71);
  assert.equal(summary.kpis.freeSignups, 1);

  const barMetrics = chartMetrics.computeDailyTrendBarMetrics(summary.dailyTrend, 136);
  assert.equal(barMetrics.length, 7);
  const dec2 = barMetrics.find((b) => b.date === '2026-12-02');
  const dec7 = barMetrics.find((b) => b.date === '2026-12-07');
  const dec8 = barMetrics.find((b) => b.date === '2026-12-08');
  assert.equal(dec2.pvHeightPx, 2);
  assert.equal(dec2.suHeightPx, 0);
  assert.equal(dec7.pageviews, 21);
  assert.equal(dec7.pvHeightPx, Math.round((21 / 50) * 136));
  assert.equal(dec8.pageviews, 50);
  assert.equal(dec8.pvHeightPx, 136);
  assert.equal(dec8.signups, 1);
  assert.equal(dec8.suHeightPx, Math.round(136 * 0.78));
  assert.match(dec8.tooltip, /2026-12-08: 50 pageviews, 50 unique, 1 sign-ups/);

  // Top 15 + 1 "Other" row = 16 rows, summing to 71 pageviews and ~100%
  assert.equal(summary.countries.length, 16);
  const otherRow = summary.countries[15];
  assert.equal(otherRow.code, 'OTHER');
  assert.equal(otherRow.name, 'Other');
  assert.equal(otherRow.count, 3);
  const countrySum = summary.countries.reduce((s, r) => s + r.count, 0);
  const pctSum = summary.countries.reduce((s, r) => s + r.pct, 0);
  assert.equal(countrySum, 71);
  assert.ok(Math.abs(pctSum - 100) <= 0.1, `Expected country pct sum ~100, got ${pctSum}`);

  // Regression guard: Tailwind v3 drops bg-[var(--...)]/85 opacity suffixes
  const dashboardSrc = read('src/components/admin/AdminAnalyticsDashboard.tsx');
  assert.match(dashboardSrc, /computeDailyTrendBarMetrics/);
  assert.match(dashboardSrc, /data-testid="daily-trend-pv-bar"/);
  assert.match(dashboardSrc, /data-testid="daily-trend-su-bar"/);
  assert.doesNotMatch(dashboardSrc, /bg-\[var\(--[^\]]+\)\]\/\d+/);
});

test('ANALYTICS_EXCLUDED_EMAILS excludes internal test accounts from KPIs, funnel, retention, GTM, CSV, and collect', async () => {
  const adminIdentity = loadTs('src/lib/auth/adminIdentity.ts');
  assert.deepEqual(
    adminIdentity.parseAnalyticsExcludedEmails({
      ADMIN_EMAILS: '"Admin@Salmo.dev"',
      ANALYTICS_EXCLUDED_EMAILS: 'agunsux@outlook.com, "hello.shinerva@gmail.com", admin@salmo.dev',
    }),
    ['admin@salmo.dev', 'agunsux@outlook.com', 'hello.shinerva@gmail.com']
  );

  assert.equal(
    adminIdentity.isAnalyticsExcludedUser(
      { email: 'Hello.Shinerva@Gmail.Com', app_metadata: {} },
      { ADMIN_EMAILS: 'admin@salmo.dev', ANALYTICS_EXCLUDED_EMAILS: 'hello.shinerva@gmail.com' }
    ),
    true
  );
  assert.equal(
    adminIdentity.isAnalyticsExcludedUser(
      { email: 'organic.user@example.com', app_metadata: {} },
      { ADMIN_EMAILS: 'admin@salmo.dev', ANALYTICS_EXCLUDED_EMAILS: 'hello.shinerva@gmail.com' }
    ),
    false
  );

  const prevDbUrl = process.env.SUPABASE_DB_URL;
  const prevAdmins = process.env.ADMIN_EMAILS;
  const prevExcluded = process.env.ANALYTICS_EXCLUDED_EMAILS;
  process.env.SUPABASE_DB_URL = 'postgres://user:pass@localhost:5432/db';
  process.env.ADMIN_EMAILS = 'admin@salmo.dev';
  process.env.ANALYTICS_EXCLUDED_EMAILS = 'agunsux@outlook.com,hello.shinerva@gmail.com';

  const capturedQueries = [];
  const mockProfiles = [
    {
      user_id: 'u-test',
      email: 'hello.shinerva@gmail.com',
      country_code: 'UNKNOWN',
      city: null,
      ppp_tier: 4,
      device_type: 'desktop',
      discovery_source: 'Direct',
      favorite_market: '1X2',
      experience_level: 'Casual',
      primary_goal: 'Check Accuracy',
      willingness_to_pay: 'T4: Free only',
      login_count: 1,
      last_login_at: '2026-12-06T09:52:01Z',
      onboarding_completed_at: '2026-12-06T09:53:26Z',
      onboarding_skipped: false,
      created_at: '2026-12-06T09:52:01Z',
      updated_at: '2026-12-06T09:53:26Z',
    },
    {
      user_id: 'u-real-old',
      email: 'early.organic@example.com',
      country_code: 'PT',
      city: 'Lisbon',
      ppp_tier: 2,
      device_type: 'mobile',
      discovery_source: 'Reddit',
      favorite_market: 'Asian Handicap',
      experience_level: 'Serious',
      primary_goal: 'Daily Picks',
      willingness_to_pay: 'T2: $10–$20 / 30d',
      login_count: 2,
      last_login_at: new Date().toISOString(),
      onboarding_completed_at: new Date(Date.now() - 4 * 86_400_000).toISOString(),
      onboarding_skipped: false,
      created_at: new Date(Date.now() - 4 * 86_400_000).toISOString(),
      updated_at: new Date().toISOString(),
    },
    {
      user_id: 'u-real-new',
      email: 'today.organic@example.com',
      country_code: 'DE',
      city: 'Berlin',
      ppp_tier: 1,
      device_type: 'desktop',
      discovery_source: 'Reddit',
      favorite_market: 'Over / Under',
      experience_level: 'Weekly Regular',
      primary_goal: 'Daily Picks',
      willingness_to_pay: 'T1: $15–$25 / 30d',
      login_count: 1,
      last_login_at: new Date().toISOString(),
      onboarding_completed_at: new Date().toISOString(),
      onboarding_skipped: false,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    },
  ];

  try {
    const queriesMod = loadTs('src/lib/analytics/analyticsQueries.ts', {
      '@supabase/supabase-js': { createClient: () => ({}) },
      pg: {
        Pool: class MockPool {
          async query(sql, params) {
            capturedQueries.push({ sql, params });
            if (sql.includes('FROM auth.users')) {
              return { rows: [] };
            }
            if (sql.includes('total_pageviews')) {
              return { rows: [{ total_pageviews: 10, unique_visitors: 5, event_signups: 0 }] };
            }
            return { rows: [] };
          }
        },
      },
      './analyticsCore': analytics,
      '@/lib/onboarding/memberProfileService': {
        listAllMemberProfiles: async () => mockProfiles,
      },
      '@/lib/onboarding/gtmAnalytics': loadTs('src/lib/onboarding/gtmAnalytics.ts', {
        '@/lib/analytics/analyticsCore': analytics,
        '@/lib/pppTier': loadTs('src/lib/pppTier.ts'),
      }),
      '@/lib/auth/adminIdentity': adminIdentity,
    });

    const summary7d = await queriesMod.getAdminAnalyticsSummary('7d');
    assert.equal(summary7d.gtm.kpis.totalMembers, 2);
    assert.equal(summary7d.retention.nonAdminMembers, 2);
    assert.equal(summary7d.funnel.onboardingCompleted, 2);
    assert.equal(
      summary7d.gtm.members.some((m) => m.email === 'hello.shinerva@gmail.com'),
      false
    );

    const summary24h = await queriesMod.getAdminAnalyticsSummary('24h');
    assert.equal(summary24h.funnel.onboardingCompleted, 1);

    const authQuery = capturedQueries.find((q) => q.sql.includes('FROM auth.users'));
    assert.ok(authQuery);
    assert.deepEqual(authQuery.params[1], [
      'admin@salmo.dev',
      'agunsux@outlook.com',
      'hello.shinerva@gmail.com',
    ]);

    const csvRoute = loadTs('src/app/api/admin/analytics/members-csv/route.ts', {
      'next/server': { NextResponse: Response },
      '@/lib/auth/adminSession': { getAdminSessionStatus: async () => ({ state: 'authorized' }) },
      '@/lib/auth/adminIdentity': adminIdentity,
      '@/lib/onboarding/memberProfileService': {
        listAllMemberProfiles: async () => mockProfiles,
      },
      '@/lib/onboarding/gtmAnalytics': loadTs('src/lib/onboarding/gtmAnalytics.ts', {
        '@/lib/analytics/analyticsCore': analytics,
        '@/lib/pppTier': loadTs('src/lib/pppTier.ts'),
      }),
    });

    const csvRes = await csvRoute.GET({
      nextUrl: new URL('https://salmo.dev/api/admin/analytics/members-csv'),
    });
    assert.equal(csvRes.status, 200);
    const csvText = await csvRes.text();
    assert.doesNotMatch(csvText, /hello\.shinerva@gmail\.com/);
    assert.match(csvText, /early\.organic@example\.com/);
    assert.match(csvText, /today\.organic@example\.com/);
  } finally {
    process.env.SUPABASE_DB_URL = prevDbUrl;
    process.env.ADMIN_EMAILS = prevAdmins;
    process.env.ANALYTICS_EXCLUDED_EMAILS = prevExcluded;
  }
});

test('Ledger page renders lightweight active-signal CTA linking to /[locale]/picks', () => {
  const ctaSrc = read('src/components/editorial/LedgerActiveSignalsCta.tsx');
  assert.match(ctaSrc, /View Active \+EV Signals — Free Account/);
  assert.match(ctaSrc, /href=\{`\/\$\{locale\}\/picks`\}/);
  assert.match(ctaSrc, /activeSignalCount/);
  assert.doesNotMatch(ctaSrc, /\[var\(--[^\]]+\)\]\/\d+/);

  const ledgerPageSrc = read('src/app/[locale]/ledger/page.tsx');
  assert.match(ledgerPageSrc, /LedgerActiveSignalsCta/);
  assert.match(ledgerPageSrc, /bundle\.upcomingPicks\.length/);
});
