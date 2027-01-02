'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');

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

const sanitizer = loadTs('src/lib/ledger/homepageRscSanitizer.ts');

test('sanitizeHomepageOpenPicks strips all 6 raw bookmaker fields, nested offers, seal_payload, and shadow leagues', () => {
  const pollutedOpenPick = {
    pick_id: '8f9d159a-7b3e-4685-9512-000000000001',
    fixture_key: 'the_odds_api:abc123',
    league_code: 'I1',
    league_name: 'Serie A',
    league_group: 'HIGH_DISPARITY',
    home_team: 'Bologna',
    away_team: 'Juventus',
    kickoff_utc: '2027-01-02T14:00:00Z',
    market: 'ML',
    line: null,
    selection: 'HOME',
    confidence_tier: 'HIGH_CONFIDENCE',
    strategy_tag: 'SHARP_VALUE',
    best_bookmaker: 'unibet_se',
    best_odds: 3.75,
    sharp_open_odds: 3.55,
    sharp_close_odds: 3.60,
    sealed_odds: 3.75,
    bookmaker_offers: [{ bookmaker_key: 'unibet_se', decimal_odds: 3.75 }],
    offers: [{ bookmaker_key: 'unibet_se', bookmaker_label: 'Unibet', decimal_odds: 3.75 }],
    sharp_fair_prob: 0.2790661,
    sharp_fair_odds: 3.5833804249,
    sharp_source: 'pinnacle',
    ev_pct: 4.65,
    model_prob: 0.2815,
    regime: 'MID_SEASON',
    stake_units: 1,
    seal_hash: 'a'.repeat(64),
    seal_payload: 'the_odds_api:abc123|I1|2027-01-02T14:00:00Z|ML||HOME|unibet_se|3.75',
    sealed_at: '2027-01-01T20:37:05Z',
    pnl_units: null,
    closing_sharp_prob: null,
    clv_pct: null,
    clv_evidence: { benchmark_source: 'betfair_exchange_close', raw_close_odds: { home: 3.6 } },
    final_home_goals: null,
    final_away_goals: null,
    settlement_status: 'PENDING',
    settled_at: null,
    isLocked: false,
  };

  const shadowSc0 = { ...pollutedOpenPick, pick_id: 'shadow-sc0', league_code: 'SC0' };
  const shadowG1 = { ...pollutedOpenPick, pick_id: 'shadow-g1', league_code: 'G1' };

  const out = sanitizer.sanitizeHomepageOpenPicks([pollutedOpenPick, shadowSc0, shadowG1]);
  assert.equal(out.length, 1);

  const safe = out[0];
  assert.deepEqual(sanitizer.findForbiddenBookmakerKeys(safe), []);
  const serialized = JSON.stringify(safe);
  for (const forbidden of [
    'best_bookmaker',
    'best_odds',
    'sharp_open_odds',
    'sharp_close_odds',
    'bookmaker_offers',
    'sealed_odds',
    'seal_payload',
    'clv_evidence',
    'unibet_se',
    '3.75',
    'SC0',
    'G1',
  ]) {
    assert.ok(!serialized.includes(forbidden), `Serialized open pick leaked forbidden token: ${forbidden}`);
  }

  // Required safe homepage preview fields preserved
  assert.equal(safe.pick_id, pollutedOpenPick.pick_id);
  assert.equal(safe.league_code, 'I1');
  assert.equal(safe.home_team, 'Bologna');
  assert.equal(safe.away_team, 'Juventus');
  assert.equal(safe.market, 'ML');
  assert.equal(safe.selection, 'HOME');
  assert.equal(safe.ev_pct, 4.65);
  assert.equal(safe.sharp_fair_odds, 3.5833804249);
  assert.equal(safe.sharp_source, 'pinnacle');
  assert.equal(safe.seal_hash, 'a'.repeat(64));
  assert.equal(safe.isLocked, false);
});

test('sanitizeHomepageLockedPicks omits null/empty raw bookmaker keys and shadow leagues', () => {
  const locked = {
    pick_id: '208522bc-33dd-49df-9e82-5dedea90eca1',
    league_code: 'I1',
    league_name: 'Serie A',
    home_team: 'Inter',
    away_team: 'Milan',
    kickoff_utc: '2027-01-03T19:45:00Z',
    market: 'ML',
    confidence_tier: 'STANDARD_VALUE',
    ev_pct: 3.1,
    seal_hash: 'abcdef1234567890fedcba',
    isLocked: true,
    selection: null,
    line: null,
    best_bookmaker: null,
    best_odds: null,
    seal_payload: null,
    bookmaker_offers: [],
    offers: [],
  };
  const shadowLocked = { ...locked, pick_id: 'shadow-locked', league_code: 'SC0' };

  const out = sanitizer.sanitizeHomepageLockedPicks([locked, shadowLocked]);
  assert.equal(out.length, 1);
  assert.deepEqual(sanitizer.findForbiddenBookmakerKeys(out[0]), []);

  const serialized = JSON.stringify(out[0]);
  for (const forbidden of [
    'best_bookmaker',
    'best_odds',
    'sharp_open_odds',
    'sharp_close_odds',
    'bookmaker_offers',
    'sealed_odds',
    'seal_payload',
    '"offers"',
    'SC0',
    'G1',
  ]) {
    assert.ok(!serialized.includes(forbidden), `Serialized locked pick leaked key: ${forbidden}`);
  }
  assert.equal(out[0].seal_hash, 'abcdef123456');
  assert.equal(out[0].ev_pct, 3.1);
  assert.equal(out[0].isLocked, true);
});

test('findForbiddenBookmakerKeys recursively detects nested forbidden fields', () => {
  const hits = sanitizer.findForbiddenBookmakerKeys({
    ok: true,
    items: [{ nested: { best_odds: 2.1, inner: { sharp_close_odds: 2.0 } } }],
  });
  assert.deepEqual(hits.sort(), ['items[0].nested.best_odds', 'items[0].nested.inner.sharp_close_odds']);
});

test('Homepage wires allowlist sanitizer and leaves PickSealDrawer / MatchProofClient canonical verification untouched', () => {
  const pageSrc = read('src/app/[locale]/page.tsx');
  assert.match(pageSrc, /sanitizeHomepageOpenPicks\(/);
  assert.match(pageSrc, /sanitizeHomepageLockedPicks\(/);

  const picksViewSrc = read('src/components/editorial/EditorialPicksView.tsx');
  assert.match(picksViewSrc, /isFullLedgerPick/);
  assert.match(picksViewSrc, /router\.push/);

  const drawerSrc = read('src/components/editorial/PickSealDrawer.tsx');
  assert.match(drawerSrc, /crypto\.subtle\.digest\('SHA-256', new TextEncoder\(\)\.encode\(pick\.seal_payload\)\)/);

  const proofSrc = read('src/components/editorial/MatchProofClient.tsx');
  assert.match(proofSrc, /crypto\.subtle\.digest\('SHA-256', new TextEncoder\(\)\.encode\(pick\.seal_payload\)\)/);
});
