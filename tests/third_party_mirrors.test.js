const test = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const read = (file) => readFileSync(path.join(__dirname, '..', file), 'utf8');
const urls = [
  'https://bet2invest.com/en-gb/tipsters/performance-stats/46un',
  'https://tipstrr.com/tipster/salmodev',
];

function load(file, imports = {}) {
  const { outputText } = ts.transpileModule(read(file), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  });
  const exports = {};
  new Function('exports', 'require', outputText)(exports, (id) => imports[id] ?? require(id));
  return exports;
}

const config = load('src/lib/ledger/thirdPartyMirrors.ts');
const { ThirdPartyMirrorsStrip } = load('src/components/editorial/ThirdPartyMirrorsStrip.tsx', {
  '@/lib/ledger/thirdPartyMirrors': config,
});
const dictionary = (locale) => JSON.parse(read(`src/i18n/messages/${locale}.json`)).thirdPartyMirrors;

test('the Football mirror registry contains exactly the two canonical destinations and roles', () => {
  assert.deepEqual(config.FOOTBALL_THIRD_PARTY_MIRRORS.map(({ url }) => url), urls);
  assert.deepEqual(config.FOOTBALL_THIRD_PARTY_MIRRORS.map(({ id, executionRole }) => [id, executionRole]), [
    ['bet2invest', 'sharp_benchmark'],
    ['tipstrr', 'softbook_mirror'],
  ]);
});

test('both variants render two secure profile anchors; B2B also links the first-party proofs', () => {
  for (const variant of ['ledger', 'b2b']) {
    const html = renderToStaticMarkup(React.createElement(ThirdPartyMirrorsStrip, {
      copy: dictionary('en'), variant, locale: 'id',
    }));
    const links = html.match(/<a\b[^>]*>/g) ?? [];
    assert.equal(links.filter((link) => link.includes('target="_blank"')).length, 2);
    for (const url of urls) {
      const matches = links.filter((link) => link.includes(`href="${url}"`));
      assert.equal(matches.length, 1, `${variant}: ${url}`);
      assert.match(matches[0], /target="_blank"/);
      assert.match(matches[0], /rel="noopener noreferrer"/);
    }
    assert.equal(html.includes('href="/api/public/proof"'), variant === 'b2b');
    assert.equal(html.includes('href="/id/ledger"'), variant === 'b2b');
  }
});

test('the strip is mounted before Football settled history and on the B2B deck, not on Tennis', () => {
  const ledger = read('src/components/editorial/EditorialLedgerView.tsx');
  assert.match(ledger, /<ThirdPartyMirrorsStrip\s+variant="ledger"/);
  assert.ok(ledger.indexOf('<ThirdPartyMirrorsStrip') < ledger.indexOf('<SettledLedgerRows'));
  assert.match(read('src/app/[locale]/ledger/page.tsx'), /<EditorialLedgerView\b/);
  assert.match(read('src/app/[locale]/b2b/page.tsx'), /<ThirdPartyMirrorsStrip\s+variant="b2b"/);
  for (const file of [
    'src/app/[locale]/tennis/page.tsx',
    'src/app/[locale]/tennis/ledger/page.tsx',
    'src/components/tennis/TennisSignalsView.tsx',
    'src/components/tennis/TennisLedgerView.tsx',
  ]) {
    assert.doesNotMatch(read(file), /ThirdPartyMirrorsStrip|FOOTBALL_THIRD_PARTY_MIRRORS|EditorialLedgerView|bet2invest\.com|tipstrr\.com/);
  }
});

test('all ten active locales have the complete mirror copy and both execution roles', () => {
  const keys = ['b2bTitle', 'ledgerTitle', 'roles', 'scope', 'sha256Ledger', 'subtitle', 'viewProfile'];
  for (const locale of ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi']) {
    const { roles, ...strings } = dictionary(locale);
    assert.deepEqual([...Object.keys(strings), 'roles'].sort(), keys, locale);
    assert.deepEqual(Object.keys(roles).sort(), ['sharp_benchmark', 'softbook_mirror'], locale);
    for (const value of [...Object.values(strings), ...Object.values(roles)]) {
      assert.ok(typeof value === 'string' && value.trim().length > 0, locale);
    }
  }
});