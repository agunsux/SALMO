// SALMO.DEV — EPIC 67A: FourMarketShadowEngine Settlement & EV Precision Test Suite
// Verifies Bug A (Push-line multiplier) and Bug B (Quarter-line stake splitting) fixes.

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const ts = require('typescript');

require.extensions['.ts'] = function (module, filename) {
  const content = fs.readFileSync(filename, 'utf8');
  const compiled = ts.transpileModule(content, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
      resolveJsonModule: true,
    },
  });
  return module._compile(compiled.outputText, filename);
};

const { FourMarketShadowEngine } = require('../src/engine/shadow/fourMarketShadowEngine');

test('EPIC 67A — Section 1: Quarter-Line Settlement Correctness', async (t) => {
  const dummyMatch = {
    canonicalMatchId: 'TEST_MATCH_001',
    providerFixtureId: 99999,
    competition: 'Premier League',
    season: '2025/2026',
    homeTeam: 'Home FC',
    awayTeam: 'Away FC',
    kickoffAt: '2026-11-17T20:00:00Z',
    homeExpectedGoals: 1.5,
    awayExpectedGoals: 1.2,
  };

  await t.test('1. Line -0.25 draw (0-0) settles as HALF_LOSS (-0.5 units)', () => {
    const odds = [{
      market: 'AH',
      selection: 'Home FC -0.25',
      side: 'HOME',
      handicapLine: -0.25,
      bookmaker: 'Bet365',
      odds: 1.95,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 0, 0);
    assert.equal(settled.settlementResult, 'HALF_LOSS');
    assert.equal(settled.profitUnits, -0.5);
    assert.equal(settled.stakeUnits, 1.0);
  });

  await t.test('2. Line +0.25 draw (0-0) settles as HALF_WIN (+0.475 units on 1.95 odds)', () => {
    const odds = [{
      market: 'AH',
      selection: 'Away FC +0.25',
      side: 'AWAY',
      handicapLine: 0.25,
      bookmaker: 'Bet365',
      odds: 1.95,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 0, 0);
    assert.equal(settled.settlementResult, 'HALF_WIN');
    assert.equal(settled.profitUnits, 0.475); // (1.95 - 1) / 2 = 0.475
    assert.equal(settled.stakeUnits, 1.0);
  });

  await t.test('3. Line -0.75 1-goal win (1-0) settles as HALF_WIN', () => {
    const odds = [{
      market: 'AH',
      selection: 'Home FC -0.75',
      side: 'HOME',
      handicapLine: -0.75,
      bookmaker: 'Bet365',
      odds: 2.05,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 1, 0);
    assert.equal(settled.settlementResult, 'HALF_WIN');
    assert.equal(settled.profitUnits, 0.525); // (2.05 - 1) / 2 = 0.525
  });

  await t.test('4. Line +0.75 1-goal loss (1-0 for Home) settles as HALF_LOSS', () => {
    const odds = [{
      market: 'AH',
      selection: 'Away FC +0.75',
      side: 'AWAY',
      handicapLine: 0.75,
      bookmaker: 'Bet365',
      odds: 1.85,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 1, 0);
    assert.equal(settled.settlementResult, 'HALF_LOSS');
    assert.equal(settled.profitUnits, -0.5);
  });
});

test('EPIC 67A — Section 2: Push-Line Settlement & Bug A Validation', async (t) => {
  const dummyMatch = {
    canonicalMatchId: 'TEST_MATCH_PUSH',
    providerFixtureId: 99998,
    competition: 'Premier League',
    season: '2025/2026',
    homeTeam: 'Home FC',
    awayTeam: 'Away FC',
    kickoffAt: '2026-11-17T20:00:00Z',
    homeExpectedGoals: 1.3,
    awayExpectedGoals: 1.3,
  };

  await t.test('1. AH 0.0 draw (1-1) settles as PUSH (0 profit, stake returned)', () => {
    const odds = [{
      market: 'AH',
      selection: 'Home FC 0.0',
      side: 'HOME',
      handicapLine: 0.0,
      bookmaker: 'Bet365',
      odds: 1.90,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 1, 1);
    assert.equal(settled.settlementResult, 'PUSH');
    assert.equal(settled.profitUnits, 0.0);
    assert.equal(settled.stakeUnits, 1.0);
  });

  await t.test('2. Exact EV formulation eliminates Bug A (no multiplication of returned stake)', () => {
    // Construct a synthetic match with exact known probabilities
    const odds = [{
      market: 'AH',
      selection: 'Home FC 0.0',
      side: 'HOME',
      handicapLine: 0.0,
      bookmaker: 'Bet365',
      odds: 3.00, // High decimal odds where Bug A is most pronounced
      capturedAt: '2026-11-17T18:00:00Z',
    }];

    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);

    // In a symmetric match (hg = ag = 1.3), for AH 0.0:
    // win ~ 36.8%, push ~ 26.4%, loss ~ 36.8%.
    // Exact EV: win * (3 - 1) + push * 0 + loss * (-1) = 0.368 * 2 - 0.368 = +36.8%.
    // Original Buggy EV in fourMarketShadowEngine:
    // P_model = win + 0.5 * push = 0.368 + 0.132 = 0.500 (50%).
    // Buggy EV = 0.500 * 3.0 - 1 = +50.0% (overstated by +13.2% because it assumed 0.5 * push gets multiplied by 3.0).
    const estimatedPush = 0.264;
    const buggyEV = Number((((pred.modelProbability / 100 + 0.5 * estimatedPush) * 3.00 - 1) * 100).toFixed(2));
    
    assert.ok(pred.expectedValue < buggyEV, `Exact EV (${pred.expectedValue}%) must be strictly lower than Buggy EV (${buggyEV}%) for O = 3.00`);
    assert.ok(Math.abs(pred.expectedValue - 36.79) < 1.0, `Exact EV should be ~36.8%, got ${pred.expectedValue}%`);
  });
});

test('EPIC 67A — Section 3: Over/Under Settlement & EV Precision', async (t) => {
  const dummyMatch = {
    canonicalMatchId: 'TEST_MATCH_OU',
    providerFixtureId: 99997,
    competition: 'Premier League',
    season: '2025/2026',
    homeTeam: 'Home FC',
    awayTeam: 'Away FC',
    kickoffAt: '2026-11-17T20:00:00Z',
    homeExpectedGoals: 1.4,
    awayExpectedGoals: 1.1,
  };

  await t.test('1. Over 2.25 on 2 goals settles as HALF_LOSS', () => {
    const odds = [{
      market: 'OU',
      selection: 'Over 2.25',
      totalLine: 2.25,
      bookmaker: 'Bet365',
      odds: 1.95,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 1, 1); // 2 goals
    assert.equal(settled.settlementResult, 'HALF_LOSS');
    assert.equal(settled.profitUnits, -0.5);
  });

  await t.test('2. Under 2.25 on 2 goals settles as HALF_WIN', () => {
    const odds = [{
      market: 'OU',
      selection: 'Under 2.25',
      totalLine: 2.25,
      bookmaker: 'Bet365',
      odds: 1.90,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 1, 1); // 2 goals
    assert.equal(settled.settlementResult, 'HALF_WIN');
    assert.equal(settled.profitUnits, 0.45); // (1.90 - 1) / 2 = 0.45
  });

  await t.test('3. Over 2.0 on 2 goals settles as PUSH', () => {
    const odds = [{
      market: 'OU',
      selection: 'Over 2.0',
      totalLine: 2.0,
      bookmaker: 'Bet365',
      odds: 1.85,
      capturedAt: '2026-11-17T18:00:00Z',
    }];
    const [pred] = FourMarketShadowEngine.evaluateMatch(dummyMatch, odds);
    pred.predictionStatus = 'QUALIFIED_VALUE_BET';

    const settled = FourMarketShadowEngine.settleRecord(pred, 2, 0); // 2 goals
    assert.equal(settled.settlementResult, 'PUSH');
    assert.equal(settled.profitUnits, 0.0);
  });
});
