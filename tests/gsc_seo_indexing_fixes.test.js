const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');

const ROOT = path.join(__dirname, '..');
const SRC_ROOT = path.join(ROOT, 'src');

function read(relPath) {
  return fs.readFileSync(path.join(ROOT, relPath), 'utf8');
}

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
      const candidate =
        mapped.startsWith('.') && parent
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

const { buildHreflangMap, buildLocalizedMetadata, SITE_ORIGIN } = require('../src/lib/seo/metadata.ts');

test('SEO metadata helper strips trailing slashes and query/hash fragments for canonical & hreflang', () => {
  const map = buildHreflangMap('/picks/?utm_source=twitter&utm_medium=social#top');
  assert.equal(Object.keys(map).length, 11);
  assert.equal(map.en, `${SITE_ORIGIN}/en/picks`);
  assert.equal(map['pt-BR'], `${SITE_ORIGIN}/pt-br/picks`);
  assert.equal(map['x-default'], `${SITE_ORIGIN}/en/picks`);

  const meta = buildLocalizedMetadata({
    locale: 'id',
    pathSuffix: '/leagues/serie-a/?ref=gsc',
    title: 'Serie A',
    description: 'Audit',
  });
  assert.equal(meta.alternates.canonical, `${SITE_ORIGIN}/id/leagues/serie-a`);
  assert.equal(meta.openGraph.url, `${SITE_ORIGIN}/id/leagues/serie-a`);
});

test('Satori OG image routes use single template-literal text children or explicit display:flex', () => {
  for (const rel of [
    'src/app/[locale]/match/[pickId]/opengraph-image.tsx',
    'src/app/[locale]/ledger/opengraph-image.tsx',
  ]) {
    const src = read(rel);
    // Catch JSX patterns where text/interpolation siblings sit inside a single line of <div> or <span>
    assert.ok(
      !/\{pick\.league_code\}\s*·\s*\{pick\.league_name/.test(src),
      `Multi-node JSX text found in ${rel}`
    );
    assert.ok(
      !/\{pick\.home_team\}\s+vs\s+\{pick\.away_team\}/.test(src),
      `Multi-node home/away JSX text found in ${rel}`
    );
    assert.ok(
      !/formatMarketSelection\([^)]+\)\s*·\s*1\.00 U/.test(src) ||
        /`\$\{formatMarketSelection\([^)]+\)\}\s*·\s*1\.00 U Flat Stake`/.test(src),
      `Market selection line must be single template literal in ${rel}`
    );
    assert.ok(
      !/\+\{Number\(pick\.ev_pct\)\.toFixed\(2\)\}%/.test(src),
      `Multi-node EV% JSX text found in ${rel}`
    );
    assert.ok(
      !/SHA-256 PRE-KICKOFF SEAL:\s*\{pick\.seal_hash/.test(src),
      `Multi-node SHA-256 seal JSX text found in ${rel}`
    );
    assert.ok(
      !/\{overall\.total_settled_bets\}\{' '\}/.test(src),
      `Multi-node settled/pending JSX text found in ${rel}`
    );
    assert.ok(
      !/W \{overall\.wins\}/.test(src),
      `Multi-node W/HW/P/HL/L JSX text found in ${rel}`
    );
  }
});

test('next.config.ts keeps metadata in <head> and enforces X-Robots-Tag noindex on /admin, /api, /auth', () => {
  const cfg = read('next.config.ts');
  assert.match(cfg, /htmlLimitedBots:\s*\/\.\*\//);
  assert.match(cfg, /source:\s*["']\/api\/\(\.\*\)["']/);
  assert.match(cfg, /source:\s*["']\/admin["']/);
  assert.match(cfg, /source:\s*["']\/admin\/:path\*["']/);
  assert.match(cfg, /source:\s*["']\/auth\/:path\*["']/);
  assert.equal((cfg.match(/X-Robots-Tag/g) || []).length >= 4, true);
});

test('Admin layout and middleware enforce noindex on all /admin/* routes', () => {
  const adminLayout = read('src/app/admin/layout.tsx');
  assert.match(adminLayout, /index:\s*false/);
  assert.match(adminLayout, /follow:\s*false/);

  const middleware = read('src/middleware.ts');
  assert.match(middleware, /isAdminPath[\s\S]*?X-Robots-Tag['"],\s*['"]noindex,\s*nofollow/);
  assert.match(middleware, /NextResponse\.redirect\(url,\s*pathname === '\/' \? 308 : 307\)/);
});

test('Sitemap legacy routes /daily-picks and /research declare self-referencing canonicals', () => {
  const dp = read('src/app/daily-picks/layout.tsx');
  assert.match(dp, /canonical:\s*['"]https:\/\/salmo\.dev\/daily-picks['"]/);
  const res = read('src/app/research/layout.tsx');
  assert.match(res, /canonical:\s*['"]https:\/\/salmo\.dev\/research['"]/);
});

test('Legacy blog JSON-LD uses existing /icons/icon-512x512.png instead of 404 /logo.png', () => {
  const blogSlug = read('src/app/blog/[slug]/page.tsx');
  assert.ok(!blogSlug.includes('/logo.png'), 'Must not reference missing /logo.png');
  assert.ok(blogSlug.includes('/icons/icon-512x512.png'));
  assert.ok(fs.existsSync(path.join(ROOT, 'public', 'icons', 'icon-512x512.png')));
});

test('Bare static redirects use permanentRedirect (308) and /picks avoids double redirect hop', () => {
  const picks = read('src/app/picks/page.tsx');
  assert.match(picks, /permanentRedirect\(['"]\/en\/picks['"]\)/);
  assert.ok(!picks.includes('/picks/upcoming'), '/picks must not hop through /picks/upcoming');

  const expectedTargets = [
    ['src/app/picks/upcoming/page.tsx', '/en/picks'],
    ['src/app/login/page.tsx', '/en/login'],
    ['src/app/signup/page.tsx', '/en/login'],
    ['src/app/tennis/page.tsx', '/en/tennis'],
    ['src/app/tennis/ledger/page.tsx', '/en/tennis/ledger'],
    ['src/app/pricing/page.tsx', '/en/pricing'],
  ];
  for (const [rel, target] of expectedTargets) {
    const src = read(rel);
    assert.ok(src.includes(`permanentRedirect('${target}')`), `${rel} must permanentRedirect to ${target}`);
  }
});

test('Dynamic [locale] generateMetadata returns noindex without bogus canonical when entity is missing', () => {
  for (const rel of [
    'src/app/[locale]/match/[pickId]/page.tsx',
    'src/app/[locale]/leagues/[leagueCode]/page.tsx',
    'src/app/[locale]/blog/[slug]/page.tsx',
    'src/app/[locale]/guides/[slug]/page.tsx',
  ]) {
    const src = read(rel);
    assert.match(src, /robots:\s*\{\s*index:\s*false,\s*follow:\s*false\s*\}/, `${rel} must emit noindex on 404`);
  }
});
