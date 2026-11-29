// tests/epic81/epic81_feed_outlier_guard.test.js
// SALMO EPIC 81: Feed Outlier Sanity Guard Node.js Contract Test
// Verifies that:
// 1. |ln(O_soft / O_sharp)| > 0.35 rejects with OUTLIER_QUOTE_REJECTED
// 2. |1/O_soft - 1/O_sharp| > 0.25 rejects with OUTLIER_QUOTE_REJECTED
// 3. Normal quotes pass validation

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const path = require('path');
const ts = require('typescript');
const Module = require('module');

const origResolveFilename = Module._resolveFilename;
Module._resolveFilename = function (request, parent, isMain, options) {
  if (typeof request === 'string' && request.startsWith('@/')) {
    const mapped = path.join(process.cwd(), 'src', request.slice(2));
    for (const candidate of [mapped, `${mapped}.ts`, `${mapped}.tsx`, path.join(mapped, 'index.ts')]) {
      if (fs.existsSync(candidate)) {
        return origResolveFilename.call(this, candidate, parent, isMain, options);
      }
    }
  }
  return origResolveFilename.call(this, request, parent, isMain, options);
};

require.extensions['.ts'] = function (module, filename) {
  const content = fs.readFileSync(filename, 'utf8');
  const compiled = ts.transpileModule(content, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
  });
  module._compile(compiled.outputText, filename);
};

const { FeedOutlierGuard } = require('../../src/engine/pipeline/feedOutlierGuard.ts');

test('EPIC 81 FeedOutlierGuard: Normal aligned quotes pass', () => {
  const res = FeedOutlierGuard.validateQuote(1.95, 1.90);
  assert.equal(res.valid, true);
  assert.equal(res.rejectionCode, undefined);
});

test('EPIC 81 FeedOutlierGuard: Rejects when |ln(soft/sharp)| > 0.35', () => {
  // soft=1.80, sharp=3.00 -> ln(1.80/3.00) = ln(0.6) = -0.5108 -> abs = 0.5108 > 0.35
  const res = FeedOutlierGuard.validateQuote(1.80, 3.00);
  assert.equal(res.valid, false);
  assert.equal(res.rejectionCode, 'OUTLIER_QUOTE_REJECTED');
  assert.ok(res.logRatio > 0.35);
  assert.ok(res.reason.includes('Outlier Sanity Guard'));
});

test('EPIC 81 FeedOutlierGuard: Rejects when |1/soft - 1/sharp| > 0.25', () => {
  // soft=1.20, sharp=2.00 -> 1/1.2 = 0.8333, 1/2 = 0.5 -> diff = 0.3333 > 0.25
  const res = FeedOutlierGuard.validateQuote(1.20, 2.00);
  assert.equal(res.valid, false);
  assert.equal(res.rejectionCode, 'OUTLIER_QUOTE_REJECTED');
  assert.ok(res.probDiff > 0.25);
});

test('EPIC 81 FeedOutlierGuard: Rejects invalid or negative decimal odds', () => {
  const res1 = FeedOutlierGuard.validateQuote(0.95, 1.95);
  assert.equal(res1.valid, false);
  assert.equal(res1.rejectionCode, 'OUTLIER_QUOTE_REJECTED');

  const res2 = FeedOutlierGuard.validateQuote(NaN, 1.95);
  assert.equal(res2.valid, false);
  assert.equal(res2.rejectionCode, 'OUTLIER_QUOTE_REJECTED');
});
