'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const LOCALES = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];

function loadTs(rel) {
  const full = path.join(ROOT, rel);
  const { outputText } = ts.transpileModule(fs.readFileSync(full, 'utf8'), {
    fileName: full,
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  new Function('require', 'module', 'exports', outputText)(require, mod, mod.exports);
  return mod.exports;
}

const quant = loadTs('src/lib/calculators/quantMath.ts');

test('quantMath: de-vig Shin 3-way, Power 2-way, and Multiplicative satisfy simplex 1.000000 and reject invalid odds', () => {
  const mult = quant.devigMultiplicative([2.1, 3.45, 3.85]);
  assert.equal(mult.valid, true);
  assert.ok(Math.abs(mult.fairProbs.reduce((a, b) => a + b, 0) - 1.0) < 1e-6);

  const pwr2 = quant.devigPower([1.92, 1.98]);
  assert.equal(pwr2.valid, true);
  assert.ok(Math.abs(pwr2.fairProbs.reduce((a, b) => a + b, 0) - 1.0) < 1e-6);
  assert.ok(pwr2.exponentK > 1.0);

  const shin3 = quant.devigShin([2.1, 3.45, 3.85]);
  assert.equal(shin3.valid, true);
  assert.ok(Math.abs(shin3.fairProbs.reduce((a, b) => a + b, 0) - 1.0) < 1e-6);
  assert.ok(shin3.shinZ > 0 && shin3.shinZ < 0.2);

  // Zero-vig / arbitrage fallback stays finite and valid
  const zeroVig = quant.devigShin([2.0, 2.0]);
  assert.equal(zeroVig.valid, true);
  assert.equal(zeroVig.shinZ, 0);
  assert.ok(Math.abs(zeroVig.fairProbs[0] - 0.5) < 1e-6);

  // Invalid odds <= 1.01 rejected safely
  assert.equal(quant.devigPower([1.0, 2.0]).valid, false);
  assert.equal(quant.devigShin([1.01, 2.0, 3.0]).valid, true);
  assert.equal(quant.devigShin([1.005, 2.0, 3.0]).valid, false);
  assert.equal(quant.devigMultiplicative([Number.NaN, 2.0]).valid, false);
});

test('quantMath: CLV calculator matches formula on direct fair and auto de-vigged close', () => {
  const direct = quant.calculateClv({ takenOdds: 2.2, closingFairOdds: 2.0 });
  assert.equal(direct.valid, true);
  assert.ok(Math.abs(direct.clvPct - 10.0) < 1e-6);
  assert.ok(Math.abs(direct.probEdgePp - (50 - 100 / 2.2)) < 1e-4);

  const devigged = quant.calculateClv({
    takenOdds: 2.05,
    closingMarketOdds: [1.95, 1.95],
    targetIndex: 0,
    devigMethod: 'power',
  });
  assert.equal(devigged.valid, true);
  assert.ok(Math.abs(devigged.closingFairOdds - 2.0) < 1e-6);
  assert.ok(Math.abs(devigged.clvPct - 2.5) < 1e-6);

  assert.equal(quant.calculateClv({ takenOdds: 1.0, closingFairOdds: 2.0 }).valid, false);
});

test('quantMath: exact 5-outcome Kelly satisfies push-adjusted True EV identity on AH -0.75 and -0.25', () => {
  // AH -0.75 example: FW=0.40, HW=0.18, P=0, HL=0, FL=0.42 @ 2.02
  const ah75 = quant.calculateExactKelly5Outcome({
    decimalOdds: 2.02,
    pFullWin: 0.40,
    pHalfWin: 0.18,
    pPush: 0.0,
    pHalfLoss: 0.0,
    pFullLoss: 0.42,
    bankroll: 1000,
    maxCapPct: 3.0,
  });
  assert.equal(ah75.valid, true);
  const lhs75 = ah75.effectiveWinWeight * (2.02 - 1) - ah75.effectiveLossWeight;
  const rhs75 = ah75.activeStakeRatio * (2.02 / ah75.pushAdjustedFairOdds - 1);
  assert.ok(Math.abs(lhs75 - rhs75) < 1e-10, `AH -0.75 identity failed: ${lhs75} vs ${rhs75}`);
  assert.ok(ah75.trueEvPct > 0);
  assert.ok(ah75.fullKellyPct > ah75.halfKellyPct);
  assert.ok(ah75.halfKellyPct > ah75.quarterKellyPct);
  assert.ok(ah75.recommendedStakePct <= 3.0);

  // AH -0.25 example: FW=0.38, HW=0, P=0, HL=0.28, FL=0.34 @ 1.98
  const ah25 = quant.calculateExactKelly5Outcome({
    decimalOdds: 1.98,
    pFullWin: 0.38,
    pHalfWin: 0.0,
    pPush: 0.0,
    pHalfLoss: 0.28,
    pFullLoss: 0.34,
    bankroll: 2000,
    maxCapPct: 3.0,
  });
  assert.equal(ah25.valid, true);
  const lhs25 = ah25.effectiveWinWeight * (1.98 - 1) - ah25.effectiveLossWeight;
  const rhs25 = ah25.activeStakeRatio * (1.98 / ah25.pushAdjustedFairOdds - 1);
  assert.ok(Math.abs(lhs25 - rhs25) < 1e-10, `AH -0.25 identity failed: ${lhs25} vs ${rhs25}`);

  // Negative EV => 0 stake
  const neg = quant.calculateExactKelly5Outcome({
    decimalOdds: 1.9,
    pFullWin: 0.45,
    pFullLoss: 0.55,
  });
  assert.equal(neg.valid, true);
  assert.equal(neg.fullKellyPct, 0);
  assert.equal(neg.halfKellyPct, 0);
  assert.equal(neg.quarterKellyPct, 0);
  assert.equal(neg.recommendedStakePct, 0);
});

const excludedEntity = ['shin', 'erva'].join('');
const citeTag = ['\\[ci', 'te:'].join('');
const qMarks = '\\?'.repeat(4);

test('10-locale i18n exact recursive key parity, UTF-8 LF, zero BOM, zero excluded entity, zero corrupt markers', () => {
  function flattenKeys(obj, prefix = '') {
    return Object.entries(obj).flatMap(([k, v]) => {
      const full = prefix ? `${prefix}.${k}` : k;
      return v && typeof v === 'object' && !Array.isArray(v) ? flattenKeys(v, full) : [full];
    }).sort();
  }

  const enRaw = fs.readFileSync(path.join(ROOT, 'src/i18n/messages/en.json'));
  const enKeys = flattenKeys(JSON.parse(enRaw.toString('utf8')));
  const corruptRe = new RegExp(`${qMarks}|${citeTag}|${excludedEntity}|hello\\.${excludedEntity}`, 'i');

  for (const loc of LOCALES) {
    const buf = fs.readFileSync(path.join(ROOT, `src/i18n/messages/${loc}.json`));
    assert.ok(!buf.includes(13), `${loc}.json must use LF only`);
    assert.notEqual(buf[0], 0xef, `${loc}.json must not contain UTF-8 BOM`);
    const text = new TextDecoder('utf-8', { fatal: true }).decode(buf);
    assert.doesNotMatch(text, corruptRe, `${loc}.json hygiene violation`);
    const parsed = JSON.parse(text);
    assert.deepEqual(flattenKeys(parsed), enKeys, `Key parity mismatch in ${loc}.json`);
    assert.ok(parsed.phase13a && Object.keys(parsed.phase13a).length >= 60);
  }
});

test('New Phase 13A pages expose zero raw bookmaker fields, zero SC0/G1, zero excluded entity, zero Google Fonts', () => {
  const forbidden = new RegExp(`best_odds|best_bookmaker|sharp_open_odds|sharp_close_odds|bookmaker_offers|sealed_odds|\\bSC0\\b|\\bG1\\b|${excludedEntity}|fonts\\.googleapis\\.com`, 'i');
  const files = [
    'src/app/[locale]/acceptable-use/page.tsx',
    'src/app/[locale]/terms/page.tsx',
    'src/app/[locale]/privacy/page.tsx',
    'src/app/legal/terms/page.tsx',
    'src/app/legal/privacy/page.tsx',
    'src/app/[locale]/quickstart/page.tsx',
    'src/components/editorial/QuickstartSnippets.tsx',
    'src/app/[locale]/changelog/page.tsx',
    'src/app/[locale]/status/page.tsx',
    'src/app/[locale]/coverage/page.tsx',
    'src/app/[locale]/compare/page.tsx',
    'src/app/[locale]/calculators/page.tsx',
    'src/app/[locale]/calculators/clv/page.tsx',
    'src/app/[locale]/calculators/no-vig/page.tsx',
    'src/app/[locale]/calculators/kelly/page.tsx',
    'src/components/calculators/ClvCalculatorClient.tsx',
    'src/components/calculators/NoVigCalculatorClient.tsx',
    'src/components/calculators/KellyCalculatorClient.tsx',
    'src/lib/calculators/quantMath.ts',
  ];

  for (const rel of files) {
    const src = read(rel);
    assert.doesNotMatch(src, forbidden, `Forbidden token detected in ${rel}`);
    assert.ok(!src.includes('\r'), `${rel} must use LF only`);
  }
});

test('Footer 5-column Dino blueprint, discovery sync, and pure ASCII llms*.txt', () => {
  const shell = read('src/components/editorial/EditorialShell.tsx');
  for (const token of [
    'colCoverage',
    'colBenchmarks',
    'colDevelopers',
    'colResources',
    'colCompany',
    'footer-locale-switcher',
    'footerAcceptableUse',
    'footerStatus',
    'footerChangelog',
    'footerQuickstart',
    'footerCompare',
    'footerAllCalcs',
    'mailto:admin@salmo.dev',
    'href={X_URL}',
    'href={TELEGRAM_BOT_URL}',
    '/acceptable-use',
    '/terms',
    '/privacy',
  ]) {
    assert.ok(shell.includes(token), `Footer missing required token: ${token}`);
  }
  assert.doesNotMatch(shell, new RegExp(excludedEntity, 'i'));

  const sitemap = read('src/app/sitemap.ts');
  for (const route of [
    '/acceptable-use',
    '/terms',
    '/privacy',
    '/quickstart',
    '/changelog',
    '/status',
    '/coverage',
    '/compare',
    '/calculators',
    '/calculators/clv',
    '/calculators/no-vig',
    '/calculators/kelly',
  ]) {
    assert.ok(sitemap.includes(`'${route}'`), `sitemap.ts missing ${route}`);
  }

  for (const rel of ['public/llms.txt', 'public/llms-full.txt']) {
    const content = read(rel);
    assert.match(content, /^[\x00-\x7f]*$/, `${rel} must remain pure ASCII`);
    assert.doesNotMatch(content, new RegExp(`${excludedEntity}|\\bSC0\\b|\\bG1\\b`, 'i'));
    for (const url of ['/en/quickstart', '/en/coverage', '/en/status', '/en/changelog', '/en/compare', '/en/calculators', '/en/acceptable-use']) {
      assert.ok(content.includes(url), `${rel} missing ${url}`);
    }
  }
});
