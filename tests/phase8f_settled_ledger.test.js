const test = require('node:test');
const assert = require('node:assert/strict');
const { createElement } = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const ts = require('typescript');

const read = (file) => readFileSync(join(__dirname, '..', file), 'utf8');
function loadTs(file, imports = {}) {
  const { outputText } = ts.transpileModule(read(file), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022,
    jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true,
  } });
  const mod = { exports: {} };
  new Function('require', 'module', 'exports', outputText)(
    (id) => Object.hasOwn(imports, id) ? imports[id] : require(id), mod, mod.exports,
  );
  return mod.exports;
}

const catalog = loadTs('src/lib/leagues/leagueCatalog.ts', { '@/lib/archive/edgePolicyConfig': {} });
const dates = require('../src/lib/ledger/formatKickoffWib.ts');
const marketLabels = require('../src/lib/markets/marketLabels.ts');
const odds = require('../src/lib/odds/formatOdds.ts');
const { SettledLedgerRows } = loadTs('src/components/ledger/SettledLedgerRows.tsx', {
  'next/link': ({ children, ...props }) => createElement('a', props, children),
  '@/i18n/pilotTrackRecord': { pilotTrackRecordLabel: () => 'Pilot' },
  '@/lib/archive/edgePolicyConfig': { isPocketPilotWatchlist: () => false },
  '@/lib/ledger/formatKickoffWib': dates,
  '@/lib/ledger/matchSlug': { buildMatchSlug: () => 'fixture' },
  '@/lib/leagues/leagueCatalog': catalog,
  '@/lib/markets/marketLabels': marketLabels,
  '@/lib/odds/formatOdds': odds,
  '../editorial/PickSealDrawer': { PickSealDrawerContent: () => null },
  '../editorial/TermTooltip': { TermTooltip: ({ label }) => label },
  './ForwardLayout': loadTs('src/components/ledger/ForwardLayout.tsx', { 'next/link': () => null }),
});

test('settled ledger names all ten competitions and safely falls back to the raw code', () => {
  const names = {
    E0: 'Premier League', E1: 'EFL Championship', E2: 'EFL League One', E3: 'EFL League Two',
    I1: 'Serie A', I2: 'Serie B', D1: 'Bundesliga', T1: 'Süper Lig', SC0: 'Scottish Premiership', G1: 'Super League Greece',
  };
  for (const [code, name] of Object.entries(names)) assert.equal(catalog.getLeagueName(code), name);
  assert.equal(catalog.getLeagueName('XYZ'), 'XYZ');
});

test('settled date uses WIB including the midnight boundary, with date-only fallback', () => {
  const date = dates.formatSettledMatchDate('2026-12-10T18:30:00Z', '2026-12-12');
  assert.deepEqual(date, {
    dateTime: '2026-12-10T18:30:00.000Z', label: '11 Dec 2026', title: 'Friday, 11 December 2026 · 01:30 WIB',
  });
  assert.equal(dates.formatSettledMatchDate('invalid', '2026-12-11').dateTime, '2026-12-11');
  assert.equal(dates.formatSettledMatchDate(null, '2026-02-30'), null);
});

test('both ledger views share six desktop columns and mobile cards with the same SHA-256 drawer', () => {
  for (const file of ['ledger/VerifiedLedgerBoard', 'editorial/EditorialLedgerView']) {
    assert.match(read(`src/components/${file}.tsx`), /<SettledLedgerRows rows=\{settledRows\}/);
  }
  const row = { pick_id: 'p1', league_code: 'E1', kickoff_utc: '2026-12-11T14:00:00Z', home_team: 'Home FC',
    away_team: 'Away Town', final_score: '2–1', settlement_status: 'WIN', pnl_units: 1.92, market: 'ML', selection: 'HOME', line: null,
    best_odds: 2.92, best_bookmaker: 'betano', clv_pct: null, seal_hash: '92a57071a7'.padEnd(64, '0') };
  const markup = renderToStaticMarkup(createElement(SettledLedgerRows, { rows: [row], locale: 'en', dict: require('../src/i18n/messages/en.json') }));
  const desktop = markup.match(/<div class="hidden md:block">(.*?)<\/table>/s)[1];
  assert.equal([...desktop.matchAll(/<th\s/g)].length, 6);
  assert.equal([...desktop.matchAll(/<td\s/g)].length, 6);
  assert.match(desktop, /Home FC vs Away Town<\/a><\/p><p[^>]*>.*EFL Championship · <time[^>]*dateTime="2026-12-11T14:00:00.000Z"[^>]*>11 Dec 2026<\/time>/i);
  const mobile = markup.match(/<ul class="[^"]*md:hidden"[^>]*>(.*?)<\/ul>/s)[1];
  assert.match(desktop, /FT 2–1/);
  assert.match(mobile, /justify-between gap-2[^]*?>2–1<\/span>/);
  for (const pattern of [/E1<\/span> · EFL Championship/, /11 Dec 2026/, /WIN/, /PnL \(1U\) <\/span>\+1\.92 U/,
    /Moneyline · Home · 2\.92 \(betano\)/, /CLV % —/, /92a57071a7/]) assert.match(mobile, pattern);
  const source = read('src/components/ledger/SettledLedgerRows.tsx');
  assert.equal([...source.matchAll(/\{seal\(p\)\}/g)].length, 2);
  assert.match(source, /<PickSealDrawerContent[^>]*pick=\{activePick\}/);
  assert.match(read('src/components/editorial/PickSealDrawer.tsx'), /subtle\.digest\('SHA-256', new TextEncoder\(\)\.encode\(pick\.seal_payload\)\)/);
});