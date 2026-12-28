const fs = require('node:fs');
const policy = 'derived_probabilities_and_calibration_only_no_raw_third_party_odds';
const object = (properties) => ({ type: 'object', additionalProperties: false, required: Object.keys(properties), properties });
const str = { type: 'string' };
const num = { type: ['number', 'null'] };
const count = { type: ['integer', 'null'], minimum: 0 };
const ref = (name) => ({ $ref: `#/components/schemas/${name}` });
const schemas = {
  Benchmark: object({ matched_count: count, settled_count: count, mean_clv_pct: num, median_clv_pct: num,
    beat_close_pct: num, std_error_pct: num,
    ci_95: { type: ['array', 'null'], minItems: 2, maxItems: 2, items: { type: 'number' } } }),
  AuditCount: object({ batches: count, picks: count }),
  Coverage: { ...object({ blended: { const: false, type: 'boolean' },
    covered_count: count, settled_count: count, coverage_pct: num, pin_only_count: count,
    bfe_only_count: count, overlap_count: count, unmatched_count: count, double_count_delta: { type: 'integer', const: 0 } }), required: ['blended'] },
  Proof: object({ as_of_utc: { type: 'string', format: 'date-time' }, validation_gate: { const: '150-200 settled picks', type: 'string' },
    settled_picks: count, pending_picks: count, primary_pinnacle_clv: ref('Benchmark'), secondary_bfe_clv: ref('Benchmark'),
    sharp_clv_coverage: ref('Coverage'), brier_score: { ...num, minimum: 0, maximum: 1 }, brier_n: count,
    market_breakdown: { type: 'array', items: object({ market: { type: 'string', enum: ['Moneyline', 'Asian Handicap'] }, settled_picks: count, mean_clv_pct: num }) },
    chain_seal_audit: object(Object.fromEntries(['pre_kickoff', 'post_kickoff', 'failed', 'not_configured', 'not_confirmed_pre_kickoff'].map(k => [k, ref('AuditCount')]))),
    data_policy: { type: 'string', const: policy } }),
  Leagues: object({ leagues: { type: 'array', minItems: 8, maxItems: 8, items: object({
    code: { type: 'string', enum: ['E0', 'E1', 'I1', 'I2', 'D1', 'T1', 'E2', 'E3'] }, name: str, country: str,
    tier: { type: 'string', enum: ['GO', 'PILOT'] }, badge: { type: 'string', enum: ['GO', 'Pilot · Building Track Record'] },
  }) }, active_markets: { type: 'array', const: ['Moneyline 1X2', 'gated Asian Handicap'], items: str },
  pruned_markets_note: str, data_policy: { type: 'string', const: policy } }),
  Overview: object({ name: { type: 'string', const: 'SALMO' }, positioning: str, validation_status: str,
    endpoints: { type: 'array', items: str }, docs_url: { type: 'string', format: 'uri' },
    ledger_url: { type: 'string', format: 'uri' }, b2b_url: { type: 'string', format: 'uri' },
    redistribution_policy: { type: 'string', const: policy }, discovery_tier: str }),
  Error: object({ error: str }),
};
const emptyBenchmark = Object.fromEntries(Object.keys(schemas.Benchmark.properties).map(k => [k, null]));
const proof = { as_of_utc: '2026-12-28T00:00:00.000Z', validation_gate: '150-200 settled picks', settled_picks: 10, pending_picks: 0,
  primary_pinnacle_clv: { ...emptyBenchmark, matched_count: 8, settled_count: 10, mean_clv_pct: 1.2 },
  secondary_bfe_clv: { ...emptyBenchmark, matched_count: 4, settled_count: 10, mean_clv_pct: 0.8 },
  sharp_clv_coverage: { blended: false, covered_count: 9, settled_count: 10, coverage_pct: 90, pin_only_count: 5, bfe_only_count: 1, overlap_count: 3, unmatched_count: 1, double_count_delta: 0 },
  brier_score: 0.2, brier_n: 10, market_breakdown: [{ market: 'Moneyline', settled_picks: 10, mean_clv_pct: 1.2 }],
  chain_seal_audit: Object.fromEntries(Object.keys(schemas.Proof.properties.chain_seal_audit.properties).map(k => [k, { batches: null, picks: null }])), data_policy: policy };
const catalog = require('node:module');
const ts = require('typescript');
function load(file) {
  const abs = require('node:path').resolve(file + '.ts'); const mod = { exports: {} };
  const req = id => id === '@/app/api/public/proof/route' ? {} : id === '@/lib/b2b/signals' ? {} : id === '@/lib/ledger/ledgerQueries' ? {} : id.startsWith('@/') ? load('src/' + id.slice(2)) : catalog.createRequire(abs)(id);
  new Function('require', 'module', 'exports', ts.transpileModule(fs.readFileSync(abs, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText)(req, mod, mod.exports);
  return mod.exports;
}
const builders = load('src/lib/mcp/salmoMcp');
const paths = {};
for (const [endpoint, name, example, seconds] of [['proof', 'Proof', proof, 60], ['leagues', 'Leagues', builders.publicLeagueCatalog(), 300], ['overview', 'Overview', builders.publicOverview(), 300]]) {
  paths[`/api/v1/${endpoint}`] = { get: { operationId: `getSalmo${name}`, summary: `Read SALMO ${endpoint}`, security: [],
    description: endpoint === 'proof' ? 'Live aggregate evidence only. Pinnacle and Betfair Exchange benchmarks are separate, never blended. Null means unavailable. The example is illustrative, not a live performance claim. Only active public market aggregates are included.' : 'Public read-only discovery; no authentication or payment required.',
    responses: { '200': { description: 'Derived analytics; example values are illustrative, not live evidence.', headers: {
      'Cache-Control': { schema: { type: 'string' }, example: `public, s-maxage=${seconds}, stale-while-revalidate=300` },
      'Access-Control-Allow-Origin': { schema: { type: 'string', const: '*' } },
      'Access-Control-Allow-Methods': { schema: { type: 'string', const: 'GET, OPTIONS' } },
    }, content: { 'application/json': { schema: ref(name), example } } },
    ...(endpoint === 'proof' ? { '503': { description: 'Evidence unavailable; Cache-Control: no-store. No fabricated fallback.', content: { 'application/json': { schema: ref('Error'), example: { error: 'Public calibration evidence unavailable' } } } } } : {}) } } };
}
const spec = { openapi: '3.1.0', jsonSchemaDialect: 'https://json-schema.org/draft/2020-12/schema',
  info: { title: 'SALMO Derived Public Analytics API', version: '1.0.0',
    description: 'Analytics-only, derived calibration outputs, zero raw third-party bookmaker odds, $0/call public read-only discovery tier. Quantitative Sports Probability & Prediction-Market Calibration Analytics. Eight European football leagues; pre-kickoff SHA-256 seals; separate unblended Pinnacle and Betfair Exchange CLV. Forward validation: 150-200 settled picks. No execution or pending selections.',
    contact: { name: 'SALMO B2B', url: 'https://salmo.dev/en/b2b' } },
  servers: [{ url: 'https://salmo.dev' }], externalDocs: { url: 'https://salmo.dev/en/api-docs' }, security: [], paths, components: { schemas } };
fs.writeFileSync('public/openapi.json', JSON.stringify(spec, null, 2) + '\n');
