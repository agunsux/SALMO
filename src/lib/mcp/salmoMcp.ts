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
export const tools = names.map((name) => ({
  name,
  description: name.replaceAll('_', ' '),
  inputSchema: name === 'get_salmo_sample_signals'
    ? { type: 'object', properties: { limit: { type: 'number' }, league_code: { type: 'string', enum: [...codes] } }, additionalProperties: false }
    : { type: 'object', properties: {}, additionalProperties: false },
  annotations: { readOnlyHint: true, openWorldHint: false },
}));

type JsonObject = Record<string, unknown>;
const obj = (value: unknown): JsonObject => value && typeof value === 'object' && !Array.isArray(value) ? value as JsonObject : {};
const numeric = (value: unknown) => typeof value === 'number' && Number.isFinite(value) ? value : null;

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
  return { settled_picks: numeric(live.settled_bets), mean_clv_pct: numeric(live.mean_clv_pct),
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
  if (name === 'get_salmo_league_catalog') return { leagues: PUBLIC_PUBLISHED_LEAGUES.map(({ code, name, country, policyTier }) => ({ code, name, country, tier: policyTier === 'GO' ? 'GO' : 'PILOT', badge: policyTier === 'GO' ? 'GO' : 'Pilot · Building Track Record' })) };
  if (name === 'get_salmo_b2b_overview') return { schema_version: 'v1', sample_url: 'https://salmo.dev/api/v1/signals/sample', b2b_url: 'https://salmo.dev/en/b2b', tiers_usd: { entry: 150, pro: '225–250', syndicate: 300 }, b2b_api_enabled: process.env.B2B_API_ENABLED === 'true', validation: 'Pre-revenue forward test toward 150–200 settled picks; live feed returns 503 until provisioned.' };
  if (name === 'get_salmo_sample_signals') {
    if (Object.keys(a).some((key) => !['limit', 'league_code'].includes(key)) || (a.limit !== undefined && (typeof a.limit !== 'number' || !Number.isFinite(a.limit))) || (a.league_code !== undefined && (typeof a.league_code !== 'string' || !codes.has(a.league_code)))) throw new Error('arguments');
    const { sample } = await getB2BProof();
    const limit = Math.max(1, Math.min(3, Math.floor(typeof a.limit === 'number' ? a.limit : 3)));
    return { ...sample, records: sample.records.filter((row) => codes.has(row.league_code) && SETTLED.includes(row.result) && (!a.league_code || row.league_code === a.league_code)).slice(0, limit) };
  }
  const [response, b2b, stats] = await Promise.all([getProof(), getB2BProof(), summary()]);
  if (!response.ok) throw new Error('unavailable');
  return { ...projectProof(await response.json()), brier_score: b2b.metrics.brier, brier_n: b2b.metrics.brierN,
    market_breakdown: stats.byMarket.map((row) => ({ market: formatMarketLabel(row.market), settled_picks: row.total_settled_bets, mean_clv_pct: row.mean_clv_pct })) };
}