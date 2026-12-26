const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const read = p => fs.readFileSync(p, 'utf8');
function load(file, mocks = {}) {
  const js = ts.transpileModule(read(file), { fileName: file, compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true,
  } }).outputText;
  const m = { exports: {} };
  const resolve = id => {
    if (Object.hasOwn(mocks, id)) return mocks[id];
    const local = id.startsWith('@/') ? `src/${id.slice(2)}` : id.startsWith('.') ? path.join(path.dirname(file), id) : null;
    if (local) {
      if (local.endsWith('.json')) return JSON.parse(read(local));
      if (fs.existsSync(local + '.ts')) return load(local + '.ts', mocks);
      if (fs.existsSync(local + '.tsx')) return load(local + '.tsx', mocks);
      if (fs.existsSync(local + '.json')) return JSON.parse(read(local + '.json'));
    }
    return require(id);
  };
  new Function('require', 'module', 'exports', js)(resolve, m, m.exports);
  return m.exports;
}
const fair = load('src/lib/markets/fairPrice.ts');
const uncertainty = load('src/lib/ledger/uncertainty.ts');
const locales = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];

test('MemberSlate forwards optional radarCount without dropping the empty-slate Radar CTA', () => {
  const { MemberSlate } = load('src/components/editorial/MemberAccess.tsx', {
    'next/link': { default: ({ children, ...props }) => React.createElement('a', props, children), __esModule: true },
    './EditorialPicksView': { EditorialPicksView: ({ radarCount }) => React.createElement('output', null, radarCount) },
  });
  const props = { locale: 'en', dict: JSON.parse(read('src/i18n/messages/en.json')), picks: [], member: false, settledByLeague: {} };
  assert.match(renderToStaticMarkup(React.createElement(MemberSlate, { ...props, radarCount: 17 })), /<output>17<\/output>/);
  assert.match(renderToStaticMarkup(React.createElement(MemberSlate, props)), /<output>0<\/output>/);
  assert.match(read('src/components/editorial/EditorialPicksView.tsx'), /radarCount=\{radarCount\}/);
  assert.match(read('src/components/editorial/NoSignalMarketIntelligence.tsx'), /href=\{`\/\$\{locale\}\/radar`\}[\s\S]*?\{radarCount\}/);
});

test('neutral matte charcoal covers public dark surfaces and PWA without changing light tokens or logo geometry', () => {
  const tokens = read('src/styles/tokens.css');
  assert.match(tokens, /--bg-canvas: #141517;/);
  assert.match(tokens, /--bg-surface: #1C1E21;/);
  assert.match(tokens, /--bg-elevated: #24272B;/);
  assert.match(tokens, /--border-hairline: #303339;/);
  assert.match(tokens, /--border-strong: #3F434A;/);
  const { execFileSync } = require('node:child_process');
  for (const file of ['src/styles/tokens.css', 'src/app/globals.css']) {
    const baseline = execFileSync('git', ['show', `HEAD:${file}`], { encoding: 'utf8' });
    const lightBlock = text => text.slice(text.indexOf('/* Mineral Paper'), text.indexOf('\n}', text.indexOf('/* Mineral Paper')) + 2);
    assert.equal(lightBlock(read(file)), lightBlock(baseline), file);
  }
  assert.match(read('src/app/manifest.ts'), /background_color: '#141517',\s*theme_color: '#141517'/);
  assert.match(read('src/app/layout.tsx'), /themeColor: '#141517'/);
  const visit = folder => {
    for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
      if (entry.name === 'api') continue;
      const file = path.join(folder, entry.name);
      if (entry.isDirectory()) visit(file);
      else if (/\.(tsx?|css)$/.test(file)) {
        assert.doesNotMatch(read(file), /bg-\[#0B100E\]|#131712/i, file);
        assert.doesNotMatch(read(file), /(?:bg|via|to|from|border)-\[var\(--[\w-]+\)\]\/\d+/, file);
      }
    }
  };
  visit('src/app'); visit('src/components');
  // Translation attributes may change the shared logo JSX, but never its geometry or styling.
  for (const file of ['src/components/brand/SalmoBrandLogo.module.css', 'public/brand/salmo-symbol-dark.svg']) {
    assert.equal(read(file).replace(/\r\n/g, '\n'), execFileSync('git', ['show', `HEAD:${file}`], { encoding: 'utf8' }).replace(/\r\n/g, '\n'), file);
  }
});

test('source copy is UTF-8 without replacement characters, translated brand names or minimum-odds typos', () => {
  function visit(folder) {
    for (const entry of fs.readdirSync(folder, { withFileTypes: true })) {
      const file = path.join(folder, entry.name);
      if (entry.isDirectory()) visit(file);
      else {
        const data = fs.readFileSync(file);
        if (data.includes(0)) continue;
        const text = new TextDecoder('utf-8', { fatal: true }).decode(data);
        assert.doesNotMatch(text, /PSALM|mini\s+playable|\uFFFD/i, file);
      }
    }
  }
  visit('src');
});

test('all ten dictionaries preserve baseline keys, interpolation, URLs and valid localized Radar copy', () => {
  const { execFileSync } = require('node:child_process');
  const flatten = (value, prefix = '', out = {}) => {
    for (const [key, child] of Object.entries(value)) {
      const name = prefix ? `${prefix}.${key}` : key;
      if (child !== null && typeof child === 'object') flatten(child, name, out);
      else out[name] = child;
    }
    return out;
  };
  const en = flatten(JSON.parse(read('src/i18n/messages/en.json')));
  for (const locale of locales) {
    const file = `src/i18n/messages/${locale}.json`;
    const raw = fs.readFileSync(file);
    assert.ok(!raw.includes(13), `${file}: LF only`);
    assert.notEqual(raw[0], 0xef, `${file}: no UTF-8 BOM`);
    const dictionary = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(raw));
    const current = flatten(dictionary);
    const baseline = flatten(JSON.parse(execFileSync('git', ['show', `HEAD:${file}`], { encoding: 'utf8' })));
    assert.deepEqual(Object.keys(current).sort(), Object.keys(en).sort(), file);
    for (const [key, baseValue] of Object.entries(baseline)) {
      assert.ok(Object.hasOwn(current, key), `${file}: missing baseline key ${key}`);
      const protectedParts = text => text.match(/\{\{?[^{}]+\}\}?|https?:\/\/[^\s"<>]+/g) ?? [];
      assert.deepEqual(protectedParts(current[key]), protectedParts(baseValue), `${file}:${key}`);
    }
    for (const [key, value] of Object.entries(current)) {
      assert.equal(typeof value, 'string', `${file}:${key}`);
      assert.ok(value.trim(), `${file}:${key}`);
    }
    for (const key of ['radarNav', 'radarTitle', 'radarDescription', 'fixturesMonitored', 'auditUnavailable']) {
      assert.doesNotMatch(dictionary.phase11[key], /\?|\uFFFD/, `${file}:phase11.${key}`);
    }
    assert.doesNotMatch(dictionary.phase11.picksRadarLink, /\p{L}\?\p{L}|\?{2,}/u, file);
  }
  assert.equal(JSON.parse(read('src/i18n/messages/es.json')).matchPage.viewProofLink, 'Página de verificación →');
});

test('technical data expressions are protected without changing native option content models', () => {
  const files = [
    'editorial/EditorialPicksView', 'editorial/EditorialLedgerView', 'editorial/FairPriceRadar',
    'editorial/BookieOddsChecker', 'editorial/PickSealDrawer', 'editorial/MatchProofClient',
    'ledger/UpcomingPicksBoard', 'ledger/VerifiedLedgerBoard', 'ledger/SettledLedgerRows', 'tennis/TennisSignalsView',
    'tennis/TennisLedgerView', 'tennis/TennisSealDrawer',
  ].map(file => `src/components/${file}.tsx`);
  files.push('src/app/[locale]/fixtures/[slug]/page.tsx', 'src/app/[locale]/match/[pickId]/page.tsx');
  const delegatedViews = new Set([
    'src/components/editorial/EditorialLedgerView.tsx',
    'src/components/ledger/VerifiedLedgerBoard.tsx',
  ]);
  for (const file of files) {
    const source = ts.createSourceFile(file, read(file), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
    let count = 0;
    function visit(node) {
      if (ts.isJsxElement(node) && node.openingElement.tagName.getText(source) === 'option') {
        assert.ok(!node.children.some(child => ts.isJsxElement(child)), `${file}: options must remain text-only`);
      }
      if (ts.isJsxExpression(node) && node.expression && ts.isJsxElement(node.parent)
        && /^(?:(?:p|pick|fixture)\.(?:home_team|away_team|player_a|player_b|league_code|seal_hash|seal_payload|soft_book|best_bookmaker)(?:\b|\.)|odds\(p\)|signedNumber\((?:p\.pnl_units|value),)/.test(node.expression.getText(source))) {
        let protectedToken = false;
        for (let parent = node.parent; parent; parent = parent.parent) {
          if (!ts.isJsxElement(parent)) continue;
          const attrs = parent.openingElement.attributes.getText(source);
          if (/translate="no"/.test(attrs) && /notranslate/.test(attrs)) protectedToken = true;
        }
        assert.ok(protectedToken, `${file}: ${node.getText(source)}`);
        count++;
      }
      ts.forEachChild(node, visit);
    }
    visit(source);
    assert.match(read(file), /translate="no"/);
    if (delegatedViews.has(file)) {
      assert.match(read(file), /import \{ SettledLedgerRows \} from ['"][^'"]*SettledLedgerRows['"]/);
      assert.match(read(file), /<SettledLedgerRows rows=\{settledRows\}/);
    } else if (!file.includes('BookieOddsChecker')) assert.ok(count > 0, file);
  }
  // EV is shown in the shared drawer, not added as a seventh settled-ledger column.
  const rows = read('src/components/ledger/SettledLedgerRows.tsx');
  assert.match(rows, /<PickSealDrawerContent[^>]*pick=\{activePick\}/);
  assert.match(read('src/components/editorial/PickSealDrawer.tsx'), /<span translate="no" className="notranslate">\{Number\(pick\.ev_pct\)\.toFixed\(2\)\}/);
});

test('fair formulas and checker boundary verdicts never recommend subthreshold stakes', () => {
  assert.equal(fair.fairOdds(.5), 2);
  assert.equal(fair.minimumPlayableOdds(2), 2.04);
  assert.equal(fair.strongValueOdds(2), 2.1);
  for (const [odds, verdict] of [[1.9, 'NEGATIVE'], [2, 'MARGINAL'], [2.039999, 'MARGINAL'], [2.04, 'PLAYABLE']]) {
    const check = fair.checkBookieOdds(odds, 2);
    assert.equal(check.verdict, verdict);
    assert.ok(Math.abs(check.evPct - (odds / 2 - 1) * 100) < 1e-10);
    if (verdict !== 'PLAYABLE') assert.equal(check.quarterKellyUnits + check.flatStakeUnits, 0);
  }
  for (const odds of [NaN, Infinity, -1, 1.01]) assert.equal(fair.checkBookieOdds(odds, 2).verdict, 'INVALID');
  assert.ok(fair.checkBookieOdds(100, 2).quarterKellyUnits <= 2);
  assert.equal(fair.formatFairOdds(null), '—');
  assert.equal(fair.marketSpreadTier(null), 'UNAVAILABLE');
  assert.equal(fair.marketSpreadTier(-10), 'ALIGNED');
  assert.equal(fair.marketSpreadTier(3), 'SOFT_LAGGING');
});

test('empirical ROI SE and normal CI exclude VOID, invalid and singleton uncertainty', () => {
  const result = uncertainty.calculateRoiUncertainty([1, -1, 100, null, Infinity], 1, ['WIN', 'LOSS', 'VOID']);
  assert.equal(result.n, 2);
  assert.equal(result.roiPct, 0);
  assert.equal(result.standardErrorPct, 100);
  assert.deepEqual(result.ci95, [-196, 196]);
  assert.equal(uncertainty.calculateRoiUncertainty([]).ci95, null);
  assert.equal(uncertainty.calculateRoiUncertainty([1]).ci95, null);
  const ledger = uncertainty.calculateLedgerRoiUncertainty([
    { pnl_units: 2, stake_units: 2, settlement_status: 'WIN' },
    { pnl_units: -1, stake_units: 1, settlement_status: 'LOSS' },
    { pnl_units: 0, stake_units: 1, settlement_status: 'VOID' },
  ]);
  assert.equal(ledger.n, 2);
  assert.ok(Math.abs(ledger.roiPct - 100 / 3) < 1e-10);
});

test('public query applies provider, league, market and future filters to actual query calls', async () => {
  const calls = [];
  const q = { select(){ return q; }, eq(...a){calls.push(['eq', ...a]);return q;},
    in(...a){calls.push(['in', ...a]);return q;}, gt(...a){calls.push(['gt', ...a]);return q;},
    order(){return q;}, range(){return Promise.resolve({ data: [], error: null });} };
  const oldUrl = process.env.SUPABASE_URL, oldKey = process.env.SUPABASE_ANON_KEY;
  process.env.SUPABASE_URL = 'https://example.invalid'; process.env.SUPABASE_ANON_KEY = 'offline-test';
  try {
    const api = load('src/lib/ledger/fairPriceQueries.ts', { 'server-only': {},
      '@supabase/supabase-js': { createClient: () => ({ from: () => q }) }, 'next/cache': { unstable_cache: fn => fn } });
    assert.deepEqual(await api.getUpcomingFairPriceFixtures(), []);
    assert.ok(calls.some(c => c[0] === 'eq' && c[1] === 'source_provider' && c[2] === 'the-odds-api'));
    assert.deepEqual(calls.find(c => c[0] === 'in' && c[1] === 'league_code')[2], ['E0','E1','E2','E3','I1','I2','D1','T1']);
    assert.deepEqual(calls.find(c => c[1] === 'market')[2], ['ML','AH']);
    assert.ok(calls.some(c => c[0] === 'gt' && c[1] === 'kickoff_utc'));
    assert.equal(await api.getFairPriceFixtureBySlug('../private'), null);
  } finally {
    if (oldUrl === undefined) delete process.env.SUPABASE_URL; else process.env.SUPABASE_URL = oldUrl;
    if (oldKey === undefined) delete process.env.SUPABASE_ANON_KEY; else process.env.SUPABASE_ANON_KEY = oldKey;
  }
});

test('10 locales have complete identical Phase11 keys and genuinely localized positioning', () => {
  const en = JSON.parse(read('src/i18n/messages/en.json')).phase11;
  for (const locale of locales) {
    const text = read(`src/i18n/messages/${locale}.json`);
    const t = JSON.parse(text).phase11;
    assert.deepEqual(Object.keys(t).sort(), Object.keys(en).sort());
    for (const value of Object.values(t)) assert.ok(typeof value === 'string' && value.trim());
    assert.ok(!text.includes('\uFFFD'));
    if (locale !== 'en') {
      for (const key of ['positioning','productionScope','earlySample','checkerNote','modelUnavailable']) assert.notEqual(t[key], en[key]);
    }
  }
});

test('checker renders local, accessible empty state without a fabricated quote', () => {
  const { BookieOddsChecker } = load('src/components/editorial/BookieOddsChecker.tsx');
  const html = renderToStaticMarkup(React.createElement(BookieOddsChecker, { locale: 'id', markets: [
    { market:'ML',selection:'HOME',line:null,line_key:'NONE',sharp_fair_odds:2 },
  ] }));
  assert.match(html, /Pemeriksa Odds Bandar/);
  assert.match(html, /aria-live="polite"/);
  assert.match(html, /value=""/);
  assert.doesNotMatch(html, /1\.00 U flat/);
});

test('CLV-first rendering separates PIN/BFE, coverage, empirical interval and missing values', () => {
  const { ClvFirstSummary } = load('src/components/editorial/ClvFirstSummary.tsx');
  const html = renderToStaticMarkup(React.createElement(ClvFirstSummary, { dict: JSON.parse(read('src/i18n/messages/en.json')),
    uncertainty: uncertainty.calculateRoiUncertainty([1,-1]), benchmarks: null }));
  assert.match(html, /PIN/); assert.match(html, /BFE/); assert.match(html, /95% CI/);
  assert.match(html, /n = 2/); assert.match(html, /150–200/);
  assert.doesNotMatch(html, /NaN|Infinity/);
});

test('publication boundaries, independent-model provenance, dummy cleanup and SEO stay explicit', () => {
  const fixture = read('src/app/[locale]/fixtures/[slug]/page.tsx');
  assert.match(fixture, /row.model_prob_source === 'archive_dc_elo'/);
  assert.match(fixture, /SportsEvent/); assert.match(fixture, /generateMetadata/);
  for (const file of ['src/components/editorial/BookieOddsChecker.tsx','src/components/editorial/FairPriceRadar.tsx']) {
    assert.doesNotMatch(read(file), /fetch\(|\.from\(|import \{[^}]*\} from '@\/lib\/ledger\/fairPriceQueries'/);
  }
  assert.doesNotMatch(read('src/lib/ledger/fairPriceQueries.ts'), /decimal_odds|best_soft_odds|bookmaker_key/);
  const home = read('src/app/[locale]/page.tsx');
  assert.doesNotMatch(home, /\?\?\s*(?:17\.25|3\.42|386|16743)/);
  assert.match(home, /ClvFirstSummary/);
  assert.match(read('src/lib/ledger/safeLedgerData.ts'), /complete \? uncertaintyRows : \[\]/);
  assert.match(read('src/app/admin/analytics/page.tsx'), /getShadowEvTelemetrySummary/);
  assert.match(read('src/lib/ledger/fairPriceQueries.ts'), /allFixtures\.size/);
  assert.match(read('src/app/sitemap.ts'), /getActiveFairPriceSlugsForSitemap/);
  for (const folder of ['src/app/api/public','src/app/api/mcp']) {
    const visit = p => fs.readdirSync(p, {withFileTypes:true}).forEach(e => e.isDirectory() ? visit(path.join(p,e.name)) : assert.doesNotMatch(read(path.join(p,e.name)), /salmo_shadow_ev_candidates/));
    visit(folder);
  }
});