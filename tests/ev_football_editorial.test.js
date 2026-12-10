const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const Module = require('node:module');
const fs = require('node:fs');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const src = path.resolve(__dirname, '../src');
const resolve = Module._resolveFilename;
const offlinePaths = new Set(['@/lib/ledger/ledgerQueries']);
const load = Module._load;
Module._resolveFilename = function (request, ...args) {
  return resolve.call(this, request.startsWith('@/') ? path.join(src, request.slice(2)) : request, ...args);
};
Module._load = function (request, ...args) {
  if (offlinePaths.has(request)) return { listPublishedPickSlugs: async () => [] };
  if (request === '@/components/editorial/LeadCaptureCard') return { LeadCaptureCard: () => null };
  return load.call(this, request, ...args);
};
require.extensions['.ts'] = require.extensions['.tsx'] = (mod, file) => {
  mod._compile(ts.transpileModule(fs.readFileSync(file, 'utf8'), {
    fileName: file,
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true },
  }).outputText, file);
};

const { APP_LOCALES, LOCALE_META } = require('../src/i18n/locales.ts');
const { LAUNCH_BLOG_POSTS, getBlogSections } = require('../src/lib/content/blogPosts.ts');
const { SITE_ORIGIN } = require('../src/lib/seo/metadata.ts');
const { ACTIVE_10_LEAGUES, PUBLIC_PUBLISHED_LEAGUES } = require('../src/lib/leagues/leagueCatalog.ts');
const article = require('../src/app/[locale]/blog/[slug]/page.tsx');
const sitemap = require('../src/app/sitemap.ts').default;
const { findLeagueBySlugOrCode } = require('../src/lib/leagues/leagueCatalog.ts');
const { pilotTrackRecordLabel } = require('../src/i18n/pilotTrackRecord.ts');

test('Phase 7D lists the localized League Two canonical URLs without retiring the P1 archive route', async () => {
  const e3 = findLeagueBySlugOrCode('E3');
  assert.equal(e3.policyTier, 'PILOT_WATCHLIST');
  assert.equal(findLeagueBySlugOrCode('league-two'), e3);
  assert.ok(findLeagueBySlugOrCode('P1'));
  assert.equal(ACTIVE_10_LEAGUES.some(({ code }) => code === 'P1'), false);
  assert.equal(new Set(APP_LOCALES.map(pilotTrackRecordLabel)).size, APP_LOCALES.length);
  const entries = await sitemap();
  for (const locale of APP_LOCALES) {
    const url = `${SITE_ORIGIN}/${locale}/leagues/league-two`;
    const entry = entries.find((row) => row.url === url);
    assert.ok(entry, `Missing ${url}`);
    assert.equal(entry.priority, 0.8);
    assert.equal(Object.keys(entry.alternates.languages).length, APP_LOCALES.length + 1);
  }
});
const slug = 'ev-sports-trading-vs-sp500-and-exprysm';
const post = LAUNCH_BLOG_POSTS[0];
const suffix = `/blog/${slug}`;
const urlFor = (locale) => `${SITE_ORIGIN}/${locale}${suffix}`;

function assertClean(value) {
  if (typeof value === 'string') {
    assert.ok(value.trim());
    assert.doesNotMatch(value, /\[cite:|cite|\{(?:scan|public)\}/i);
  } else {
    Object.values(value).forEach(assertClean);
  }
}

test('newest blog entry has complete native content for every editorial locale', () => {
  assert.equal(post.slug, slug);
  assert.deepEqual(Object.keys(post.meta).sort(), [...APP_LOCALES].sort());
  assert.deepEqual(Object.keys(post.sections).sort(), [...APP_LOCALES].sort());
  const bodyHeadings = new Set();
  for (const locale of APP_LOCALES) {
    const meta = post.meta[locale];
    assert.ok(meta.title && meta.seoTitle && meta.description && meta.excerpt && meta.disclaimer);
    assert.equal(meta.faq.items.length, 3);
    assert.deepEqual(meta.links.map(({ href }) => href), ['/ledger', '/picks', '/tools', '/leagues/serie-b', '/blog/understanding-the-4-football-markets']);
    const sections = getBlogSections(post, locale);
    assert.equal(sections.length, 5);
    assert.ok(sections.every(({ paragraphs }) => paragraphs.length >= 2));
    bodyHeadings.add(sections[0].heading);
    const tables = sections.flatMap(({ table }) => table ? [table] : []);
    assert.deepEqual(tables.map(({ rows }) => rows.length), [4, 6]);
    assert.ok(tables.every(({ rows, headers }) => rows.every((row) => row.length === headers.length)));
    const coverage = tables[1].rows[1][1];
    assert.deepEqual(coverage.match(/\d+/g).map(Number), [ACTIVE_10_LEAGUES.length, PUBLIC_PUBLISHED_LEAGUES.length]);
    assertClean(meta);
    assertClean(sections);
  }
  assert.equal(bodyHeadings.size, APP_LOCALES.length);
});

test('all article routes render localized H1, two tables, links, and visible FAQ matching JSON-LD', async () => {
  for (const locale of APP_LOCALES) {
    const params = Promise.resolve({ locale, slug });
    const html = renderToStaticMarkup(await article.default({ params }));
    const meta = post.meta[locale];
    assert.ok(html.includes(renderToStaticMarkup(React.createElement('span', null, meta.title)).slice(6, -7)));
    assert.equal(html.match(/<table\b/g).length, 2);
    for (const { href } of meta.links) assert.ok(html.includes(`href="/${locale}${href}"`));
    const schemas = Array.from(html.matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/gs), ([, json]) => JSON.parse(json));
    const faq = schemas.find((item) => item['@type'] === 'FAQPage');
    assert.equal(faq.inLanguage, LOCALE_META[locale].hreflang);
    assert.deepEqual(faq.mainEntity.map((item) => [item.name, item.acceptedAnswer.text]), meta.faq.items.map(({ question, answer }) => [question, answer]));
    assert.equal(schemas.find((item) => item['@type'] === 'BlogPosting').headline, meta.title);
  }
});

test('static params, canonical, social metadata, and sitemap alternates cover every editorial locale', async () => {
  const hreflang = Object.fromEntries(APP_LOCALES.map((locale) => [LOCALE_META[locale].hreflang, urlFor(locale)]));
  hreflang['x-default'] = urlFor('en');
  assert.deepEqual(article.generateStaticParams().filter((entry) => entry.slug === slug), APP_LOCALES.map((locale) => ({ locale, slug })));
  const entries = (await sitemap()).filter(({ url }) => url.endsWith(suffix));
  assert.equal(entries.length, APP_LOCALES.length);
  for (const locale of APP_LOCALES) {
    const metadata = await article.generateMetadata({ params: Promise.resolve({ locale, slug }) });
    assert.equal(metadata.title.absolute, post.meta[locale].seoTitle);
    assert.equal(metadata.description, post.meta[locale].description);
    assert.equal(metadata.openGraph.type, 'article');
    assert.equal(metadata.openGraph.url, urlFor(locale));
    assert.equal(metadata.twitter.title, metadata.title.absolute);
    assert.deepEqual(metadata.alternates, { canonical: urlFor(locale), languages: hreflang });
    assert.deepEqual(entries.find(({ url }) => url === urlFor(locale)).alternates.languages, hreflang);
  }
});