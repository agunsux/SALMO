const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const Module = require('node:module');
const ts = require('typescript');
const root = path.resolve(__dirname, '..');
const codes = ['E0','E1','E2','E3','I1','I2','D1','T1'];
const seal = 'a'.repeat(64);
const verified = { league_code: 'E0', settlement_status: 'SETTLED', seal_hash: seal };
const overrides = {
  '@/app/api/public/proof/route': { GET: async () => Response.json({ live_forward_ledger: { settled_bets: 10 }, latest_sealed_hashes: [
    { ...verified, user_id: 'secret' }, { ...verified, settlement_status: 'PENDING', selection: 'secret' },
    { ...verified, league_code: 'SC0' }, { ...verified, league_code: 'G1' }, { ...verified, league_code: undefined },
    { ...verified, league_code: 'UNKNOWN' }, { ...verified, settlement_status: '' }, { ...verified, settlement_status: undefined },
    { ...verified, tier: 'SHADOW' }, { ...verified, visibility: 'disabled' }, { ...verified, seal_hash: 'hidden@example.org' },
  ] }) },
  '@/lib/b2b/signals': { SETTLED: ['WIN','HALF_WIN','PUSH','HALF_LOSS','LOSS','VOID'], getB2BProof: async () => ({ metrics: { brier: 0.2, brierN: 1 }, sample: { records: [{ league_code: 'E0', result: 'WIN' }, { league_code: 'SC0', result: 'WIN' }] } }) },
  '@/lib/leagues/leagueCatalog': { PUBLIC_PUBLISHED_LEAGUES: codes.map((code) => ({ code, name: code, country: 'x', policyTier: ['E2','E3'].includes(code) ? 'PILOT_WATCHLIST' : 'GO' })) },
  '@/lib/ledger/ledgerQueries': { summary: async () => ({ byMarket: [] }) },
  '@/lib/markets/marketLabels': { formatMarketLabel: (x) => x },
};
function load(file) {
  const abs = path.join(root, file + '.ts'); const mod = { exports: {} };
  const req = (id) => overrides[id] || (id.startsWith('@/') ? load('src/' + id.slice(2)) : Module.createRequire(abs)(id));
  const js = ts.transpileModule(fs.readFileSync(abs, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  new Function('require', 'module', 'exports', js)(req, mod, mod.exports); return mod.exports;
}
test('discovery assets', () => {
  assert.match(fs.readFileSync(path.join(root, 'public/llms.txt'), 'utf8'), /150–200/);
  assert.equal(JSON.parse(fs.readFileSync(path.join(root, 'public/.well-known/mcp.json'))).tools.length, 4);
  assert.match(fs.readFileSync(path.join(root, 'src/middleware.ts'), 'utf8'), /\.well-known/);
});
test('MCP protocol and safe projection', async () => {
  const { POST } = load('src/app/api/mcp/route');
  const send = (body) => POST(new Request('https://salmo.dev/api/mcp', { method: 'POST', body: typeof body === 'string' ? body : JSON.stringify(body) }));
  const rpc = (method, params = {}) => ({ jsonrpc: '2.0', id: 1, method, params });
  assert.equal((await (await send(rpc('initialize'))).json()).result.protocolVersion, '2025-03-26');
  assert.equal((await send({ jsonrpc: '2.0', method: 'notifications/initialized' })).status, 202);
  assert.deepEqual((await (await send(rpc('ping'))).json()).result, {});
  const list = (await (await send(rpc('tools/list'))).json()).result.tools;
  assert.equal(list.length, 4); assert.ok(list.every((t) => t.annotations.readOnlyHint));
  for (const tool of list) {
    const res = await send(rpc('tools/call', { name: tool.name, arguments: tool.name.includes('sample') ? { limit: 99 } : {} }));
    const text = JSON.stringify(await res.json());
    assert.equal(res.status, 200); assert.doesNotMatch(text, /PENDING|SC0|G1|secret|user_id/);
  }
  for (const code of ['SC0','G1']) assert.equal((await (await send(rpc('tools/call', { name: 'get_salmo_sample_signals', arguments: { league_code: code } }))).json()).error.code, -32602);
  assert.equal((await (await send('bad')).json()).error.code, -32700);
  assert.equal((await (await send({})).json()).error.code, -32600);
  assert.equal((await (await send(rpc('unknown'))).json()).error.code, -32601);
  assert.equal((await send('x'.repeat(16385))).status, 413);
  const proof = await (await send(rpc('tools/call', { name: 'get_salmo_live_proof' }))).json();
  assert.deepEqual(proof.result.structuredContent.latest_settled_sealed_hashes, [verified]);
  const { projectProof } = load('src/lib/mcp/salmoMcp');
  assert.deepEqual(projectProof({ latest_sealed_hashes: [{ ...verified, settlement_status: 'WIN' }] }).latest_settled_sealed_hashes, []);
});