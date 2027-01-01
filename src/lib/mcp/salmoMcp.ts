import { GET as getProof } from '@/app/api/public/proof/route';
import { getB2BProof, SETTLED } from '@/lib/b2b/signals';
import { PUBLIC_PUBLISHED_LEAGUES } from '@/lib/leagues/leagueCatalog';
import { summary } from '@/lib/ledger/ledgerQueries';
import { formatMarketLabel } from '@/lib/markets/marketLabels';
import { X_HANDLE, X_URL, TELEGRAM_BOT_HANDLE, TELEGRAM_BOT_URL } from '@/lib/config/community';

export const socialLinks = { x: { handle: X_HANDLE, url: X_URL }, telegram_bot: { handle: TELEGRAM_BOT_HANDLE, url: TELEGRAM_BOT_URL } };

const PUBLIC_LEAGUE_CODES = new Set(PUBLIC_PUBLISHED_LEAGUES.map((league) => league.code));
const codes = PUBLIC_LEAGUE_CODES;
const names = ['get_salmo_live_proof', 'get_salmo_sample_signals', 'get_salmo_league_catalog', 'get_salmo_b2b_overview'] as const;
const descriptions = {
  get_salmo_live_proof: 'Read live aggregate calibration evidence for 8 public European football leagues: separate, unblended Pinnacle and Betfair Exchange CLV, Brier score, and pre-kickoff SHA-256 seal audit. No raw third-party quotes or pending selections.',
  get_salmo_sample_signals: 'Read up to 3 settled SALMO probability sample records from the 8 public European football leagues. Optional public league filter; no pending selections. Analytics only, not execution advice.',
  get_salmo_league_catalog: 'List exactly 8 public European football leagues: 6 Core GO and 2 Pilot · Building Track Record. Moneyline 1X2 and gated Asian Handicap scope; pruned markets are not active products.',
  get_salmo_b2b_overview: 'Discover SALMO quantitative sports probability and prediction-market calibration analytics, public REST documentation, and validation-gated B2B access. Unblended Pinnacle and Betfair Exchange CLV; pre-kickoff SHA-256 ledger.',
};
export const tools = names.map((name) => ({
  name,
  description: descriptions[name],
  inputSchema: name === 'get_salmo_sample_signals'
    ? { type: 'object', properties: { limit: { type: 'number' }, league_code: { type: 'string', enum: [...codes] } }, additionalProperties: false }
    : { type: 'object', properties: {}, additionalProperties: false },
  annotations: { readOnlyHint: true, openWorldHint: false },
}));

type JsonObject = Record<string, unknown>;
const obj = (value: unknown): JsonObject => value && typeof value === 'object' && !Array.isArray(value) ? value as JsonObject : {};
const numeric = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? value : null;
export const DATA_POLICY = 'derived_probabilities_and_calibration_only_no_raw_third_party_odds';
export const SCHEMA_VERSION = '1.0';
export const VALIDATION_GATE = '150-200 settled picks';

const REGISTERED_LEAGUES_COUNT = 10;

export function publicLeagueCatalog() {
  const publicCount = PUBLIC_PUBLISHED_LEAGUES.length;
  return {
    schema_version: SCHEMA_VERSION,
    generated_at_utc: new Date().toISOString(),
    freshness_note: 'Public league catalog metadata; edge-cached for 300s (stale-while-revalidate=300).',
    registered_leagues_count: REGISTERED_LEAGUES_COUNT,
    public_leagues_count: publicCount,
    shadow_leagues_count: Math.max(0, REGISTERED_LEAGUES_COUNT - publicCount),
    leagues: PUBLIC_PUBLISHED_LEAGUES.map(({ code, name, country, policyTier }) => ({ code, name, country, tier: policyTier === 'GO' ? 'GO' : 'PILOT', badge: policyTier === 'GO' ? 'GO' : 'Pilot · Building Track Record' })),
    active_markets: ['Moneyline 1X2', 'gated Asian Handicap'],
    market_status: {
      moneyline_1x2: 'active',
      asian_handicap: 'active_gated',
      over_under_2_5: 'disabled_legacy',
      btts: 'shadow_only',
    },
    pruned_markets_note: 'O/U 2.5 is disabled/legacy and BTTS is shadow-only; neither is an active public product.',
    data_policy: DATA_POLICY,
  };
}

export function publicOverview() {
  return {
    schema_version: SCHEMA_VERSION,
    generated_at_utc: new Date().toISOString(),
    freshness_note: 'Public API overview metadata; edge-cached for 300s (stale-while-revalidate=300).',
    validation_gate: VALIDATION_GATE,
    name: 'SALMO',
    positioning: 'Quantitative Sports Probability & Prediction-Market Calibration Analytics',
    validation_status: 'Forward validation toward 150-200 settled picks; paid live signals remain locked (HTTP 503) until validation and provisioning.',
    endpoints: ['/api/v1/proof', '/api/v1/leagues', '/api/v1/overview', '/api/mcp', '/openapi.json', '/llms.txt', '/.well-known/mcp.json'],
    docs_url: 'https://salmo.dev/en/api-docs',
    ledger_url: 'https://salmo.dev/en/ledger',
    b2b_url: 'https://salmo.dev/en/b2b',
    redistribution_policy: DATA_POLICY,
    discovery_tier: '$0/call public read-only discovery tier',
  };
}

/** Explicit allowlist: never copy arbitrary fields from a public feed into MCP. */
export function projectProof(value: unknown) {
  const proof = obj(value);
  const live = obj(proof.live_forward_ledger);
  const audit = obj(proof.chain_seal_audit);
  const entries = Array.isArray(proof.latest_sealed_hashes) ? proof.latest_sealed_hashes : [];
  const latest = entries.map(obj).filter((p) => typeof p.league_code === 'string' && PUBLIC_LEAGUE_CODES.has(p.league_code)
    && p.settlement_status === 'SETTLED'
    && ['tier', 'visibility', 'confidence_tier', 'status'].every((key) => !Object.hasOwn(p, key)
      || (typeof p[key] === 'string' && !['SHADOW', 'DISABLED'].includes(p[key].trim().toUpperCase())))
    && typeof p.seal_hash === 'string' && /^[a-f0-9]{64}$/i.test(p.seal_hash))
    .map((p) => ({ league_code: p.league_code, settlement_status: p.settlement_status, seal_hash: p.seal_hash }));
  const auditCounts = Object.fromEntries(['pre_kickoff', 'post_kickoff', 'failed', 'not_configured', 'not_confirmed_pre_kickoff']
    .map((key) => [key, { batches: numeric(obj(audit[key]).batches), picks: numeric(obj(audit[key]).picks) }]));
  const rawCov = obj(live.sharp_clv_coverage);
  const rawCi = obj(proof.confidence_intervals);
  const rawGates = obj(proof.validation_gates);
  const ciPair = (value: unknown) => Array.isArray(value) && value.length === 2 && numeric(value[0]) !== null && numeric(value[1]) !== null
    ? [numeric(value[0]), numeric(value[1])] : null;
  const benchmark = (value: unknown) => {
    const row = obj(value);
    const matched = numeric(row.matched_count);
    const settled = numeric(row.settled_count);
    const coverageRatio = matched !== null && settled !== null && settled > 0
      ? Number((matched / settled).toFixed(4))
      : null;
    return {
      matched_count: matched,
      settled_count: settled,
      coverage_ratio: coverageRatio,
      blended: false,
      mean_clv_pct: numeric(row.mean_clv_pct),
      median_clv_pct: numeric(row.median_clv_pct),
      beat_close_pct: numeric(row.beat_close_pct),
      std_error_pct: numeric(row.std_error_pct),
      ci_95: ciPair(row.ci_95),
    };
  };
  return { as_of_utc: typeof proof.generated_at_utc === 'string' && Number.isFinite(Date.parse(proof.generated_at_utc)) ? new Date(proof.generated_at_utc).toISOString() : new Date().toISOString(),
    validation_gate: '150-200 settled picks', pending_picks: numeric(live.pending_sealed_bets),
    primary_pinnacle_clv: benchmark(live.primary_pinnacle_clv), secondary_bfe_clv: benchmark(live.secondary_bfe_clv),
    data_policy: DATA_POLICY,
    settled_picks: numeric(live.settled_bets), mean_clv_pct: numeric(live.mean_clv_pct),
    validation_target: '150–200 settled picks (Gate 1 B2B Pilot) · 500+ (Gate 2 ROI Stability)',
    sharp_clv_coverage: Object.keys(rawCov).length ? {
      covered_count: numeric(rawCov.covered_count),
      settled_count: numeric(rawCov.settled_count),
      coverage_pct: numeric(rawCov.coverage_pct),
      pin_only_count: numeric(rawCov.pin_only_count),
      bfe_only_count: numeric(rawCov.bfe_only_count),
      overlap_count: numeric(rawCov.overlap_count),
      unmatched_count: numeric(rawCov.unmatched_count),
      double_count_delta: 0,
      blended: false,
    } : null,
    confidence_intervals: Object.keys(rawCi).length ? {
      roi_95_ci: ciPair(obj(rawCi.roi_95_ci).ci_95),
      primary_pinnacle_clv_95_ci: ciPair(obj(rawCi.primary_pinnacle_clv_95_ci).ci_95),
      secondary_bfe_clv_95_ci: ciPair(obj(rawCi.secondary_bfe_clv_95_ci).ci_95),
      blended: false,
    } : null,
    validation_gates: Object.keys(rawGates).length ? {
      gate1_b2b_pilot_200_status: typeof obj(rawGates.gate1B2bPilot200).status === 'string' ? obj(rawGates.gate1B2bPilot200).status : null,
      gate2_roi_stability_500_status: typeof obj(rawGates.gate2RoiStability500).status === 'string' ? obj(rawGates.gate2RoiStability500).status : null,
    } : null,
    chain_seal_audit: auditCounts, latest_settled_sealed_hashes: latest,
    sealed_hashes_status: latest.length ? 'verified_explicit_settlement' : 'no_explicitly_verified_public_settled_hashes_in_proof' };
}

export async function callTool(name: string, args: unknown): Promise<unknown> {
  if (!names.includes(name as typeof names[number])) throw new Error('unknown');
  if (!args || typeof args !== 'object' || Array.isArray(args)) throw new Error('arguments');
  const a = args as JsonObject;
  if (name !== 'get_salmo_sample_signals' && Object.keys(a).length) throw new Error('arguments');
  if (name === 'get_salmo_league_catalog') return publicLeagueCatalog();
  if (name === 'get_salmo_b2b_overview') return { ...publicOverview(), sample_url: 'https://salmo.dev/api/v1/signals/sample', b2b_url: 'https://salmo.dev/en/b2b', tiers_status: 'pre_validation_reference_inactive', b2b_api_enabled: process.env.B2B_API_ENABLED === 'true', validation: 'Pre-revenue forward test toward 150–200 settled picks; live feed returns 503 until provisioned.' };
  if (name === 'get_salmo_sample_signals') {
    if (Object.keys(a).some((key) => !['limit', 'league_code'].includes(key)) || (a.limit !== undefined && (typeof a.limit !== 'number' || !Number.isFinite(a.limit))) || (a.league_code !== undefined && (typeof a.league_code !== 'string' || !codes.has(a.league_code)))) throw new Error('arguments');
    const { sample } = await getB2BProof();
    const limit = Math.max(1, Math.min(3, Math.floor(typeof a.limit === 'number' ? a.limit : 3)));
    return { ...sample, records: sample.records.filter((row) => codes.has(row.league_code) && SETTLED.includes(row.result) && (!a.league_code || row.league_code === a.league_code)).slice(0, limit).map(({ sharp_open_odds: _open, sharp_close_odds: _close, ...row }) => row) };
  }
  const [response, b2b, stats] = await Promise.all([getProof(), getB2BProof(), summary()]);
  if (!response.ok) throw new Error('unavailable');
  return { ...projectProof(await response.json()), brier_score: b2b.metrics.brier, brier_n: b2b.metrics.brierN,
    market_breakdown: stats.byMarket.filter((row) => typeof row.market === 'string' && ['ML', 'AH'].includes(row.market)).map((row) => ({ market: formatMarketLabel(row.market), settled_picks: numeric(row.total_settled_bets), mean_clv_pct: numeric(row.mean_clv_pct) })) };
}

/** REST and MCP share the same read-only evidence builder; REST exposes only this closed contract. */
export async function publicLiveProof() {
  const p = obj(await callTool('get_salmo_live_proof', {}));
  const asOfUtc = typeof p.as_of_utc === 'string' && Number.isFinite(Date.parse(p.as_of_utc))
    ? p.as_of_utc
    : new Date().toISOString();
  return {
    schema_version: SCHEMA_VERSION,
    generated_at_utc: asOfUtc,
    freshness_note: 'Aggregate settled calibration proof; edge-cached for 60s (stale-while-revalidate=300). Null indicates unavailable data.',
    as_of_utc: asOfUtc, validation_gate: p.validation_gate,
    settled_picks: p.settled_picks, pending_picks: p.pending_picks,
    primary_pinnacle_clv: p.primary_pinnacle_clv, secondary_bfe_clv: p.secondary_bfe_clv,
    sharp_clv_coverage: { ...obj(p.sharp_clv_coverage), blended: false },
    brier_score: numeric(p.brier_score), brier_n: numeric(p.brier_n),
    market_breakdown: p.market_breakdown, chain_seal_audit: p.chain_seal_audit,
    data_policy: DATA_POLICY,
  };
}
