const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const read = (name) => fs.readFileSync(path.join(root, name), 'utf8');

test('ledger coverage and CTA are explicitly gated', () => {
  const view = read('src/components/editorial/EditorialLedgerView.tsx');
  assert.match(view, /clv_matched_count.*total_settled_bets/);
  assert.match(view, /MONETIZATION_ENABLED \? dict\.pricing\.proCta : dict\.ledger\.validationButton/);
  assert.match(read('src/app/api/public/proof/route.ts'), /clv_matched_count/);
});

test('telegram inactive channel has a separate honest display', () => {
  const page = read('src/app/[locale]/ledger/page.tsx');
  assert.match(page, /not_configured\.batches > 0/);
  assert.match(page, /pending channel activation/);
  assert.match(page, /sealPolicy/);
});