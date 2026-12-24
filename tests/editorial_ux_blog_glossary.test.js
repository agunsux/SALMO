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

test('Airy UX: 10-locale exact recursive parity including homeAiry, glossaryPage, blogPage, disclaimerPage', () => {
  const dir = path.join(ROOT, 'src', 'i18n', 'messages');
  const files = fs
    .readdirSync(dir)
    .filter((f) => f.endsWith('.json'))
    .sort();
  assert.equal(files.length, 10);

  const en = JSON.parse(fs.readFileSync(path.join(dir, 'en.json'), 'utf8'));
  const enKeys = collectKeys(en);
  for (const req of [
    'nav.overview',
    'nav.blog',
    'nav.glossary',
    'nav.disclaimer',
    'homeAiry.headline',
    'homeAiry.step1Title',
    'homeAiry.step3Title',
    'homeAiry.independenceTitle',
    'glossaryPage.title',
    'blogPage.title',
    'disclaimerPage.notGamblingTitle',
    'disclaimerPage.zeroAffiliateTitle',
  ]) {
    assert.ok(enKeys.includes(req), `Missing key: ${req}`);
  }
  for (const file of files) {
    const keys = collectKeys(JSON.parse(fs.readFileSync(path.join(dir, file), 'utf8')));
    assert.deepEqual(keys, enKeys, `Locale parity drift in ${file}`);
  }
});

test('Airy UX: Launch Blog (2026-12-01), 12-term Glossary, inline Tooltips & Disclaimer contracts', () => {
  const blogData = fs.readFileSync(path.join(ROOT, 'src', 'lib', 'content', 'blogPosts.ts'), 'utf8');
  for (const slug of [
    'understanding-the-4-football-markets',
    'bankroll-and-risk-management-compounding',
    'independent-analytics-not-a-tipster',
  ]) {
    assert.ok(blogData.includes(`'${slug}'`), `Missing blog slug: ${slug}`);
  }
  assert.match(blogData, /publishDate:\s*'2026-12-01'/);
  assert.doesNotMatch(blogData, /guaranteed win|85% accuracy/i);

  const blogArticle = fs.readFileSync(
    path.join(ROOT, 'src', 'app', '[locale]', 'blog', '[slug]', 'page.tsx'),
    'utf8'
  );
  assert.match(blogArticle, /buildCompareArticleJsonLd/);
  assert.match(blogArticle, /buildBreadcrumbJsonLd/);

  const glossaryData = fs.readFileSync(path.join(ROOT, 'src', 'lib', 'content', 'glossary.ts'), 'utf8');
  for (const termId of [
    'ml',
    'ah',
    'quarter-lines',
    'ou',
    'btts',
    'ev',
    'clv',
    'sharp-vs-soft',
    'devig-fair-odds',
    'unit-staking',
    'five-outcome',
    'sha256-seal',
  ]) {
    assert.ok(glossaryData.includes(`id: '${termId}'`), `Missing glossary entry: ${termId}`);
  }
  assert.match(glossaryData, /DefinedTermSet/);

  for (const rel of [
    ['src', 'components', 'editorial', 'EditorialPicksView.tsx'],
    ['src', 'components', 'editorial', 'EditorialLedgerView.tsx'],
    ['src', 'components', 'editorial', 'MatchProofClient.tsx'],
  ]) {
    const src = fs.readFileSync(path.join(ROOT, ...rel), 'utf8');
    assert.match(src, /TermTooltip/, `TermTooltip not wired in ${rel.join('/')}`);
  }

  const disclaimerSrc = fs.readFileSync(
    path.join(ROOT, 'src', 'app', '[locale]', 'disclaimer', 'page.tsx'),
    'utf8'
  );
  assert.match(disclaimerSrc, /gambleaware\.org/);
  assert.match(disclaimerSrc, /gamcare\.org\.uk/);
  assert.match(disclaimerSrc, /ncpgambling\.org/);
});

test('Airy UX: Desktop Left Sidebar, Mobile Bottom Tab Bar, PWA manifest & sitemap coverage', () => {
  const shellSrc = fs.readFileSync(
    path.join(ROOT, 'src', 'components', 'editorial', 'EditorialShell.tsx'),
    'utf8'
  );
  assert.match(shellSrc, /Primary sidebar navigation/);
  assert.match(shellSrc, /Mobile bottom navigation/);
  assert.match(shellSrc, /safe-area-inset-bottom/);
  assert.match(shellSrc, /salmo_sidebar_collapsed/);

  const manifestSrc = fs.readFileSync(path.join(ROOT, 'src', 'app', 'manifest.ts'), 'utf8');
  assert.match(manifestSrc, /SALMO — Football Intelligence/);
  assert.match(manifestSrc, /display:\s*'standalone'/);
  assert.match(manifestSrc, /theme_color:\s*'#141517'/);
  assert.match(manifestSrc, /background_color:\s*'#141517'/);
  assert.match(manifestSrc, /\/icons\/icon-192x192\.png/);
  assert.ok(fs.existsSync(path.join(ROOT, 'public', 'icon.svg')), 'public/icon.svg must exist');

  const sitemapSrc = fs.readFileSync(path.join(ROOT, 'src', 'app', 'sitemap.ts'), 'utf8');
  assert.match(sitemapSrc, /\/blog/);
  assert.match(sitemapSrc, /LAUNCH_BLOG_POSTS/);
  assert.match(sitemapSrc, /\/glossary/);
  assert.match(sitemapSrc, /\/disclaimer/);
});
