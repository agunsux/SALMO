import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import worker, { dispatch, resolveSlot } from '../src/index.js';

const football = 'salmo-prematch-scan-and-settle.yml';
const tennis = 'salmo-tennis-beta.yml';
const booster = '17 9 * * TUE,THU,SAT,SUN';
const weekendFull = '17 8,14 * * FRI,SAT';
const prod = { external_cron: 'true', live_preview: 'false', core_only: 'false' };
const scan = (scan_mode, provider, days, max_calls) => [football, { ...prod, mode: 'scan', scan_mode, provider, days, max_calls }];
const cases = [
  ['17 23 * * *', '2026-12-15T23:17:00Z', [football, { ...prod, mode: 'settle' }]],
  ['23 3 * * *', '2026-12-16T03:23:00Z', [tennis, { external_cron: 'true', mode: 'both', dry_run: 'false' }]],
  [weekendFull, '2026-12-18T08:17:00Z', scan('full', 'oddspapi', '4', '18')],
  [weekendFull, '2026-12-19T08:17:00Z', scan('full', 'oddspapi', '4', '18')],
  [booster, '2026-12-15T09:17:00Z', scan('ml-booster', 'auto', '3', '8')],
  [booster, '2026-12-17T09:17:00Z', scan('ml-booster', 'auto', '4', '8')],
  [weekendFull, '2026-12-18T14:17:00Z', scan('ml-booster', 'the_odds_api', '3', '8')],
  [booster, '2026-12-19T09:17:00Z', scan('ml-booster', 'the_odds_api', '3', '8')],
  [booster, '2026-12-20T09:17:00Z', scan('ml-booster', 'auto', '3', '8')],
];
const env = { GITHUB_DISPATCH_TOKEN: 'unit-test-only' };

for (const [cron, date, [workflow, inputs]] of cases) {
  test(`scheduled payload: ${date}`, async () => {
    const slot = resolveSlot({ cron, scheduledTime: Date.parse(date) });
    assert.deepEqual(slot, [workflow, inputs]);
    assert.equal(await dispatch(slot, env, async (url, init) => {
      assert.equal(url, `https://api.github.com/repos/agunsux/SALMO/actions/workflows/${workflow}/dispatches`);
      assert.equal(init.method, 'POST');
      assert.equal(init.redirect, 'manual');
      assert.equal(init.headers.Authorization, 'Bearer unit-test-only');
      assert.deepEqual(JSON.parse(init.body), { ref: 'main', inputs });
      return { status: 200 };
    }), 200);
  });
}

test('Wrangler declares exactly the tested triggers within the Free limit', () => {
  const toml = readFileSync(new URL('../wrangler.toml', import.meta.url), 'utf8');
  const crons = JSON.parse(toml.match(/^crons = (.+)$/m)[1]);
  assert.deepEqual(crons, [...new Set(cases.map(([cron]) => cron))]);
  assert.ok(crons.length <= 4);
});

test('unknown, invalid, and off-schedule events cannot dispatch', async () => {
  for (const input of [{ cron: 'unknown' }, { cron: booster, scheduledTime: 0 },
    { cron: booster, scheduledTime: Date.parse('2026-12-14T09:17:00Z') }]) {
    assert.equal(resolveSlot(input), null);
    await assert.rejects(worker.scheduled(input, env), /Unsupported/);
  }
});

test('smoke test dispatch has no production inputs', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async (_, init) => {
    assert.deepEqual(JSON.parse(init.body), { ref: 'main', inputs: { dispatch_test: 'true' } });
    return { status: 204 };
  });
  await worker.scheduled({ cron: booster, scheduledTime: Date.parse(cases[4][1]) }, { ...env, DISPATCH_TEST_ONLY: 'true' });
  assert.equal(fetch.mock.callCount(), 1);
});

test('missing token, HTTP error and transport error are safe and not retried', async () => {
  const slot = cases[0][2];
  let calls = 0;
  const forbidden = async () => { calls++; return { status: 403 }; };
  await assert.rejects(dispatch(slot, {}, forbidden), /not configured/);
  assert.equal(calls, 0);
  await assert.rejects(dispatch(slot, env, forbidden), /HTTP 403/);
  await assert.rejects(dispatch(slot, env, async () => {
    calls++;
    throw new Error('unit-test-only');
  }), (err) => /transport error/.test(err.message) && !err.message.includes('unit-test-only'));
  assert.equal(calls, 2);
});

test('dispatch works with Workers legacy redirect modes and does not follow a 307', async () => {
  const slot = [football, { dispatch_test: 'true' }];
  const send = (status) => async (_url, init) => {
    if (!['manual', 'follow'].includes(init.redirect)) throw new TypeError('Invalid redirect value');
    assert.equal(init.redirect, 'manual');
    return new Response(null, { status, headers: status === 307 ? { Location: 'https://example.invalid/' } : {} });
  };
  assert.equal(await dispatch(slot, env, send(204)), 204);
  await assert.rejects(dispatch(slot, env, send(307)), /HTTP 307/);
});
