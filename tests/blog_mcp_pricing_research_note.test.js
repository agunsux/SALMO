const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(ROOT, 'src');
const SLUG = 'unified-prediction-market-apis-mcp-fair-pricing';
const SUFFIX = `/blog/${SLUG}`;

const origResolve = Module._resolveFilename;
const origLoad = Module._load;
Module._resolveFilename = function (request, ...args) {
  return origResolve.call(this, request.startsWith('@/') ? path.join(SRC, request.slice(2)) : request, ...args);
};
Module._load = function (request, ...args) {
  if (request === 'server-only') return {};
  if (request === '@/lib/ledger/ledgerQueries') return { listPublishedPickSlugs: async () => [] };
  if (request === '@/lib/ledger/fairPriceQueries') return { getActiveFairPriceSlugsForSitemap: async () => [] };
  if (request === '@/components/editorial/LeadCaptureCard') return { LeadCaptureCard: () => null };
  return origLoad.call(this, request, ...args);
};
require.extensions['.ts'] = require.extensions['.tsx'] = (mod, file) => {
  mod._compile(
    ts.transpileModule(fs.readFileSync(file, 'utf8'), {
      fileName: file,
      compilerOptions: {
        module: ts.ModuleKind.CommonJS,
        target: ts.ScriptTarget.ES2022,
        jsx: ts.JsxEmit.ReactJSX,
        esModuleInterop: true,
      },
    }).outputText,
    file
  );
};

const { APP_LOCALES, LOCALE_META } = require('../src/i18n/locales.ts');
const { LAUNCH_BLOG_POSTS, getLaunchBlogPost, getBlogSections } = require('../src/lib/content/blogPosts.ts');
const { SITE_ORIGIN } = require('../src/lib/seo/metadata.ts');
const blogIndexPage = require('../src/app/[locale]/blog/page.tsx');
const articlePage = require('../src/app/[locale]/blog/[slug]/page.tsx');
const sitemap = require('../src/app/sitemap.ts').default;

function assertCleanValue(val, ctx) {
  if (typeof val === 'string') {
    assert.ok(val.trim().length > 0, `Empty string at ${ctx}`);
    assert.doesNotMatch(val, /\[cite:|cite|\uFFFD|\?\?\?\?/, `Corrupt marker at ${ctx}`);
    assert.doesNotMatch(val, /\b(?:SC0|G1)\b/, `Shadow league leaked at ${ctx}`);
    assert.doesNotMatch(val, /\b(?:B1|SP1|F1|P1)\b/, `Retired league code referenced at ${ctx}`);
  } else if (Array.isArray(val)) {
    val.forEach((item, i) => assertCleanValue(item, `${ctx}[${i}]`));
  } else if (val && typeof val === 'object') {
    for (const [k, v] of Object.entries(val)) assertCleanValue(v, `${ctx}.${k}`);
  }
}

test('MCP pricing research note is complete and clean across all 10 SUPPORTED_LOCALES', () => {
  const post = getLaunchBlogPost(SLUG);
  assert.ok(post, `Missing slug ${SLUG}`);
  assert.deepEqual(Object.keys(post.meta).sort(), [...APP_LOCALES].sort());
  assert.deepEqual(Object.keys(post.sections).sort(), [...APP_LOCALES].sort());
  assert.equal(post.publishDate, '2026-12-26');

  const titles = new Set();
  for (const locale of APP_LOCALES) {
    const meta = post.meta[locale];
    const sections = getBlogSections(post, locale);
    assert.ok(meta.title && meta.seoTitle && meta.description && meta.excerpt && meta.disclaimer);
    assert.equal(meta.faq.items.length, 3, `${locale}: expected 3 FAQ items`);
    assert.deepEqual(
      meta.links.map((l) => l.href),
      ['/ledger', '/b2b', '/picks', '/blog/ev-sports-trading-vs-sp500-and-exprysm'],
      `${locale}: expected internal links`
    );
    assert.equal(sections.length, 4, `${locale}: expected 4 main narrative sections`);
    assert.ok(sections[2].table && sections[2].table.rows.length === 7, `${locale}: snapshot table`);
    assert.ok(sections[3].codeBlock && sections[3].codeBlock.code.includes('https://salmo.dev/api/mcp'));
    assertCleanValue(meta, `${locale}.meta`);
    assertCleanValue(sections, `${locale}.sections`);
    titles.add(meta.title);
  }
  assert.equal(titles.size, APP_LOCALES.length, 'Expected distinct localized titles across all 10 locales');
});

test('Article appears newest-first on /[locale]/blog and renders JSON-LD, canonical, hreflang, and notranslate code', async () => {
  const enIndexHtml = renderToStaticMarkup(await blogIndexPage.default({ params: Promise.resolve({ locale: 'en' }) }));
  const firstPostIdx = enIndexHtml.indexOf(`/en/blog/${SLUG}`);
  const evPostIdx = enIndexHtml.indexOf('/en/blog/ev-sports-trading-vs-sp500-and-exprysm');
  assert.ok(firstPostIdx > 0 && evPostIdx > firstPostIdx, 'MCP research note must render before older posts on /en/blog');

  const hreflang = Object.fromEntries(APP_LOCALES.map((loc) => [LOCALE_META[loc].hreflang, `${SITE_ORIGIN}/${loc}${SUFFIX}`]));
  hreflang['x-default'] = `${SITE_ORIGIN}/en${SUFFIX}`;

  const sitemapEntries = (await sitemap()).filter((entry) => entry.url.endsWith(SUFFIX));
  assert.equal(sitemapEntries.length, APP_LOCALES.length);

  for (const locale of APP_LOCALES) {
    const metadata = await articlePage.generateMetadata({ params: Promise.resolve({ locale, slug: SLUG }) });
    assert.deepEqual(metadata.alternates, { canonical: `${SITE_ORIGIN}/${locale}${SUFFIX}`, languages: hreflang });
    assert.deepEqual(
      sitemapEntries.find((entry) => entry.url === `${SITE_ORIGIN}/${locale}${SUFFIX}`).alternates.languages,
      hreflang
    );

    const html = renderToStaticMarkup(await articlePage.default({ params: Promise.resolve({ locale, slug: SLUG }) }));
    assert.match(html, /translate="no"[^>]*class="notranslate[^"]*"[^>]*><code translate="no" class="notranslate">/);
    assert.ok(html.includes(`href="/${locale}/ledger"`));
    assert.ok(html.includes(`href="/${locale}/b2b"`));
    assert.ok(html.includes('https://salmo.dev/api/mcp'));

    const schemas = Array.from(html.matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/gs), ([, j]) => JSON.parse(j));
    const blogPosting = schemas.find((s) => s['@type'] === 'BlogPosting');
    const faqPage = schemas.find((s) => s['@type'] === 'FAQPage');
    assert.ok(blogPosting, `${locale}: missing BlogPosting JSON-LD`);
    assert.ok(faqPage, `${locale}: missing FAQPage JSON-LD`);
    assert.equal(blogPosting.datePublished, '2026-12-26');
    assert.equal(faqPage.inLanguage, LOCALE_META[locale].hreflang);
    assert.equal(faqPage.mainEntity.length, 3);
  }
});

test('Latest Research Note card is wired via Link on ledger and B2B, excluded from tennis, and i18n keys match across 10 locales', () => {
  const ledgerSrc = fs.readFileSync(path.join(SRC, 'components', 'editorial', 'EditorialLedgerView.tsx'), 'utf8');
  const b2bSrc = fs.readFileSync(path.join(SRC, 'app', '[locale]', 'b2b', 'page.tsx'), 'utf8');
  assert.match(ledgerSrc, /<Link[\s\S]*?href=\{`\/\$\{locale\}\/blog\/unified-prediction-market-apis-mcp-fair-pricing`\}/);
  assert.match(b2bSrc, /<Link[\s\S]*?href=\{`\/\$\{locale\}\/blog\/unified-prediction-market-apis-mcp-fair-pricing`\}/);
  assert.doesNotMatch(ledgerSrc, /<a\s+href="\//);
  assert.doesNotMatch(b2bSrc, /<a\s+href="\//);

  for (const rel of [
    'src/app/[locale]/tennis/page.tsx',
    'src/app/[locale]/tennis/ledger/page.tsx',
    'src/components/tennis/TennisSignalsView.tsx',
    'src/components/tennis/TennisLedgerView.tsx',
  ]) {
    const src = fs.readFileSync(path.join(ROOT, rel), 'utf8');
    assert.doesNotMatch(src, /unified-prediction-market-apis-mcp-fair-pricing|researchNote/, `${rel} must stay isolated`);
  }

  const reqKeys = ['researchNoteEyebrow', 'researchNoteTitle', 'researchNoteSummary', 'researchNoteCta'];
  for (const locale of APP_LOCALES) {
    const file = path.join(SRC, 'i18n', 'messages', `${locale}.json`);
    const raw = fs.readFileSync(file);
    assert.ok(!raw.includes(13), `${locale}.json must be LF only`);
    const ledger = JSON.parse(raw.toString('utf8')).ledger;
    for (const key of reqKeys) {
      assert.ok(typeof ledger[key] === 'string' && ledger[key].trim().length > 0, `${locale}:ledger.${key}`);
      assert.doesNotMatch(ledger[key], /\uFFFD|\?\?\?\?|\[cite:/);
    }
  }
});

test('LAUNCH_BLOG_POSTS keeps EV_BLOG_POST at index 0 while containing new MCP research note', () => {
  assert.equal(LAUNCH_BLOG_POSTS[0].slug, 'ev-sports-trading-vs-sp500-and-exprysm');
  assert.ok(LAUNCH_BLOG_POSTS.some((p) => p.slug === SLUG));
});
