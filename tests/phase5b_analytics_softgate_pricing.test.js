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

const analytics = loadTs('src/lib/analytics/analyticsCore.ts');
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

  assert.match(read('src/app/login/page.tsx'), /redirect\('\/en\/login'\)/);
  assert.match(read('src/app/signup/page.tsx'), /redirect\('\/en\/login'\)/);
  assert.match(read('src/app/pricing/page.tsx'), /redirect\('\/en\/pricing'\)/);
});
