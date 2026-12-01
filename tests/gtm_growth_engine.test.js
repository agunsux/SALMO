const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');

function collectKeys(obj, prefix = '') {
  return Object.keys(obj)
    .sort()
    .flatMap((k) => {
      const v = obj[k];
      const kp = prefix ? `${prefix}.${k}` : k;
      return v && typeof v === 'object' && !Array.isArray(v) ? collectKeys(v, kp) : [kp];
    });
}

test('GTM: all 10 locales maintain exact recursive i18n parity including leadCapture, matchPage, and guides', () => {
  const dir = path.join(ROOT, 'src', 'i18n', 'messages');
  const expectedLocales = ['de', 'en', 'es', 'fr', 'id', 'it', 'pt-br', 'th', 'tr', 'vi'];
  const files = fs
    .readdirSync(dir)
    .filter((f) => f.endsWith('.json'))
    .sort();
  assert.deepEqual(
    files.map((f) => f.replace('.json', '')),
    expectedLocales
  );

  const enData = JSON.parse(fs.readFileSync(path.join(dir, 'en.json'), 'utf8'));
  const enKeys = collectKeys(enData);
  for (const required of [
    'nav.guides',
    'leadCapture.title',
    'leadCapture.modalTitle',
    'leadCapture.ctaEarlyAccess',
    'matchPage.sealTitle',
    'matchPage.verifyBtn',
    'guides.title',
    'guides.tryToolsCta',
  ]) {
    assert.ok(enKeys.includes(required), `Missing required key in en.json: ${required}`);
  }

  for (const file of files) {
    const data = JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8'));
    const keys = collectKeys(data);
    assert.deepEqual(keys, enKeys, `Locale ${file} drifted from en.json key set`);
  }
});

test('GTM: /api/subscribe validation, honeypot bot rejection, rate-limit, and unsubscribe token guards exist', () => {
  const validatorSrc = fs.readFileSync(
    path.join(ROOT, 'src', 'lib', 'gtm', 'subscribeValidation.ts'),
    'utf8'
  );
  const subscribeRoute = fs.readFileSync(
    path.join(ROOT, 'src', 'app', 'api', 'subscribe', 'route.ts'),
    'utf8'
  );
  const unsubscribeRoute = fs.readFileSync(
    path.join(ROOT, 'src', 'app', 'api', 'unsubscribe', 'route.ts'),
    'utf8'
  );

  assert.match(validatorSrc, /BOT_DETECTED/);
  assert.match(validatorSrc, /body\.website/);
  assert.match(validatorSrc, /INVALID_EMAIL/);
  assert.match(validatorSrc, /SlidingWindowRateLimiter/);
  assert.match(validatorSrc, /isValidUnsubscribeToken/);

  assert.match(subscribeRoute, /validateSubscriptionPayload/);
  assert.match(subscribeRoute, /rateLimiter\.allow/);
  assert.match(subscribeRoute, /salmo_subscribers/);
  assert.match(subscribeRoute, /SUPABASE_SERVICE_ROLE_KEY/);

  assert.match(unsubscribeRoute, /isValidUnsubscribeToken/);
  assert.match(unsubscribeRoute, /is_active:\s*false/);
});

test('GTM: 3 evergreen quant guides, match proof page, public proof feed, OG images, and sitemap are wired', () => {
  const guidesSrc = fs.readFileSync(
    path.join(ROOT, 'src', 'lib', 'guides', 'quantGuides.ts'),
    'utf8'
  );
  for (const slug of [
    'asian-handicap-quarter-lines',
    'closing-line-value-clv',
    'sha256-verifiable-ledger',
  ]) {
    assert.ok(guidesSrc.includes(`'${slug}'`), `Missing guide slug: ${slug}`);
  }

  const guidePageSrc = fs.readFileSync(
    path.join(ROOT, 'src', 'app', '[locale]', 'guides', '[slug]', 'page.tsx'),
    'utf8'
  );
  assert.match(guidePageSrc, /buildCompareArticleJsonLd/);
  assert.match(guidePageSrc, /buildCompareFaqJsonLd/);
  assert.match(guidePageSrc, /buildBreadcrumbJsonLd/);

  const matchPageSrc = fs.readFileSync(
    path.join(ROOT, 'src', 'app', '[locale]', 'match', '[pickId]', 'page.tsx'),
    'utf8'
  );
  assert.match(matchPageSrc, /export const dynamic = 'force-dynamic'/);
  assert.match(matchPageSrc, /buildSportsEventJsonLd/);
  assert.match(matchPageSrc, /buildBreadcrumbJsonLd/);

  const proofApiSrc = fs.readFileSync(
    path.join(ROOT, 'src', 'app', 'api', 'public', 'proof', 'route.ts'),
    'utf8'
  );
  assert.match(proofApiSrc, /s-maxage=300/);
  assert.match(proofApiSrc, /latest_sealed_hashes/);

  const ledgerOg = fs.readFileSync(
    path.join(ROOT, 'src', 'app', '[locale]', 'ledger', 'opengraph-image.tsx'),
    'utf8'
  );
  const matchOg = fs.readFileSync(
    path.join(ROOT, 'src', 'app', '[locale]', 'match', '[pickId]', 'opengraph-image.tsx'),
    'utf8'
  );
  assert.match(ledgerOg, /ImageResponse/);
  assert.match(ledgerOg, /SHA-256 VERIFIED · SALMO\.DEV/);
  assert.match(matchOg, /ImageResponse/);
  assert.match(matchOg, /SHA-256 PRE-KICKOFF SEAL/);

  const sitemapSrc = fs.readFileSync(path.join(ROOT, 'src', 'app', 'sitemap.ts'), 'utf8');
  assert.match(sitemapSrc, /QUANT_GUIDES/);
  assert.match(sitemapSrc, /listPublishedPickSlugs/);
  assert.match(sitemapSrc, /\/match\//);
  assert.match(sitemapSrc, /\/guides/);
});

test('GTM: subscriber SQL migration 000016 enforces strict RLS and preserves salmo_picks_ledger', () => {
  const mig = fs.readFileSync(
    path.join(ROOT, 'db', 'migrations', 'ledger', '20261201000016_create_gtm_subscribers.sql'),
    'utf8'
  );
  assert.match(mig, /CREATE TABLE IF NOT EXISTS public\.salmo_subscribers/);
  assert.match(mig, /ENABLE ROW LEVEL SECURITY/);
  assert.match(mig, /REVOKE ALL ON public\.salmo_subscribers FROM PUBLIC, anon, authenticated, service_role/);
  assert.doesNotMatch(mig, /DROP TABLE|TRUNCATE|DELETE FROM/i);
});
