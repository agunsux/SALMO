const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const root = path.join(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');

function loadTs(file, mocks = {}) {
  const { outputText } = ts.transpileModule(read(file), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  const customRequire = (req) => (req in mocks ? mocks[req] : require(req));
  new Function('exports', 'module', 'require', outputText)(mod.exports, mod, customRequire);
  return mod.exports;
}

const mi = loadTs('src/lib/ledger/marketIntelligence.ts');

test('extractRecentMarketDrift calculates opening vs closing fair odds, drift pp, and direction', () => {
  const rows = [
    {
      pick_id: 'older-pick',
      league_code: 'I1',
      home_team: 'Milan',
      away_team: 'Roma',
      selection: 'HOME',
      kickoff_utc: '2026-12-02T19:45:00Z',
      settled_at: '2026-12-02T22:00:00Z',
      sharp_fair_odds: 2.0, // 50.0%
      closing_sharp_prob: 0.45, // 45.0% -> drifted (-5.0pp)
      clv_pct: -5.0,
    },
    {
      pick_id: 'latest-pick',
      league_code: 'E0',
      home_team: 'Arsenal',
      away_team: 'Chelsea',
      selection: 'HOME',
      kickoff_utc: '2026-12-05T15:00:00Z',
      settled_at: '2026-12-05T17:15:00Z',
      sharp_fair_odds: 2.5, // 40.0%
      closing_sharp_prob: 0.44, // 44.0% -> steamed (+4.0pp)
      clv_pct: 4.1,
    },
    {
      pick_id: 'flat-pick',
      league_code: 'T1',
      home_team: 'Fenerbahce',
      away_team: 'Besiktas',
      selection: 'DRAW',
      kickoff_utc: '2026-12-03T18:00:00Z',
      settled_at: '2026-12-03T20:15:00Z',
      sharp_fair_odds: 3.3333, // 30.0%
      closing_sharp_prob: 0.301, // +0.1pp -> flat
      clv_pct: 0.1,
    },
  ];

  const drift = mi.extractRecentMarketDrift(rows, 2);
  assert.equal(drift.length, 2);
  assert.equal(drift[0].pick_id, 'latest-pick');
  assert.equal(drift[0].opening_fair_prob, 40.0);
  assert.equal(drift[0].closing_sharp_prob, 44.0);
  assert.equal(drift[0].closing_fair_odds, 2.27);
  assert.equal(drift[0].drift_pct_pts, 4.0);
  assert.equal(drift[0].direction, 'steamed');

  assert.equal(drift[1].pick_id, 'flat-pick');
  assert.equal(drift[1].direction, 'flat');

  const allDrift = mi.extractRecentMarketDrift(rows, 5);
  assert.equal(allDrift[2].pick_id, 'older-pick');
  assert.equal(allDrift[2].direction, 'drifted');
});

test('computeWeeklySettlementRecap aggregates only 7-day settled rows and excludes PENDING', () => {
  const nowMs = Date.parse('2026-12-08T12:00:00Z');
  const rows = [
    {
      league_code: 'I1',
      settlement_status: 'WIN',
      settled_at: '2026-12-07T22:00:00Z',
      kickoff_utc: '2026-12-07T19:45:00Z',
      pnl_units: 1.25,
      clv_pct: 3.0,
    },
    {
      league_code: 'E0',
      settlement_status: 'LOSS',
      settled_at: '2026-12-06T20:00:00Z',
      kickoff_utc: '2026-12-06T17:30:00Z',
      pnl_units: -1.0,
      clv_pct: 1.0,
    },
    {
      league_code: 'I1',
      settlement_status: 'VOID',
      settled_at: '2026-12-05T16:00:00Z',
      kickoff_utc: '2026-12-05T14:00:00Z',
      pnl_units: 0,
      clv_pct: null,
    },
    {
      league_code: 'T1',
      settlement_status: 'PENDING',
      settled_at: null,
      kickoff_utc: '2026-12-08T19:00:00Z',
      pnl_units: null,
      clv_pct: null,
    },
    {
      league_code: 'D1',
      settlement_status: 'WIN',
      settled_at: '2026-11-25T20:00:00Z', // older than 7 days
      kickoff_utc: '2026-11-25T17:30:00Z',
      pnl_units: 2.0,
      clv_pct: 5.0,
    },
  ];

  const recap = mi.computeWeeklySettlementRecap(rows, nowMs, 7);
  assert.equal(recap.settled_count, 3);
  assert.equal(recap.wins, 1);
  assert.equal(recap.losses, 1);
  assert.equal(recap.voids, 1);
  assert.equal(recap.net_pnl_units, 0.25);
  assert.equal(recap.win_rate_pct, 50.0);
  assert.equal(recap.mean_clv_pct, 2.0);
  assert.equal(recap.by_league[0].league_code, 'I1');
  assert.equal(recap.by_league[0].net_pnl_units, 1.25);
});

test('computeMiniKelly handles +EV, 0.25x vs 0.5x scaling, negative EV zero stake, and maxCapPct', () => {
  const quarter = mi.computeMiniKelly({
    bankroll: 1000,
    winProbPct: 55,
    decimalOdds: 2.0,
    kellyFraction: 0.25,
  });
  // EV = 0.55 * 2.0 - 1 = 0.10 (10%), full Kelly = 10%, 0.25x = 2.5% -> 25
  assert.equal(quarter.isPositiveEv, true);
  assert.equal(quarter.evPct, 10.0);
  assert.equal(quarter.fullKellyPct, 10.0);
  assert.equal(quarter.fractionPct, 2.5);
  assert.equal(quarter.recommendedStake, 25);

  const halfCapped = mi.computeMiniKelly({
    bankroll: 1000,
    winProbPct: 70,
    decimalOdds: 2.0,
    kellyFraction: 0.5,
    maxCapPct: 5,
  });
  // full Kelly = 40%, 0.5x = 20%, capped to 5% -> 50
  assert.equal(halfCapped.fractionPct, 5);
  assert.equal(halfCapped.recommendedStake, 50);

  const negEv = mi.computeMiniKelly({
    bankroll: 1000,
    winProbPct: 45,
    decimalOdds: 2.0,
    kellyFraction: 0.25,
  });
  assert.equal(negEv.isPositiveEv, false);
  assert.equal(negEv.recommendedStake, 0);
  assert.equal(negEv.fractionPct, 0);
});

test('getNoSignalCopy returns localized EN/ID copy and UI/pages wire NoSignalMarketIntelligence', () => {
  assert.match(mi.getNoSignalCopy('en').title, /No \+EV Edge Today/i);
  assert.match(mi.getNoSignalCopy('id').title, /Tidak Ada Sinyal \+EV Hari Ini/i);

  const picksViewSrc = read('src/components/editorial/EditorialPicksView.tsx');
  assert.match(picksViewSrc, /NoSignalMarketIntelligence/);
  assert.match(picksViewSrc, /marketDrift/);
  assert.match(picksViewSrc, /weeklyRecap/);

  const memberAccessSrc = read('src/components/editorial/MemberAccess.tsx');
  assert.match(memberAccessSrc, /marketDrift/);
  assert.match(memberAccessSrc, /weeklyRecap/);

  const picksPageSrc = read('src/app/[locale]/picks/page.tsx');
  assert.match(picksPageSrc, /extractRecentMarketDrift/);
  assert.match(picksPageSrc, /computeWeeklySettlementRecap/);

  const homePageSrc = read('src/app/[locale]/page.tsx');
  assert.match(homePageSrc, /extractRecentMarketDrift/);
  assert.match(homePageSrc, /computeWeeklySettlementRecap/);
});
