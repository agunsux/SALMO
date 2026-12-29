const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const LOCALES = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];

function loadTs(rel, mocks = {}) {
  const full = path.join(ROOT, rel);
  const { outputText } = ts.transpileModule(fs.readFileSync(full, 'utf8'), {
    fileName: full,
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      jsx: ts.JsxEmit.ReactJSX,
      esModuleInterop: true,
    },
  });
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
          return loadTs(path.relative(ROOT, candidate), mocks);
        }
      }
    }
    return require(id);
  };
  new Function('require', 'module', 'exports', outputText)(resolve, mod, mod.exports);
  return mod.exports;
}

const mb = loadTs('src/lib/ledger/marketBreakdown.ts');
const { MarketKpiBreakdown } = loadTs('src/components/editorial/MarketKpiBreakdown.tsx');

test('marketBreakdown reconciles ML, AH (5-outcome), OU, VOID and excludes SHADOW/PENDING leakage', () => {
  const settled = [
    // ML: 2 WIN, 1 LOSS (PIN on 2, BFE on 1, zero overlap needed)
    {
      pick_id: 'ml-1', league_code: 'E0', market: 'ML', settlement_status: 'WIN',
      settled_at: '2026-12-01T17:00:00Z', stake_units: 1, pnl_units: 1.5, model_prob: 0.48,
      sharp_source: 'pinnacle', clv_pct: 3.0, is_published: true, status: 'ACTIVE', confidence_tier: 'HIGH_CONFIDENCE',
    },
    {
      pick_id: 'ml-2', league_code: 'I1', market: 'ML', settlement_status: 'LOSS',
      settled_at: '2026-12-02T17:00:00Z', stake_units: 1, pnl_units: -1.0, model_prob: 0.42,
      sharp_source: 'pinnacle', clv_pct: -1.0, is_published: true, status: 'ACTIVE', confidence_tier: 'STANDARD_VALUE',
    },
    {
      pick_id: 'ml-3', league_code: 'D1', market: 'ML', settlement_status: 'WIN',
      settled_at: '2026-12-03T17:00:00Z', stake_units: 1, pnl_units: 0.8, model_prob: 0.60,
      sharp_source: 'pinnacle', clv_pct: null,
      clv_evidence: { benchmark_source: 'betfair_exchange_close', clv_pct: 2.5 },
      is_published: true, status: 'ACTIVE', confidence_tier: 'HIGH_CONFIDENCE',
    },
    // ML VOID (excluded from ROI/net/drawdown/brier, kept in settledCount & voids)
    {
      pick_id: 'ml-void', league_code: 'E1', market: 'ML', settlement_status: 'VOID',
      settled_at: '2026-12-04T17:00:00Z', stake_units: 1, pnl_units: 0, model_prob: 0.50,
      sharp_source: 'pinnacle', clv_pct: null, is_published: true, status: 'ACTIVE',
    },
    // AH: WIN, HALF_WIN, PUSH, HALF_LOSS, LOSS
    {
      pick_id: 'ah-1', league_code: 'E0', market: 'AH', settlement_status: 'WIN',
      settled_at: '2026-12-01T18:00:00Z', stake_units: 1, pnl_units: 0.9, model_prob: 0.54,
      sharp_source: 'pinnacle', clv_pct: 2.0, is_published: true, status: 'ACTIVE',
    },
    {
      pick_id: 'ah-2', league_code: 'E0', market: 'AH', settlement_status: 'HALF_WIN',
      settled_at: '2026-12-02T18:00:00Z', stake_units: 1, pnl_units: 0.45, model_prob: 0.52,
      sharp_source: 'pinnacle', clv_pct: 2.0, is_published: true, status: 'ACTIVE',
    },
    {
      pick_id: 'ah-3', league_code: 'E0', market: 'AH', settlement_status: 'PUSH',
      settled_at: '2026-12-03T18:00:00Z', stake_units: 1, pnl_units: 0, model_prob: 0.50,
      sharp_source: 'pinnacle', clv_pct: null, is_published: true, status: 'ACTIVE',
    },
    {
      pick_id: 'ah-4', league_code: 'E0', market: 'AH', settlement_status: 'HALF_LOSS',
      settled_at: '2026-12-04T18:00:00Z', stake_units: 1, pnl_units: -0.5, model_prob: 0.50,
      sharp_source: 'pinnacle', clv_pct: null, is_published: true, status: 'ACTIVE',
    },
    {
      pick_id: 'ah-5', league_code: 'E0', market: 'AH', settlement_status: 'LOSS',
      settled_at: '2026-12-05T18:00:00Z', stake_units: 1, pnl_units: -1.0, model_prob: 0.50,
      sharp_source: 'pinnacle', clv_pct: null, is_published: true, status: 'ACTIVE',
    },
    // Legacy OU (SP1 retired league)
    {
      pick_id: 'ou-1', league_code: 'SP1', market: 'OU', settlement_status: 'WIN',
      settled_at: '2026-12-01T19:00:00Z', stake_units: 1, pnl_units: 0.9, model_prob: 0.55,
      sharp_source: 'pinnacle', clv_pct: 4.0, is_published: true, status: 'ACTIVE',
    },
    // Contamination attempts — MUST ALL BE EXCLUDED from settled rows
    { pick_id: 'sh-sc0', league_code: 'SC0', market: 'ML', settlement_status: 'WIN', pnl_units: 9, is_published: true, status: 'ACTIVE' },
    { pick_id: 'sh-aut', league_code: 'AUT', market: 'ML', settlement_status: 'WIN', pnl_units: 9, is_published: true, status: 'ACTIVE' },
    { pick_id: 'sh-tier', league_code: 'E0', market: 'ML', settlement_status: 'WIN', pnl_units: 9, confidence_tier: 'SHADOW', is_published: true, status: 'ACTIVE' },
    { pick_id: 'unpub', league_code: 'E0', market: 'ML', settlement_status: 'WIN', pnl_units: 9, is_published: false, status: 'ACTIVE' },
    // Pending accidentally passed in settledInput -> must land ONLY in pendingCount
    { pick_id: 'pend-1', league_code: 'E0', market: 'ML', settlement_status: 'PENDING', pnl_units: null, is_published: true, status: 'ACTIVE' },
  ];

  const result = mb.computeMarketBreakdown(settled, { ML: 2 });
  assert.equal(result.blended, false);
  assert.deepEqual(result.rows.map((r) => r.market), ['ML', 'AH', 'OU']);
  assert.equal(result.legacyLeagueSettledCount, 1);
  assert.deepEqual(result.legacyLeagueCodes, ['SP1']);

  const [ml, ah, ou] = result.rows;
  // ML assertions
  assert.equal(ml.statusTag, 'ACTIVE');
  assert.equal(ml.settledCount, 4);
  assert.equal(ml.pendingCount, 3); // 1 from settledInput + 2 from pendingInput
  assert.deepEqual(ml.record, { wins: 2, halfWins: 0, pushes: 0, halfLosses: 0, losses: 1, voids: 1 });
  assert.equal(Number(ml.netUnits.toFixed(4)), 1.3);
  assert.equal(ml.pinClv.blended, false);
  assert.equal(ml.pinClv.n, 2);
  assert.equal(ml.pinClv.meanPct, 1.0);
  assert.equal(ml.pinClv.coverageRatio, 0.5);
  assert.equal(ml.bfeClv.blended, false);
  assert.equal(ml.bfeClv.n, 1);
  assert.equal(ml.bfeClv.meanPct, 2.5);
  assert.equal(ml.bfeClv.ci95, null); // n=1 -> no CI, never NaN
  assert.equal(ml.brierN, 3); // WIN/LOSS only, VOID excluded
  assert.equal(ml.powerStatus, 'INSUFFICIENT_SAMPLE');

  // AH assertions (5-outcome + zero-variance PIN CLV [2.0, 2.0] -> ci95 null!)
  assert.equal(ah.statusTag, 'GATED');
  assert.equal(ah.settledCount, 5);
  assert.deepEqual(ah.record, { wins: 1, halfWins: 1, pushes: 1, halfLosses: 1, losses: 1, voids: 0 });
  assert.equal(ah.pinClv.n, 2);
  assert.equal(ah.pinClv.ci95, null); // zero variance guard
  assert.equal(ah.bfeClv.n, 0);
  assert.equal(ah.bfeClv.meanPct, null);
  assert.equal(ah.brierN, 2); // WIN and LOSS only (HW/P/HL excluded)

  // OU assertions
  assert.equal(ou.statusTag, 'LEGACY_LOCKED');
  assert.equal(ou.settledCount, 1);
  assert.equal(ou.roiCi95, null);

  // Exact reconciliation against headline totals
  const recon = mb.verifyMarketBreakdownReconciliation(result, {
    total_settled_bets: 10,
    pending_bets: 3,
    net_profit_units: 2.05,
    wins: 4,
    half_wins: 1,
    pushes: 1,
    half_losses: 1,
    losses: 2,
    voids: 1,
  });
  assert.equal(recon.ok, true, recon.mismatches.join(', '));
});

test('computeChronologicalMaxDrawdown sorts chronologically regardless of input order', () => {
  const unordered = [
    { pick_id: 'b', settlement_status: 'LOSS', settled_at: '2026-12-02T10:00:00Z', pnl_units: -1.0 },
    { pick_id: 'd', settlement_status: 'WIN', settled_at: '2026-12-04T10:00:00Z', pnl_units: 2.0 },
    { pick_id: 'a', settlement_status: 'WIN', settled_at: '2026-12-01T10:00:00Z', pnl_units: 1.5 },
    { pick_id: 'c', settlement_status: 'LOSS', settled_at: '2026-12-03T10:00:00Z', pnl_units: -1.0 },
  ];
  // Equity path: +1.5 (peak 1.5) -> +0.5 -> -0.5 (trough, DD = 2.0) -> +1.5
  assert.equal(mb.computeChronologicalMaxDrawdown(unordered), 2.0);
});

test('classifySamplePower enforces data-driven thresholds cleanly', () => {
  assert.equal(mb.classifySamplePower(0), 'INSUFFICIENT_SAMPLE');
  assert.equal(mb.classifySamplePower(8), 'INSUFFICIENT_SAMPLE');
  assert.equal(mb.classifySamplePower(29), 'INSUFFICIENT_SAMPLE');
  assert.equal(mb.classifySamplePower(30), 'PILOT_SAMPLE');
  assert.equal(mb.classifySamplePower(68), 'PILOT_SAMPLE');
  assert.equal(mb.classifySamplePower(149), 'PILOT_SAMPLE');
  assert.equal(mb.classifySamplePower(150), 'VALIDATED');
  assert.equal(mb.classifySamplePower(250), 'VALIDATED');
});

test('MarketKpiBreakdown renders localized unblended markup in en and id with zero raw market codes', () => {
  const makeSettled = (count, market, prefix, extra = {}) =>
    Array.from({ length: count }, (_, i) => ({
      pick_id: `${prefix}-${i}`,
      league_code: extra.league ?? 'E0',
      market,
      settlement_status: i % 2 === 0 ? 'WIN' : 'LOSS',
      settled_at: `2026-12-${String((i % 20) + 1).padStart(2, '0')}T15:00:00Z`,
      stake_units: 1,
      pnl_units: i % 2 === 0 ? 1.1 : -1.0,
      model_prob: 0.5,
      sharp_source: 'pinnacle',
      clv_pct: i % 3 === 0 ? 2.5 + (i % 4) : null,
      clv_evidence: i % 3 !== 0 ? { benchmark_source: 'betfair_exchange_close', clv_pct: 1.8 + (i % 3) } : null,
      is_published: true,
      status: 'ACTIVE',
    }));

  const breakdown = mb.computeMarketBreakdown(
    [
      ...makeSettled(35, 'ML', 'ml'),
      ...makeSettled(8, 'AH', 'ah'),
      ...makeSettled(4, 'OU', 'ou', { league: 'SP1' }),
    ],
    { ML: 9 },
  );

  const enDict = JSON.parse(read('src/i18n/messages/en.json'));
  const enHtml = renderToStaticMarkup(React.createElement(MarketKpiBreakdown, { breakdown, locale: 'en', dict: enDict }));
  assert.match(enHtml, /data-testid="market-kpi-breakdown"/);
  assert.match(enHtml, /data-blended="false"/);
  assert.match(enHtml, /Moneyline/);
  assert.match(enHtml, /Asian Handicap/);
  assert.match(enHtml, /Over\/Under/);
  assert.match(enHtml, /Pilot Sample/);
  assert.match(enHtml, /Insufficient Sample/);
  assert.match(enHtml, /Reconciled Total/);
  assert.match(enHtml, /SP1/);
  assert.doesNotMatch(enHtml, />(?:ML|AH|OU|O\/U)</);

  const idDict = JSON.parse(read('src/i18n/messages/id.json'));
  const idHtml = renderToStaticMarkup(React.createElement(MarketKpiBreakdown, { breakdown, locale: 'id', dict: idDict }));
  assert.match(idHtml, /Handikap Asia/);
  assert.match(idHtml, /Sampel Pilot/);
  assert.match(idHtml, /Sampel Belum Memadai/);
  assert.match(idHtml, /Total Rekonsiliasi/);
  assert.doesNotMatch(idHtml, />(?:ML|AH|OU|O\/U)</);
});

test('10-locale parity, LF hygiene, zero Shinerva, and wiring checks', () => {
  const enKeys = Object.keys(JSON.parse(read('src/i18n/messages/en.json')).marketBreakdown).sort();
  assert.ok(enKeys.length >= 25);

  const enBlock = JSON.parse(read('src/i18n/messages/en.json')).marketBreakdown;
  for (const loc of LOCALES) {
    const file = path.join(ROOT, 'src', 'i18n', 'messages', `${loc}.json`);
    const raw = fs.readFileSync(file);
    assert.ok(!raw.includes(13), `${loc}.json must be LF only`);
    assert.notEqual(raw[0], 0xef, `${loc}.json must not contain BOM`);
    const text = raw.toString('utf8');
    assert.doesNotMatch(text, /shinerva/i, `${loc}.json must not mention Shinerva`);
    assert.doesNotMatch(text, /\[cite:|\uFFFD/, `${loc}.json corrupt marker`);
    const block = JSON.parse(text).marketBreakdown;
    assert.ok(block, `${loc}: missing marketBreakdown`);
    assert.deepEqual(Object.keys(block).sort(), enKeys, `${loc}: marketBreakdown key mismatch`);
    for (const k of enKeys) {
      assert.equal(typeof block[k], 'string');
      assert.ok(block[k].trim().length > 0, `${loc}.marketBreakdown.${k} empty`);
    }
    assert.ok(block.footnoteLegacyScope.includes('{count}') && block.footnoteLegacyScope.includes('{leagues}'));
    if (loc !== 'en') {
      assert.notEqual(block.powerInsufficient, enBlock.powerInsufficient, `${loc} powerInsufficient must be translated`);
      assert.notEqual(block.footnoteSampleHonesty, enBlock.footnoteSampleHonesty, `${loc} footnote must be translated`);
    }
  }

  // Wiring & isolation assertions
  assert.match(read('src/lib/ledger/safeLedgerData.ts'), /computeMarketBreakdown/);
  assert.match(read('src/app/[locale]/ledger/page.tsx'), /marketBreakdown=\{bundle\.marketBreakdown\}/);
  assert.match(read('src/app/[locale]/ledger/page.tsx'), /getLatestPickWaveIds/);
  assert.match(read('src/components/editorial/EditorialLedgerView.tsx'), /<MarketKpiBreakdown/);
  assert.doesNotMatch(read('src/components/editorial/EditorialLedgerView.tsx'), /latestPickWave|latest-pick-wave/);
  assert.doesNotMatch(read('src/components/tennis/TennisLedgerView.tsx'), /MarketKpiBreakdown|marketBreakdown/);
});
