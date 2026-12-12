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

const pppTier = loadTs('src/lib/pppTier.ts');
const onboardingConfig = loadTs('src/lib/onboarding/onboardingConfig.ts', {
  '@/lib/pppTier': pppTier,
});
const analyticsCore = loadTs('src/lib/analytics/analyticsCore.ts', {
  './trafficAttribution': loadTs('src/lib/analytics/trafficAttribution.ts'),
});
const gtmAnalytics = loadTs('src/lib/onboarding/gtmAnalytics.ts', {
  '@/lib/analytics/analyticsCore': analyticsCore,
  '@/lib/pppTier': pppTier,
});

test('Q1: AI / LLM is localized and persists as the same analytics and CSV category', () => {
  const { DISCOVERY_SOURCE_OPTIONS, validateOnboardingPayload } = onboardingConfig;
  assert.deepEqual(DISCOVERY_SOURCE_OPTIONS.slice(-2), [
    { value: 'AI / LLM', labelEn: 'AI / LLM (ChatGPT, Gemini, etc.)', labelId: 'AI / LLM (ChatGPT, Gemini, dsb.)' },
    { value: 'Other', labelEn: 'Other', labelId: 'Lainnya' },
  ]);
  const result = validateOnboardingPayload({
    action: 'submit',
    discovery_source: 'AI / LLM',
    favorite_market: 'Asian Handicap',
    experience_level: 'Weekly Regular',
    primary_goal: 'Daily Picks',
    willingness_to_pay: 'T4: Free only',
  }, 4);
  assert.equal(result.ok, true);
  assert.equal(result.action, 'submit');
  assert.equal(result.answers.discovery_source, 'AI / LLM');

  const profile = {
    ...result.answers,
    email: 'member@example.com',
    country_code: 'ID',
    ppp_tier: 4,
    onboarding_completed_at: '2026-12-06T10:00:00Z',
  };
  const [category] = gtmAnalytics.aggregateMemberGtmIntelligence([profile]).q1Discovery;
  assert.equal(category.label, 'AI / LLM');
  assert.equal(category.count, 1);
  const [header, row] = gtmAnalytics.buildMemberProfilesCsv([profile]).split('\r\n');
  assert.equal(row.split(',')[header.split(',').indexOf('discovery_source')], 'AI / LLM');
});

// ---------------------------------------------------------------------------
// 1. PPP Tier Mapping, Geo & Device Detection Tests
// ---------------------------------------------------------------------------

test('pppTier: maps every Tier 1, Tier 2, Tier 3 country accurately and falls back to Tier 4', () => {
  const tier1 = [
    'US', 'GB', 'CA', 'AU', 'NZ', 'CH', 'NO', 'SE', 'DK', 'FI',
    'IE', 'DE', 'FR', 'NL', 'BE', 'AT', 'LU', 'SG', 'JP', 'HK',
  ];
  const tier2 = [
    'ES', 'IT', 'PT', 'PL', 'CZ', 'GR', 'HU', 'SK', 'SI', 'EE',
    'LT', 'LV', 'AE', 'QA', 'SA', 'IL', 'KR', 'TW', 'MX', 'CL', 'UY',
  ];
  const tier3 = [
    'BR', 'MY', 'TH', 'TR', 'PE', 'CO', 'AR', 'ZA', 'RO', 'BG',
    'HR', 'RS', 'CN', 'CR', 'PA',
  ];
  const tier4 = [
    'ID', 'VN', 'PH', 'IN', 'PK', 'BD', 'NG', 'KE', 'GH', 'EG', 'MA',
    'NP', 'ZW', 'UNKNOWN', 'XX', 'T1', '', null, undefined,
  ];

  for (const cc of tier1) {
    assert.equal(pppTier.resolvePppTier(cc), 1, `Expected ${cc} -> Tier 1`);
    assert.equal(pppTier.resolvePppTier(cc.toLowerCase()), 1, `Expected lowercase ${cc} -> Tier 1`);
  }
  for (const cc of tier2) {
    assert.equal(pppTier.resolvePppTier(cc), 2, `Expected ${cc} -> Tier 2`);
  }
  for (const cc of tier3) {
    assert.equal(pppTier.resolvePppTier(cc), 3, `Expected ${cc} -> Tier 3`);
  }
  for (const cc of tier4) {
    assert.equal(pppTier.resolvePppTier(cc), 4, `Expected ${String(cc)} -> Tier 4 fallback`);
  }
});

test('pppTier: normalizes CF-IPCountry, CF-IPCity, User-Agent device type, and dynamic WTP options', () => {
  assert.equal(pppTier.normalizeMemberCountryCode('id'), 'ID');
  assert.equal(pppTier.normalizeMemberCountryCode('T1'), 'UNKNOWN');
  assert.equal(pppTier.normalizeMemberCountryCode('XX'), 'UNKNOWN');
  assert.equal(pppTier.normalizeMemberCountryCode(null), 'UNKNOWN');

  assert.equal(pppTier.normalizeCity('S%C3%A3o%20Paulo'), 'São Paulo');
  assert.equal(pppTier.normalizeCity('Jakarta\r\n'), 'Jakarta');
  assert.equal(pppTier.normalizeCity('   '), null);

  assert.equal(
    pppTier.detectDeviceType('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Mobile/15E148'),
    'mobile'
  );
  assert.equal(
    pppTier.detectDeviceType('Mozilla/5.0 (iPad; CPU OS 18_0 like Mac OS X) AppleWebKit/605.1.15'),
    'tablet'
  );
  assert.equal(
    pppTier.detectDeviceType('Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0.0.0 Safari/537.36'),
    'desktop'
  );

  for (const tier of [1, 2, 3, 4]) {
    const opts = pppTier.getWtpOptionsForTier(tier);
    assert.equal(opts.length, 5, `Tier ${tier} must have 5 WTP options`);
    assert.equal(opts[0].label, 'Free only');
    assert.equal(opts[0].isPaid, false);
    assert.equal(opts[0].value, `T${tier}: Free only`);
    assert.equal(opts.filter((o) => o.isPaid).length, 4);
  }

  assert.equal(pppTier.getWtpOptionsForTier(1)[2].label, '$15–$25 / 30d');
  assert.equal(pppTier.getWtpOptionsForTier(2)[2].label, '$10–$20 / 30d');
  assert.equal(pppTier.getWtpOptionsForTier(3)[2].label, '$8–$15 / 30d');
  assert.equal(pppTier.getWtpOptionsForTier(4)[2].label, '$5–$10 / 30d');

  assert.equal(pppTier.isPaidWtpChoice('T4: Free only'), false);
  assert.equal(pppTier.isPaidWtpChoice('T4: $5–$10 / 30d'), true);
});

// ---------------------------------------------------------------------------
// 2. Onboarding Validation & EN/ID Copy Tests
// ---------------------------------------------------------------------------

test('onboardingConfig: validates Q1-Q5 strictly against server PPP tier and supports EN/ID copy', () => {
  const valid = onboardingConfig.validateOnboardingPayload(
    {
      discovery_source: 'Reddit',
      favorite_market: 'Asian Handicap',
      experience_level: 'Serious (Value / CLV)',
      primary_goal: 'Check Accuracy & Ledger',
      willingness_to_pay: '$5-$10 / 30d', // ASCII hyphen tolerated & canonicalized
    },
    4
  );
  assert.equal(valid.ok, true);
  assert.equal(valid.action, 'submit');
  assert.equal(valid.answers.willingness_to_pay, 'T4: $5–$10 / 30d');

  // Spoofing Tier 4 price on a Tier 1 server profile must fail
  const spoofed = onboardingConfig.validateOnboardingPayload(
    {
      discovery_source: 'Reddit',
      favorite_market: 'Asian Handicap',
      experience_level: 'Serious (Value / CLV)',
      primary_goal: 'Daily Picks',
      willingness_to_pay: '$5–$10 / 30d',
    },
    1
  );
  assert.equal(spoofed.ok, false);
  assert.equal(spoofed.status, 400);

  const skip = onboardingConfig.validateOnboardingPayload({ action: 'skip' }, 2);
  assert.deepEqual(skip, { ok: true, action: 'skip' });

  const enCopy = onboardingConfig.getOnboardingCopy('en');
  const idCopy = onboardingConfig.getOnboardingCopy('id');
  assert.equal(enCopy.skip, 'Skip for now');
  assert.equal(idCopy.skip, 'Lewati dulu');
  assert.match(idCopy.questions.discovery_source, /SALMO/);
});

// ---------------------------------------------------------------------------
// 3. Onboarding API Route (GET / POST Submit / POST Skip / 401 Auth)
// ---------------------------------------------------------------------------

test('API /api/onboarding: enforces 401 unauthenticated, returns dynamic PPP options, and handles submit & skip', async () => {
  let authedUser = null;
  let storedProfile = null;
  let saveCalls = 0;
  let skipCalls = 0;

  const route = loadTs('src/app/api/onboarding/route.ts', {
    'next/server': {
      NextResponse: {
        json: (body, init = {}) =>
          new Response(JSON.stringify(body), {
            status: init.status || 200,
            headers: { 'content-type': 'application/json', ...(init.headers || {}) },
          }),
      },
    },
    '@/lib/auth/supabaseServer': {
      currentMember: async () => authedUser,
    },
    '@/lib/auth/adminIdentity': loadTs('src/lib/auth/adminIdentity.ts'),
    '@/lib/pppTier': pppTier,
    '@/lib/onboarding/onboardingConfig': onboardingConfig,
    '@/lib/onboarding/memberProfileService': {
      ensureMemberProfile: async (ctx) => {
        if (!storedProfile) {
          storedProfile = {
            user_id: ctx.userId,
            email: ctx.email,
            country_code: ctx.countryCode,
            city: ctx.city,
            ppp_tier: ctx.pppTier,
            device_type: ctx.deviceType,
            onboarding_completed_at: null,
            onboarding_skipped: false,
            login_count: 1,
          };
        }
        return storedProfile;
      },
      saveMemberOnboardingAnswers: async (_ctx, answers) => {
        saveCalls += 1;
        storedProfile = {
          ...storedProfile,
          ...answers,
          onboarding_completed_at: '2026-12-06T10:00:00.000Z',
          onboarding_skipped: false,
        };
        return storedProfile;
      },
      markMemberOnboardingSkipped: async () => {
        skipCalls += 1;
        storedProfile = {
          ...storedProfile,
          onboarding_skipped: true,
        };
        return storedProfile;
      },
    },
  });

  const makeReq = (body, headers = {}) => ({
    headers: new Headers(headers),
    json: async () => body,
  });

  // Unauthenticated GET & POST -> 401
  const unauthGet = await route.GET(makeReq(null));
  assert.equal(unauthGet.status, 401);
  assert.match(unauthGet.headers.get('cache-control'), /private, no-store/);

  const unauthPost = await route.POST(makeReq({ action: 'skip' }));
  assert.equal(unauthPost.status, 401);

  // Admin account skips onboarding automatically without creating a pending survey
  authedUser = {
    id: 'u-admin',
    email: 'admin@salmo.dev',
    app_metadata: { role: 'admin' },
  };
  const adminGetRes = await route.GET(makeReq(null, { 'cf-ipcountry': 'ID' }));
  assert.equal(adminGetRes.status, 200);
  assert.match(adminGetRes.headers.get('cache-control'), /private, no-store/);
  const adminGetJson = await adminGetRes.json();
  assert.equal(adminGetJson.ok, true);
  assert.equal(adminGetJson.needsOnboarding, false);
  assert.equal(adminGetJson.isAdmin, true);

  // Authenticated Indonesian mobile user -> Tier 4, needsOnboarding = true
  authedUser = { id: 'u-1', email: 'member@salmo.dev' };
  const getRes = await route.GET(
    makeReq(null, {
      'cf-ipcountry': 'ID',
      'cf-ipcity': 'Jakarta',
      'user-agent': 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Mobile/15E148',
    })
  );
  assert.equal(getRes.status, 200);
  const getJson = await getRes.json();
  assert.equal(getJson.ok, true);
  assert.equal(getJson.needsOnboarding, true);
  assert.equal(getJson.pppTier, 4);
  assert.equal(getJson.countryCode, 'ID');
  assert.equal(getJson.deviceType, 'mobile');
  assert.equal(getJson.wtpOptions.length, 5);
  assert.equal(getJson.wtpOptions[2].value, 'T4: $5–$10 / 30d');

  // Invalid tier option rejected with 400
  const badSubmit = await route.POST(
    makeReq({
      discovery_source: 'Reddit',
      favorite_market: 'Asian Handicap',
      experience_level: 'Casual / Beginner',
      primary_goal: 'Daily Picks',
      willingness_to_pay: 'T1: $25–$45 / 30d',
    })
  );
  assert.equal(badSubmit.status, 400);
  assert.equal(saveCalls, 0);

  // Valid submit -> 200, persists answers, subsequent GET returns needsOnboarding = false
  const okSubmit = await route.POST(
    makeReq({
      discovery_source: 'Reddit',
      favorite_market: 'Asian Handicap',
      experience_level: 'Serious (Value / CLV)',
      primary_goal: 'Check Accuracy & Ledger',
      willingness_to_pay: 'T4: $5–$10 / 30d',
    })
  );
  assert.equal(okSubmit.status, 200);
  const okJson = await okSubmit.json();
  assert.equal(okJson.ok, true);
  assert.equal(okJson.needsOnboarding, false);
  assert.equal(okJson.willingnessToPay, 'T4: $5–$10 / 30d');
  assert.equal(saveCalls, 1);

  const afterSubmitGet = await route.GET(makeReq(null));
  const afterSubmitJson = await afterSubmitGet.json();
  assert.equal(afterSubmitJson.needsOnboarding, false);

  // New user skip flow -> 200, onboardingSkipped = true, subsequent GET returns needsOnboarding = false
  storedProfile = null;
  authedUser = { id: 'u-2', email: 'skipper@salmo.dev' };
  const skipRes = await route.POST(
    makeReq({ action: 'skip' }, { 'cf-ipcountry': 'US' })
  );
  assert.equal(skipRes.status, 200);
  const skipJson = await skipRes.json();
  assert.equal(skipJson.ok, true);
  assert.equal(skipJson.onboardingSkipped, true);
  assert.equal(skipJson.needsOnboarding, false);
  assert.equal(skipCalls, 1);

  const afterSkipGet = await route.GET(makeReq(null));
  assert.equal((await afterSkipGet.json()).needsOnboarding, false);
});

// ---------------------------------------------------------------------------
// 4. Admin CSV Export Protection & OWASP Formula-Injection Sanitization
// ---------------------------------------------------------------------------

test('Admin CSV export: enforces admin-only access and neutralizes spreadsheet formula injection', async () => {
  let state = 'unauthenticated';
  let dbReads = 0;

  const sampleProfiles = [
    {
      user_id: 'u-1',
      email: 'admin@salmo.dev',
      country_code: 'ID',
      city: '=CMD("calc")',
      ppp_tier: 4,
      device_type: 'desktop',
      discovery_source: 'Reddit',
      favorite_market: 'Asian Handicap',
      experience_level: 'Data / Quant Analyst',
      primary_goal: 'Check Accuracy & Ledger',
      willingness_to_pay: 'T4: $5–$10 / 30d',
      login_count: 3,
      last_login_at: '2026-12-06T09:00:00.000Z',
      onboarding_completed_at: '2026-12-06T09:05:00.000Z',
      onboarding_skipped: false,
      created_at: '2026-12-06T08:00:00.000Z',
      updated_at: '2026-12-06T09:05:00.000Z',
    },
    {
      user_id: 'u-2',
      email: '+evil@example.com',
      country_code: 'US',
      city: '@SUM(A1:A2), NY',
      ppp_tier: 1,
      device_type: 'mobile',
      discovery_source: 'Telegram',
      favorite_market: 'Over / Under',
      experience_level: 'Casual / Beginner',
      primary_goal: 'Daily Picks',
      willingness_to_pay: 'T1: Free only',
      login_count: 1,
      last_login_at: '2026-12-06T08:30:00.000Z',
      onboarding_completed_at: '2026-12-06T08:35:00.000Z',
      onboarding_skipped: false,
      created_at: '2026-12-06T08:30:00.000Z',
      updated_at: '2026-12-06T08:35:00.000Z',
    },
  ];

  class MockNextResponse extends Response {
    static json(body, init = {}) {
      return new Response(JSON.stringify(body), {
        status: init.status || 200,
        headers: { 'content-type': 'application/json', ...(init.headers || {}) },
      });
    }
  }

  const csvRoute = loadTs('src/app/api/admin/analytics/members-csv/route.ts', {
    'next/server': { NextResponse: MockNextResponse },
    '@/lib/auth/adminSession': { getAdminSessionStatus: async () => ({ state }) },
    '@/lib/auth/adminIdentity': loadTs('src/lib/auth/adminIdentity.ts'),
    '@/lib/onboarding/memberProfileService': {
      listAllMemberProfiles: async () => {
        dbReads += 1;
        return sampleProfiles;
      },
    },
    '@/lib/onboarding/gtmAnalytics': gtmAnalytics,
  });

  // Query param auth rejected even before session check
  const queryKeyRes = await csvRoute.GET({
    nextUrl: new URL('https://salmo.dev/api/admin/analytics/members-csv?key=abc'),
  });
  assert.equal(queryKeyRes.status, 401);
  assert.equal(dbReads, 0);

  // Unauthenticated -> 401
  const req = { nextUrl: new URL('https://salmo.dev/api/admin/analytics/members-csv') };
  assert.equal((await csvRoute.GET(req)).status, 401);
  assert.equal(dbReads, 0);

  // Non-admin -> 403
  state = 'forbidden';
  const denied = await csvRoute.GET(req);
  assert.equal(denied.status, 403);
  assert.match(denied.headers.get('cache-control'), /private, no-store/);
  assert.equal(dbReads, 0);

  // Admin -> 200 CSV with formula injection neutralized
  state = 'authorized';
  const ok = await csvRoute.GET(req);
  assert.equal(ok.status, 200);
  assert.match(ok.headers.get('content-type'), /text\/csv/);
  assert.match(ok.headers.get('content-disposition'), /attachment; filename="salmo-member-profiles-/);
  assert.equal(dbReads, 1);

  const csvBody = await ok.text();
  assert.match(csvBody, /^email,country_code,city,ppp_tier,device_type,/);
  // Dangerous leading =, +, @ must be prefixed with single quote `'`
  assert.ok(csvBody.includes(`"'=CMD(""calc"")"`), 'Must neutralize = formula injection');
  assert.ok(csvBody.includes("'+evil@example.com"), 'Must neutralize + formula injection');
  assert.ok(csvBody.includes(`"'@SUM(A1:A2), NY"`), 'Must neutralize @ formula injection and quote comma');

  assert.equal(gtmAnalytics.sanitizeCsvCell('-1+1'), "'-1+1");
  assert.equal(gtmAnalytics.sanitizeCsvCell('\t=1+1'), `"'	=1+1"`);
});

// ---------------------------------------------------------------------------
// 5. GTM Intelligence Aggregation & Guardrail Integrity Checks
// ---------------------------------------------------------------------------

test('gtmAnalytics: aggregates KPIs, Q1-Q4 distributions, countries, PPP tiers, and WTP per tier', () => {
  const summary = gtmAnalytics.aggregateMemberGtmIntelligence([
    {
      user_id: 'u-1',
      email: 'a@salmo.dev',
      country_code: 'ID',
      city: 'Jakarta',
      ppp_tier: 4,
      device_type: 'mobile',
      discovery_source: 'Reddit',
      favorite_market: 'Asian Handicap',
      experience_level: 'Serious (Value / CLV)',
      primary_goal: 'Check Accuracy & Ledger',
      willingness_to_pay: 'T4: $5–$10 / 30d',
      login_count: 4,
      last_login_at: '2026-12-06T10:00:00Z',
      onboarding_completed_at: '2026-12-06T09:00:00Z',
      onboarding_skipped: false,
      created_at: '2026-12-06T08:00:00Z',
      updated_at: '2026-12-06T10:00:00Z',
    },
    {
      user_id: 'u-2',
      email: 'b@salmo.dev',
      country_code: 'US',
      city: 'Austin',
      ppp_tier: 1,
      device_type: 'desktop',
      discovery_source: 'Reddit',
      favorite_market: 'Over / Under',
      experience_level: 'Weekly Regular',
      primary_goal: 'Daily Picks',
      willingness_to_pay: 'T1: Free only',
      login_count: 2,
      last_login_at: '2026-12-06T11:00:00Z',
      onboarding_completed_at: '2026-12-06T11:05:00Z',
      onboarding_skipped: false,
      created_at: '2026-12-06T11:00:00Z',
      updated_at: '2026-12-06T11:05:00Z',
    },
    {
      user_id: 'u-3',
      email: 'c@salmo.dev',
      country_code: 'ID',
      city: 'Bandung',
      ppp_tier: 4,
      device_type: 'mobile',
      discovery_source: null,
      favorite_market: null,
      experience_level: null,
      primary_goal: null,
      willingness_to_pay: null,
      login_count: 1,
      last_login_at: '2026-12-06T07:00:00Z',
      onboarding_completed_at: null,
      onboarding_skipped: true,
      created_at: '2026-12-06T07:00:00Z',
      updated_at: '2026-12-06T07:00:00Z',
    },
  ]);

  assert.equal(summary.kpis.totalMembers, 3);
  assert.equal(summary.kpis.completedOnboarding, 2);
  assert.equal(summary.kpis.skippedOnboarding, 1);
  assert.equal(summary.kpis.pendingOnboarding, 0);
  assert.equal(summary.kpis.completionRatePct, 66.7);
  assert.equal(summary.kpis.topCountry.code, 'ID');
  assert.equal(summary.kpis.topAcquisitionChannel.label, 'Reddit');
  assert.equal(summary.kpis.wtpRespondents, 2);
  assert.equal(summary.kpis.willingToPayCount, 1);
  assert.equal(summary.kpis.willingToPayPct, 50);

  const tier4Wtp = summary.wtpByTier.find((t) => t.tier === 4);
  assert.equal(tier4Wtp.totalRespondents, 1);
  assert.equal(tier4Wtp.paidPct, 100);
  const tier4Selected = tier4Wtp.options.find((o) => o.label === '$5–$10 / 30d');
  assert.equal(tier4Selected.count, 1);

  const tier1Wtp = summary.wtpByTier.find((t) => t.tier === 1);
  assert.equal(tier1Wtp.totalRespondents, 1);
  assert.equal(tier1Wtp.paidPct, 0);

  // Ordered by last_login_at DESC
  assert.equal(summary.members[0].email, 'b@salmo.dev');
});

test('Migration & Wiring Guardrails: RLS migration exists, ledger untouched, callback & shell wired', () => {
  const sql = read('db/migrations/ledger/20261206000019_create_salmo_member_profiles.sql');
  assert.match(sql, /CREATE TABLE IF NOT EXISTS public\.salmo_member_profiles/);
  assert.match(sql, /ENABLE ROW LEVEL SECURITY/);
  assert.match(sql, /auth\.uid\(\) = user_id/);
  assert.match(sql, /TO service_role/);
  assert.doesNotMatch(sql, /ALTER TABLE\s+public\.salmo_picks_ledger/i);
  assert.doesNotMatch(sql, /UPDATE\s+public\.salmo_picks_ledger/i);

  const callbackSrc = read('src/app/auth/callback/route.ts');
  assert.match(callbackSrc, /recordMemberLogin/);
  assert.match(callbackSrc, /extractGeoAndDeviceFromHeaders/);

  const shellSrc = read('src/components/editorial/EditorialShell.tsx');
  assert.match(shellSrc, /OnboardingSurveyModal/);
});
