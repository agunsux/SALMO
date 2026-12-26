const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const ROOT = path.resolve(__dirname, '..');
const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');

function load(rel, mocks = {}) {
  const full = path.join(ROOT, rel);
  const js = ts.transpileModule(fs.readFileSync(full, 'utf8'), {
    fileName: full,
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      jsx: ts.JsxEmit.ReactJSX,
      esModuleInterop: true,
    },
  }).outputText;
  const mod = { exports: {} };
  const resolve = (id) => {
    if (Object.hasOwn(mocks, id)) return mocks[id];
    const local = id.startsWith('@/')
      ? path.join(ROOT, 'src', id.slice(2))
      : id.startsWith('.')
      ? path.resolve(path.dirname(full), id)
      : null;
    if (local) {
      for (const ext of ['', '.ts', '.tsx', '.json']) {
        const candidate = local + ext;
        if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
          if (candidate.endsWith('.json')) return JSON.parse(fs.readFileSync(candidate, 'utf8'));
          return load(path.relative(ROOT, candidate), mocks);
        }
      }
    }
    return require(id);
  };
  new Function('require', 'module', 'exports', js)(resolve, mod, mod.exports);
  return mod.exports;
}

const stats = load('src/lib/ledger/statisticalConfidence.ts');
const locales = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];

test('statisticalConfidence computes CLV 95% CI, ROI 95% CI, and unsigned Beat close accurately', () => {
  assert.equal(stats.formatUnsignedPct(68.9655), '68.97%');
  assert.equal(stats.formatUnsignedPct(68.1818), '68.18%');
  assert.equal(stats.formatUnsignedPct(0), '0.00%');
  assert.equal(stats.formatUnsignedPct(null), '—');
  assert.equal(stats.formatSignedPct(3.4778), '+3.48%');
  assert.equal(stats.formatSignedPct(-1.2), '-1.20%');

  const emptyClv = stats.computeClvConfidence95([]);
  assert.equal(emptyClv.n, 0);
  assert.equal(emptyClv.ci95, null);
  assert.equal(emptyClv.ciLowerBoundPositive, false);

  const oneClv = stats.computeClvConfidence95([3.5]);
  assert.equal(oneClv.n, 1);
  assert.equal(oneClv.ci95, null);
  assert.equal(oneClv.beatClosePct, 100);

  const clv = stats.computeClvConfidence95([2, 4, 6, 8]);
  assert.equal(clv.meanClvPct, 5);
  assert.equal(clv.medianClvPct, 5);
  assert.equal(clv.beatClosePct, 100);
  assert.ok(clv.ci95[0] > 0 && clv.ci95[0] < 5 && clv.ci95[1] > 5);
  assert.equal(clv.ciLowerBoundPositive, true);

  const roi74 = stats.computeRoiConfidence95([
    ...Array.from({ length: 30 }, () => ({ pnl_units: 1.8, stake_units: 1, settlement_status: 'WIN' })),
    ...Array.from({ length: 44 }, () => ({ pnl_units: -1, stake_units: 1, settlement_status: 'LOSS' })),
    { pnl_units: 0, stake_units: 1, settlement_status: 'VOID' },
  ]);
  assert.equal(roi74.n, 74);
  assert.ok(roi74.ci95 && roi74.ci95[0] < roi74.roiPct && roi74.ci95[1] > roi74.roiPct);

  const gPending = stats.buildValidationGatesStatus({
    settledCount: 74,
    pinMeanClvPct: 3.48,
    bfeMeanClvPct: 3.44,
    pinCiLowPct: 1.0,
    bfeCiLowPct: 1.0,
    uniqueCoveragePct: 98.65,
  });
  assert.equal(gPending.gate1B2bPilot200.status, 'COLLECTING_EVIDENCE');
  assert.equal(gPending.gate2RoiStability500.status, 'PENDING_SAMPLE');

  const gPilot = stats.buildValidationGatesStatus({
    settledCount: 200,
    pinMeanClvPct: 3.1,
    bfeMeanClvPct: 3.0,
    pinCiLowPct: 0.9,
    bfeCiLowPct: 0.8,
    uniqueCoveragePct: 95.0,
  });
  assert.equal(gPilot.gate1B2bPilot200.status, 'READY_FOR_PILOT_REVIEW');
  assert.equal(gPilot.gate2RoiStability500.status, 'PENDING_SAMPLE');

  const g500 = stats.buildValidationGatesStatus({
    settledCount: 500,
    pinMeanClvPct: 2.5,
    bfeMeanClvPct: 2.4,
    pinCiLowPct: 0.5,
    bfeCiLowPct: 0.4,
    uniqueCoveragePct: 90.0,
  });
  assert.equal(g500.gate2RoiStability500.status, 'READY_FOR_STABILITY_REVIEW');
});

test('computeAntiDoubleCountCoverage prevents double-counting overlapping PIN and BFE picks', () => {
  const cov = stats.computeAntiDoubleCountCoverage(
    ['a', 'b', 'c', 'ignored_pending'],
    ['c', 'd'],
    ['a', 'b', 'c', 'd', 'e']
  );
  assert.equal(cov.pinOnlyCount, 2);
  assert.equal(cov.bfeOnlyCount, 1);
  assert.equal(cov.overlapCount, 1);
  assert.equal(cov.unmatchedCount, 1);
  assert.equal(cov.distinctSharpCovered, 4);
  assert.equal(cov.settledCount, 5);
  assert.equal(cov.uniqueCoveragePct, 80);
  assert.equal(cov.doubleCountDelta, 0);
  assert.equal(cov.blended, false);
});

test('ClvFirstSummary and EditorialLedgerView never prefix Beat close with a plus sign and render 95% CI & gates', () => {
  const enDict = JSON.parse(read('src/i18n/messages/en.json'));
  const { ClvFirstSummary } = load('src/components/editorial/ClvFirstSummary.tsx');
  const html = renderToStaticMarkup(
    React.createElement(ClvFirstSummary, {
      dict: enDict,
      benchmarks: {
        primary_pinnacle_clv: {
          benchmark_source: 'pinnacle_close_primary',
          matched_count: 29,
          settled_count: 74,
          mean_clv_pct: 3.4778,
          median_clv_pct: 3.1093,
          beat_close_pct: 68.9655,
          ci_95: [1.0, 5.95],
          ci_lower_gt_zero: true,
        },
        secondary_bfe_clv: {
          benchmark_source: 'betfair_exchange_close',
          pricing_basis: 'gross_exchange_back_before_commission',
          matched_count: 44,
          settled_count: 74,
          mean_clv_pct: 3.4414,
          median_clv_pct: 4.5218,
          beat_close_pct: 68.1818,
          ci_95: [1.02, 5.86],
          ci_lower_gt_zero: true,
          devig_methods: { shin_3way_gross_exchange: 44 },
        },
        sharp_clv_coverage: {
          covered_count: 73,
          settled_count: 74,
          coverage_pct: 98.6486,
          pin_only_count: 29,
          bfe_only_count: 44,
          overlap_count: 0,
          unmatched_count: 1,
          double_count_delta: 0,
          blended: false,
        },
      },
      uncertainty: {
        n: 74,
        meanUnitPnl: 0.1815,
        standardErrorPct: 17.53,
        roiPct: 18.15,
        ci95: [-16.2, 52.5],
        note: 'Early sample',
      },
    })
  );
  assert.doesNotMatch(html, /Beat close:\s*(?:<[^>]+>)*\+\d/);
  assert.match(html, /68\.97%/);
  assert.match(html, /68\.18%/);
  assert.match(html, /\+3\.48%/);
  assert.match(html, /98\.65%/);
  assert.match(html, /0 double-count/);
  assert.match(html, /150–200/);
  assert.match(html, /500\+/);

  const ledgerSrc = read('src/components/editorial/EditorialLedgerView.tsx');
  assert.doesNotMatch(ledgerSrc, /beatClose\}:\s*<span[^>]*>\{fmtSigned/);
  assert.match(ledgerSrc, /fmtUnsigned\(clvBenchmarks\?\.secondary_bfe_clv\.beat_close_pct/);
  assert.match(ledgerSrc, /href=\{`\/\$\{locale\}\/tennis\/ledger`\}/);
  assert.match(ledgerSrc, /dict\.phase11c\.footballLedgerActive/);

  const tennisSrc = read('src/components/tennis/TennisLedgerView.tsx');
  assert.match(tennisSrc, /dict\.phase11c\.tennisLedgerActive/);
  assert.match(tennisSrc, /dict\.phase11c\.footballLedgerLink/);
  assert.match(tennisSrc, /dict\.phase11c\.tennisScopeNote/);
  assert.doesNotMatch(tennisSrc, /salmo_picks_ledger|EditorialLedgerView|ClvFirstSummary/);
});

test('All 10 locales carry complete clean phase11c keys with LF only', () => {
  const reqKeys = [
    'footballLedgerActive',
    'tennisBetaLink',
    'footballScopeNote',
    'tennisLedgerActive',
    'footballLedgerLink',
    'tennisScopeNote',
    'uniquePicksNote',
    'highVarianceAt',
    'ci95Label',
    'gate1Title',
    'gate1Desc',
    'gate2Title',
    'gate2Desc',
  ];
  for (const locale of locales) {
    const file = path.join(ROOT, 'src', 'i18n', 'messages', `${locale}.json`);
    const raw = fs.readFileSync(file);
    assert.ok(!raw.includes(13), `${locale}.json must be LF only`);
    const text = raw.toString('utf8');
    assert.doesNotMatch(text, /\uFFFD|\?\?\?\?|\[cite:/, `${locale}.json corrupt marker`);
    const block = JSON.parse(text).phase11c;
    assert.ok(block, `${locale}: missing phase11c`);
    assert.deepEqual(Object.keys(block).sort(), [...reqKeys].sort(), `${locale}: phase11c key mismatch`);
    for (const k of reqKeys) {
      assert.ok(typeof block[k] === 'string' && block[k].trim().length > 0, `${locale}:phase11c.${k}`);
    }
    assert.ok(block.highVarianceAt.includes('{n}'), `${locale}: missing {n} placeholder`);
  }
});
