const test = require('node:test');
const assert = require('node:assert/strict');
const { settleAsianTotal, settleAsianHandicap, settleMoneyline, settleBtts, exactEv } = require('../src/lib/ledger/settlement.ts');

test('Asian totals settle signed quarter lines and whole refunds', () => {
  for (const [line, goals, o, u] of [[.75,1,'HALF_WIN','HALF_LOSS'],[1.75,2,'HALF_WIN','HALF_LOSS'],[2,2,'PUSH','PUSH'],[2.25,2,'HALF_LOSS','HALF_WIN'],[2.75,3,'HALF_WIN','HALF_LOSS'],[3,3,'PUSH','PUSH'],[4,4,'PUSH','PUSH']]) {
    assert.equal(settleAsianTotal(goals, 0, line, 'OVER', 2).status, o);
    assert.equal(settleAsianTotal(0, goals, line, 'UNDER', 2).status, u);
  }
  assert.throws(() => settleAsianTotal(1, 0, 1.24, 'OVER', 2));
});

test('AH, moneyline, BTTS and EV use flat-stake net returns', () => {
  assert.deepEqual(settleAsianHandicap(1,0,-.75,'HOME',2), {status:'HALF_WIN',pnl:.5});
  assert.deepEqual(settleAsianHandicap(1,0,.75,'AWAY',2), {status:'HALF_LOSS',pnl:-.5});
  assert.equal(settleMoneyline(2,2,'DRAW',2).status,'WIN');
  assert.equal(settleBtts(2,0,'NO',2).status,'WIN');
  assert.ok(Math.abs(exactEv({WIN:.4,HALF_WIN:.1,PUSH:.1,HALF_LOSS:.1,LOSS:.3},2)-.1)<1e-12);
});