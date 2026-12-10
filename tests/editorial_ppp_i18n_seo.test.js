// tests/editorial_ppp_i18n_seo.test.js
// Automated verification for SALMO Editorial Terracotta UI/UX:
// 1. 4-Tier PPP Fair-Access Pricing Engine & fail-closed anti-arbitrage rules
// 2. Global Odds Format Switcher (Decimal, HK, Indo, Malay, American) & Power/Shin De-Vig
// 3. 10-Language i18n dictionary key parity (zero missing/extra/empty keys)
// 4. Technical SEO hreflang + x-default, Schema.org JSON-LD, and 10-League Catalog integrity

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');

const SRC_ROOT = path.join(__dirname, '..', 'src');

// Resolve Next.js `@/` path alias + omit extension for `.ts` imports
const origResolveFilename = Module._resolveFilename;
Module._resolveFilename = function (request, parent, isMain, options) {
  let mapped = request;
  if (typeof request === 'string' && request.startsWith('@/')) {
    mapped = path.join(SRC_ROOT, request.slice(2));
  }
  try {
    return origResolveFilename.call(this, mapped, parent, isMain, options);
  } catch (err) {
    if (typeof mapped === 'string' && !mapped.endsWith('.ts') && !mapped.endsWith('.json')) {
      const candidate = mapped.startsWith('.') && parent
        ? path.resolve(path.dirname(parent.filename), mapped + '.ts')
        : mapped + '.ts';
      if (fs.existsSync(candidate)) {
        return origResolveFilename.call(this, candidate, parent, isMain, options);
      }
    }
    throw err;
  }
};

require.extensions['.ts'] = function (mod, filename) {
  const content = fs.readFileSync(filename, 'utf8');
  const compiled = ts.transpileModule(content, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
      resolveJsonModule: true,
    },
  });
  mod._compile(compiled.outputText, filename);
};

const {
  getPppPricing,
  detectCountryFromHeaders,
  defaultCountryForLocale,
} = require('../src/lib/pricing/pppEngine.ts');

const {
  decimalToHongKong,
  hongKongToDecimal,
  decimalToIndo,
  indoToDecimal,
  decimalToMalay,
  malayToDecimal,
  decimalToAmerican,
  americanToDecimal,
  formatOdds,
} = require('../src/lib/odds/formatOdds.ts');

const {
  devigPower,
  devigShin3Way,
  calculateEvPct,
  kellyQuarterStakePct,
} = require('../src/lib/odds/devig.ts');

const {
  APP_LOCALES,
  LOCALE_META,
  getDictionary,
  detectLocaleFromAcceptLanguage,
} = require('../src/i18n/locales.ts');

const {
  SITE_ORIGIN,
  resolveSiteOrigin,
  buildHreflangMap,
  buildLocalizedMetadata,
  buildOrganizationJsonLd,
  buildSoftwareAppJsonLd,
  buildLedgerDatasetJsonLd,
  buildFaqJsonLd,
} = require('../src/lib/seo/metadata.ts');

const {
  ACTIVE_10_LEAGUES,
  findLeagueBySlugOrCode,
  getAuditPoliciesForLeague,
} = require('../src/lib/leagues/leagueCatalog.ts');

// ---------------------------------------------------------------------------
// 1. 4-Tier PPP Pricing Engine Tests
// ---------------------------------------------------------------------------

test('PPP engine maps all 4 regional tiers, multipliers, currencies, and local payment rails', () => {
  const us = getPppPricing('US');
  assert.equal(us.tier, 1);
  assert.equal(us.multiplier, 1.0);
  assert.equal(us.proPassUsd, 24.99);
  assert.equal(us.isPppAdjusted, false);

  const it = getPppPricing('IT');
  assert.equal(it.tier, 2);
  assert.equal(it.multiplier, 0.65);
  assert.equal(it.currency, 'EUR');
  assert.equal(it.proPassUsd, 15.99);
  assert.equal(it.isPppAdjusted, true);
  assert.ok(it.paymentMethods.includes('SEPA'));

  const id = getPppPricing('ID');
  assert.equal(id.tier, 3);
  assert.equal(id.multiplier, 0.45);
  assert.equal(id.currency, 'IDR');
  assert.equal(id.proPassUsd, 10.99);
  assert.ok(id.proPassLocalDisplay.includes('Rp'));
  assert.ok(id.paymentMethods.includes('QRIS'));

  const br = getPppPricing('BR');
  assert.equal(br.tier, 3);
  assert.equal(br.currency, 'BRL');
  assert.ok(br.paymentMethods.includes('Pix'));

  const tr = getPppPricing('TR');
  assert.equal(tr.tier, 3);
  assert.equal(tr.currency, 'TRY');

  const vn = getPppPricing('VN');
  assert.equal(vn.tier, 4);
  assert.equal(vn.multiplier, 0.3);
  assert.equal(vn.currency, 'VND');
  assert.equal(vn.proPassUsd, 7.49);
  assert.ok(vn.paymentMethods.includes('VietQR'));

  const ph = getPppPricing('PH');
  assert.equal(ph.tier, 4);
  assert.equal(ph.currency, 'PHP');
});

test('PPP engine fails closed to Tier 1 standard USD pricing for unknown or malformed countries', () => {
  for (const bad of ['ZZ', 'XX', '', null, undefined, '123', 'INDONESIA']) {
    const profile = getPppPricing(bad);
    assert.equal(profile.tier, 1);
    assert.equal(profile.multiplier, 1.0);
    assert.equal(profile.currency, 'USD');
    assert.equal(profile.proPassUsd, 24.99);
    assert.equal(profile.isPppAdjusted, false);
  }
});

test('detectCountryFromHeaders prioritizes Vercel/Cloudflare geo headers and falls back to locale default', () => {
  assert.equal(
    detectCountryFromHeaders((h) => (h === 'x-vercel-ip-country' ? 'id' : null), 'en'),
    'ID'
  );
  assert.equal(
    detectCountryFromHeaders((h) => (h === 'cf-ipcountry' ? 'BR' : null), 'en'),
    'BR'
  );
  assert.equal(detectCountryFromHeaders(() => null, 'tr'), 'TR');
  assert.equal(defaultCountryForLocale('vi'), 'VN');
});

// ---------------------------------------------------------------------------
// 2. Global Odds Format Converter & De-Vig Math Tests
// ---------------------------------------------------------------------------

test('Odds format conversions round-trip cleanly across Decimal, HK, Indo, Malay, and American', () => {
  const samples = [1.5, 1.8, 1.95, 2.0, 2.25, 3.4];
  for (const d of samples) {
    assert.ok(Math.abs(hongKongToDecimal(decimalToHongKong(d)) - d) < 1e-3, `HK roundtrip ${d}`);
    assert.ok(Math.abs(indoToDecimal(decimalToIndo(d)) - d) < 1e-3, `Indo roundtrip ${d}`);
    assert.ok(Math.abs(malayToDecimal(decimalToMalay(d)) - d) < 1e-3, `Malay roundtrip ${d}`);
    assert.ok(Math.abs(americanToDecimal(decimalToAmerican(d)) - d) < 0.02, `American roundtrip ${d}`);
  }

  // Known exact benchmark checks
  assert.equal(formatOdds(1.95, 'decimal'), '1.95');
  assert.equal(formatOdds(1.95, 'hk'), '0.95');
  assert.equal(formatOdds(1.95, 'indo'), '-1.05');
  assert.equal(formatOdds(1.95, 'malay'), '+0.95');
  assert.equal(formatOdds(1.95, 'american'), '-105');
  assert.equal(formatOdds(2.5, 'american'), '+150');
  assert.equal(formatOdds(2.5, 'indo'), '+1.50');
  assert.equal(formatOdds(2.5, 'malay'), '-0.67');
  assert.equal(formatOdds(null, 'decimal'), '—');
  assert.equal(formatOdds(1.0, 'decimal'), '—');
});

test('Power 2-way and Shin 3-way de-vig produce normalized fair probabilities and accurate +EV / 0.25x Kelly', () => {
  const p2 = devigPower([1.95, 1.95]);
  assert.ok(Math.abs(p2.fairProbs[0] - 0.5) < 1e-9);
  assert.ok(Math.abs(p2.fairProbs[1] - 0.5) < 1e-9);
  assert.ok(p2.overroundPct > 2.5 && p2.overroundPct < 2.6);

  const s3 = devigShin3Way([2.1, 3.4, 3.8]);
  const sum3 = s3.fairProbs.reduce((a, b) => a + b, 0);
  assert.ok(Math.abs(sum3 - 1.0) < 1e-9);
  assert.ok(s3.fairProbs[0] > s3.fairProbs[1] && s3.fairProbs[1] > s3.fairProbs[2]);

  const ev = calculateEvPct(0.5, 2.1);
  assert.ok(Math.abs(ev - 5.0) < 1e-9);

  const kelly = kellyQuarterStakePct(0.5, 2.1, 3.0);
  assert.ok(kelly > 1.0 && kelly <= 3.0);
  assert.equal(kellyQuarterStakePct(0.4, 2.0, 3.0), 0);
});

// ---------------------------------------------------------------------------
// 3. 10-Language i18n Dictionary Key Parity Tests
// ---------------------------------------------------------------------------

function collectKeyPaths(obj, prefix = '') {
  const keys = [];
  for (const [k, v] of Object.entries(obj)) {
    const full = prefix ? `${prefix}.${k}` : k;
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      keys.push(...collectKeyPaths(v, full));
    } else {
      keys.push(full);
    }
  }
  return keys.sort();
}

function getAtPath(obj, dotPath) {
  return dotPath.split('.').reduce((acc, part) => (acc ? acc[part] : undefined), obj);
}

test('All 10 i18n dictionaries share exact recursive key parity with en.json and zero empty values', () => {
  assert.deepEqual([...APP_LOCALES], ['en', 'es', 'pt-br', 'id', 'tr', 'it', 'de', 'fr', 'vi', 'th']);

  const baseDict = getDictionary('en');
  const baseKeys = collectKeyPaths(baseDict);
  assert.ok(baseKeys.length >= 100, `Expected comprehensive dictionary (>=100 keys), got ${baseKeys.length}`);

  for (const locale of APP_LOCALES) {
    const dict = getDictionary(locale);
    const keys = collectKeyPaths(dict);
    assert.deepEqual(keys, baseKeys, `Key mismatch in locale '${locale}'`);

    for (const k of keys) {
      const val = getAtPath(dict, k);
      assert.equal(typeof val, 'string', `Expected string at ${locale}.${k}`);
      assert.ok(val.trim().length > 0, `Empty translation string at ${locale}.${k}`);
    }

    // Verify dynamic {country} interpolation placeholder preserved across all 10 locales
    assert.ok(
      dict.pricing.pppBanner.includes('{country}'),
      `Missing {country} placeholder in ${locale}.pricing.pppBanner`
    );
    assert.ok(
      dict.pricing.pppStandard.includes('{country}'),
      `Missing {country} placeholder in ${locale}.pricing.pppStandard`
    );
  }
});

test('Accept-Language locale detection maps global languages accurately', () => {
  assert.equal(detectLocaleFromAcceptLanguage('id-ID,id;q=0.9,en;q=0.8'), 'id');
  assert.equal(detectLocaleFromAcceptLanguage('pt-BR,pt;q=0.9'), 'pt-br');
  assert.equal(detectLocaleFromAcceptLanguage('tr-TR,tr;q=0.9'), 'tr');
  assert.equal(detectLocaleFromAcceptLanguage('th-TH,th;q=0.9'), 'th');
  assert.equal(detectLocaleFromAcceptLanguage('vi-VN,vi;q=0.9'), 'vi');
  assert.equal(detectLocaleFromAcceptLanguage('de-AT,de;q=0.9'), 'de');
  assert.equal(detectLocaleFromAcceptLanguage('ja-JP,ja;q=0.9'), 'en');
});

// ---------------------------------------------------------------------------
// 4. Technical SEO hreflang, JSON-LD & 10-League Catalog Integrity Tests
// ---------------------------------------------------------------------------

test('buildHreflangMap generates all 10 hreflang codes plus x-default', () => {
  const map = buildHreflangMap('/picks');
  assert.equal(Object.keys(map).length, 11);
  for (const locale of APP_LOCALES) {
    const hreflang = LOCALE_META[locale].hreflang;
    assert.equal(map[hreflang], `${SITE_ORIGIN}/${locale}/picks`);
  }
  assert.equal(map['x-default'], `${SITE_ORIGIN}/en/picks`);

  const meta = buildLocalizedMetadata({
    locale: 'pt-br',
    pathSuffix: '/ledger',
    title: 'Ledger Verificado',
    description: 'Audit',
  });
  assert.equal(meta.alternates.canonical, `${SITE_ORIGIN}/pt-br/ledger`);
  assert.equal(meta.alternates.languages['pt-BR'], `${SITE_ORIGIN}/pt-br/ledger`);
  assert.equal(meta.alternates.languages['x-default'], `${SITE_ORIGIN}/en/ledger`);
});

test('resolveSiteOrigin reads NEXT_PUBLIC_SITE_URL and rejects localhost origins', () => {
  const prevSite = process.env.NEXT_PUBLIC_SITE_URL;
  const prevApp = process.env.NEXT_PUBLIC_APP_URL;
  const prevVercel = process.env.VERCEL_PROJECT_PRODUCTION_URL;
  try {
    process.env.NEXT_PUBLIC_SITE_URL = 'https://www.salmo.dev/';
    assert.equal(resolveSiteOrigin(), 'https://www.salmo.dev');

    process.env.NEXT_PUBLIC_SITE_URL = 'http://localhost:3000';
    process.env.NEXT_PUBLIC_APP_URL = 'http://127.0.0.1:3000';
    delete process.env.VERCEL_PROJECT_PRODUCTION_URL;
    assert.equal(resolveSiteOrigin(), 'https://salmo.dev');
  } finally {
    if (prevSite === undefined) delete process.env.NEXT_PUBLIC_SITE_URL;
    else process.env.NEXT_PUBLIC_SITE_URL = prevSite;
    if (prevApp === undefined) delete process.env.NEXT_PUBLIC_APP_URL;
    else process.env.NEXT_PUBLIC_APP_URL = prevApp;
    if (prevVercel === undefined) delete process.env.VERCEL_PROJECT_PRODUCTION_URL;
    else process.env.VERCEL_PROJECT_PRODUCTION_URL = prevVercel;
  }
});

test('Schema.org JSON-LD builders emit valid Organization, SoftwareApplication (PPP), Dataset, and FAQPage payloads', () => {
  const org = buildOrganizationJsonLd();
  assert.equal(org['@type'], 'Organization');
  assert.equal(org.url, SITE_ORIGIN);

  const idPpp = getPppPricing('ID');
  const app = buildSoftwareAppJsonLd(idPpp, 'id');
  assert.equal(app['@type'], 'SoftwareApplication');
  assert.equal(app.inLanguage, 'id');
  assert.equal(app.offers[1].price, '10.99');

  const dataset = buildLedgerDatasetJsonLd('en', 0, 13446);
  assert.equal(dataset['@type'], 'Dataset');
  assert.equal(dataset.isAccessibleForFree, true);
  assert.equal(dataset.url, `${SITE_ORIGIN}/en/ledger`);

  const faq = buildFaqJsonLd(getDictionary('tr'));
  assert.equal(faq['@type'], 'FAQPage');
  assert.equal(faq.mainEntity.length, 4);
  assert.equal(faq.mainEntity[0]['@type'], 'Question');
  assert.equal(faq.mainEntity[0].acceptedAnswer['@type'], 'Answer');
});

test('ACTIVE_10_LEAGUES catalog covers all 10 Phase 7D active leagues and connects to walk-forward edge policies', () => {
  const {
    isLeaguePilot,
    isPocketProductionEligible,
    isPocketPublishedEligible,
  } = require('../src/lib/archive/edgePolicyConfig.ts');

  assert.equal(ACTIVE_10_LEAGUES.length, 10);
  const hd = ACTIVE_10_LEAGUES.filter((l) => l.group === 'HIGH_DISPARITY');
  const pop = ACTIVE_10_LEAGUES.filter((l) => l.group === 'POPULAR');
  assert.equal(hd.length, 8);
  assert.equal(pop.length, 2);

  const activeCodes = new Set(ACTIVE_10_LEAGUES.map((l) => l.code));
  for (const code of ['I1', 'T1', 'E1', 'I2', 'E2', 'E0', 'D1', 'SC0', 'E3', 'G1']) {
    assert.ok(activeCodes.has(code), `Expected ${code} in ACTIVE_10_LEAGUES`);
  }
  for (const retired of ['B1', 'SP1', 'F1', 'P1']) {
    assert.ok(!activeCodes.has(retired), `Retired league ${retired} must not be in ACTIVE_10_LEAGUES`);
    assert.equal(findLeagueBySlugOrCode(retired)?.policyTier, 'ARCHIVED');
  }

  assert.equal(findLeagueBySlugOrCode('serie-a')?.code, 'I1');
  assert.equal(findLeagueBySlugOrCode('I1')?.slug, 'serie-a');
  assert.equal(findLeagueBySlugOrCode('serie-b')?.code, 'I2');
  assert.equal(findLeagueBySlugOrCode('I2')?.policyTier, 'GO');
  assert.equal(findLeagueBySlugOrCode('league-one')?.code, 'E2');
  assert.equal(findLeagueBySlugOrCode('E2')?.policyTier, 'PILOT_WATCHLIST');
  assert.equal(findLeagueBySlugOrCode('super-league-greece')?.code, 'G1');
  assert.equal(findLeagueBySlugOrCode('G1')?.policyTier, 'SHADOW');

  // Strict GO vs PILOT vs SHADOW helpers
  assert.equal(isPocketProductionEligible('I2', 'ML'), true);
  assert.equal(isPocketPublishedEligible('I2', 'ML'), true);
  assert.equal(isLeaguePilot('I2'), false);

  assert.equal(isPocketProductionEligible('E2', 'ML'), false);
  assert.equal(isPocketPublishedEligible('E2', 'ML'), true);
  assert.equal(isLeaguePilot('E2'), true);
  assert.equal(findLeagueBySlugOrCode('league-two')?.code, 'E3');
  assert.equal(isLeaguePilot('E3'), true);
  for (const market of ['ML', 'AH', 'OU25', 'BTTS']) {
    assert.equal(isPocketProductionEligible('E3', market), false);
    assert.equal(isPocketPublishedEligible('E3', market), market === 'ML');
  }

  assert.equal(isPocketProductionEligible('G1', 'ML'), false);
  assert.equal(isPocketPublishedEligible('G1', 'ML'), false);
  assert.equal(isLeaguePilot('G1'), false);

  const serieBPolicies = getAuditPoliciesForLeague('I2');
  assert.ok(serieBPolicies.length >= 3, 'Expected walk-forward edge policies for Serie B (I2)');
  const leagueOnePolicies = getAuditPoliciesForLeague('E2');
  assert.ok(leagueOnePolicies.length >= 3, 'Expected walk-forward edge policies for League One (E2)');
});
