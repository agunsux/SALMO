const test = require('node:test');
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { formatFinalScore, scoreFields } = require('../src/lib/ledger/finalScore.ts');

test('FT requires a graded result and two nonnegative integers', () => {
  assert.equal(formatFinalScore('PUSH', 0, 0), '0–0');
  assert.equal(formatFinalScore('HALF_WIN', 2, 1), '2–1');
  assert.equal(formatFinalScore('LOSS', 2, 1, true), '2-1');
  for (const n of [null, undefined, -1, 0.5, NaN, '0']) assert.equal(formatFinalScore('WIN', n, 0), null);
  for (const s of ['VOID', 'PENDING']) assert.equal(formatFinalScore(s, 0, 0), null);
  assert.equal(scoreFields({ settlement_status: 'WIN', final_home_goals: 2, final_away_goals: 1 }).final_score, '2–1');
});

test('homepage score stays inside the existing single-line drift preview', () => {
  const view = readFileSync('src/components/editorial/NoSignalMarketIntelligence.tsx', 'utf8');
  assert.match(view, /<p className="[^"\n]*truncate[^"\n]*">\s*\{row.match_label\} \{row.final_score/);
  assert.doesNotMatch(readFileSync('src/app/[locale]/page.tsx', 'utf8'), /final_score|SettledLedgerRows/);
});