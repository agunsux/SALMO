import { createClient } from '@supabase/supabase-js';
import { unstable_cache } from 'next/cache';
import fs from 'node:fs';
import path from 'node:path';
import { buildMatchSlug, parseMatchParam } from './matchSlug';

import { scoreFields } from './finalScore';
import {
  computeAntiDoubleCountCoverage,
  computeClvConfidence95,
} from './statisticalConfidence';

export type BookmakerOffer = {
  bookmaker_key: string;
  bookmaker_label: string;
  bookmaker_role: 'SHARP_ANCHOR' | 'EXCHANGE' | 'SOFT_RETAIL';
  decimal_odds: number;
  net_odds: number;
  ev_pct: number;
  execution_band: 'PLAYABLE' | 'MARGINAL' | 'SKIP' | 'OUTLIER_REJECTED';
  is_best_price: boolean;
  quoted_at: string;
};

export type ClvEvidence = {
  pick_id: string; benchmark_source: string; source_dataset: string; market: string;
  devig_method: string; raw_close_odds: Record<string, number>; closing_fair_prob: number;
  sealed_odds_used: number; clv_pct: number; matched_fixture_date: string; created_at: string;
};

export type ClvBenchmarkSummary = {
  primary_pinnacle_clv: {
    benchmark_source: 'pinnacle_close_primary';
    matched_count: number;
    settled_count: number;
    mean_clv_pct: number | null;
    median_clv_pct: number | null;
    beat_close_pct: number | null;
    std_error_pct?: number | null;
    ci_95?: readonly [number, number] | null;
    ci_lower_gt_zero?: boolean;
  };
  secondary_bfe_clv: {
    benchmark_source: 'betfair_exchange_close';
    pricing_basis: 'gross_exchange_back_before_commission';
    matched_count: number;
    settled_count: number;
    mean_clv_pct: number | null;
    median_clv_pct: number | null;
    beat_close_pct: number | null;
    std_error_pct?: number | null;
    ci_95?: readonly [number, number] | null;
    ci_lower_gt_zero?: boolean;
    devig_methods: Record<string, number>;
  };
  sharp_clv_coverage: {
    covered_count: number;
    settled_count: number;
    coverage_pct: number | null;
    pin_only_count?: number;
    bfe_only_count?: number;
    overlap_count?: number;
    unmatched_count?: number;
    double_count_delta?: 0;
    blended: false;
  };
};

export type LedgerPick = {
  clv_evidence?: ClvEvidence | null;
  pick_id: string;
  fixture_key: string;
  league_code: string;
  league_name: string;
  league_group: 'HIGH_DISPARITY' | 'POPULAR' | string;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  match_date?: string | null;
  market: 'ML' | 'AH' | 'OU' | 'BTTS' | string;
  line: number | null;
  selection: string;
  confidence_tier: 'HIGH_CONFIDENCE' | 'STANDARD_VALUE' | 'SHADOW' | string;
  strategy_tag: string;
  best_bookmaker: string;
  best_odds: number;
  fair_odds?: number | null;
  min_playable_odds?: number | null;
  playable_books_count?: number | null;
  total_books_quoted?: number | null;
  offers?: BookmakerOffer[];
  sharp_fair_prob: number;
  sharp_fair_odds: number;
  sharp_source: string;
  ev_pct: number;
  model_prob: number | null;
  regime: string;
  stake_units: number;
  seal_hash: string;
  seal_payload: string;
  sealed_at: string;
  pnl_units: number | null;
  closing_sharp_prob: number | null;
  clv_pct: number | null;
  home_score?: number | null;
  away_score?: number | null;
  final_score?: string | null;
  final_home_goals: number | null;
  final_away_goals: number | null;
  settlement_status: string;
  settled_at: string | null;
};

// Backwards-compatible alias
export type Pick = LedgerPick;

export type LedgerKpi = {
  clv_matched_count?: number | null;
  scope: 'OVERALL' | 'MARKET' | 'LEAGUE' | string;
  market: string | null;
  league_code: string | null;
  total_settled_bets: number;
  pending_bets: number;
  wins: number;
  half_wins: number;
  pushes: number;
  half_losses: number;
  losses: number;
  voids: number;
  total_staked_units: number;
  net_profit_units: number;
  roi_yield_pct: number | null;
  is_positive_yield: boolean;
  win_rate_pct: number | null;
  avg_odds: number | null;
  mean_clv_pct: number | null;
  avg_ev_pct: number | null;
};

export type EquityPoint = {
  pick_id: string;
  settled_at: string;
  kickoff_utc: string;
  pnl_units: number;
  equity_units: number;
};

export type WalkForwardAuditPreview = {
  backtestRunId: string;
  generatedAtUtc: string;
  totalOosMatches: number;
  sharpCloseCoveragePct: number;
  headlineStrategy: {
    strategy: string;
    venue: string;
    bets: number;
    meanClvPct: number;
    flatYieldPct: number;
    yieldCi95: [number, number];
    pValue: number;
    kellyGrowthPct: number;
    sharpeWeekly: number;
  };
  seasons: Array<{
    seasonCode: string;
    bets: number;
    meanClvPct: number | null;
    flatYieldPct: number;
    pValue: number;
  }>;
  marketVerdicts: Array<{
    market: string;
    strategy: string;
    venue: string;
    bets: number;
    meanClvPct: number | null;
    flatYieldPct: number;
    pValue: number;
    verdict: string;
  }>;
};

function emptyOverallKpi(pendingBets = 0): LedgerKpi {
  return {
    scope: 'OVERALL',
    market: null,
    league_code: null,
    total_settled_bets: 0,
    pending_bets: pendingBets,
    wins: 0,
    half_wins: 0,
    pushes: 0,
    half_losses: 0,
    losses: 0,
    voids: 0,
    total_staked_units: 0,
    net_profit_units: 0,
    roi_yield_pct: null,
    is_positive_yield: false,
    win_rate_pct: null,
    avg_odds: null,
    mean_clv_pct: null,
    avg_ev_pct: null,
  };
}

/** Server cache TTL (seconds) for live Supabase ledger queries (guarantees <= 60s auto-refresh without redeploy). */
export const PUBLIC_UPCOMING_REVALIDATE_SECONDS = 30;

/** Single forward-ledger cohort: published rows whose lifecycle status is ACTIVE (legacy NULL status counts as ACTIVE). Mirrors SQL views in migration 000015. */
const ACTIVE_COHORT_FILTER = 'status.is.null,status.eq.ACTIVE';

function publicDb() {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY || process.env.SUPABASE_ANON_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) throw new Error('Supabase public ledger client is not configured');
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
}

// Evidence is only read with service role; missing credentials or table fail closed.
async function evidenceFor(ids: string[]): Promise<ClvEvidence[]> {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key || !ids.length) return [];
  try {
    const db = createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
    const result: ClvEvidence[] = [];
    for (let i = 0; i < ids.length; i += 100) {
      const q = await db.from('salmo_pick_clv_evidence')
        .select('pick_id,benchmark_source,source_dataset,market,devig_method,raw_close_odds,closing_fair_prob,sealed_odds_used,clv_pct,matched_fixture_date,created_at')
        .eq('benchmark_source', 'betfair_exchange_close').in('pick_id', ids.slice(i, i + 100));
      if (q.error) return [];
      result.push(...(q.data ?? []) as ClvEvidence[]);
    }
    return result;
  } catch { return []; }
}

export const clvBenchmarks = unstable_cache(async (): Promise<ClvBenchmarkSummary> => {
  const rows: { pick_id: string; clv_pct: number | null }[] = [];
  const db = publicDb();
  for (let offset = 0; ; offset += 1000) {
    const q = await db.from('salmo_picks_ledger').select('pick_id,clv_pct')
      .eq('is_published', true).or(ACTIVE_COHORT_FILTER)
      .neq('settlement_status', 'PENDING').order('pick_id').range(offset, offset + 999);
    if (q.error) throw new Error('CLV cohort unavailable');
    rows.push(...(q.data ?? []));
    if ((q.data ?? []).length < 1000) break;
  }
  const evidence = await evidenceFor(rows.map(r => r.pick_id));
  const valid = (v: unknown): v is number => v !== null && v !== undefined && Number.isFinite(Number(v));
  const settledIds = rows.map(r => r.pick_id);
  const settledIdSet = new Set(settledIds);
  const pinRows = rows.filter(r => valid(r.clv_pct));
  const secondary = evidence.filter(e => settledIdSet.has(e.pick_id) && valid(e.clv_pct));
  const pinStats = computeClvConfidence95(pinRows.map(r => Number(r.clv_pct)));
  const bfeStats = computeClvConfidence95(secondary.map(e => Number(e.clv_pct)));
  const methods: Record<string, number> = {};
  for (const e of secondary) methods[e.devig_method] = (methods[e.devig_method] ?? 0) + 1;
  const cov = computeAntiDoubleCountCoverage(
    pinRows.map(r => r.pick_id),
    secondary.map(e => e.pick_id),
    settledIds
  );
  return {
    primary_pinnacle_clv: {
      benchmark_source: 'pinnacle_close_primary',
      matched_count: pinStats.n,
      settled_count: rows.length,
      mean_clv_pct: pinStats.meanClvPct,
      median_clv_pct: pinStats.medianClvPct,
      beat_close_pct: pinStats.beatClosePct,
      std_error_pct: pinStats.standardErrorPct,
      ci_95: pinStats.ci95,
      ci_lower_gt_zero: pinStats.ciLowerBoundPositive,
    },
    secondary_bfe_clv: {
      benchmark_source: 'betfair_exchange_close',
      pricing_basis: 'gross_exchange_back_before_commission',
      matched_count: bfeStats.n,
      settled_count: rows.length,
      mean_clv_pct: bfeStats.meanClvPct,
      median_clv_pct: bfeStats.medianClvPct,
      beat_close_pct: bfeStats.beatClosePct,
      std_error_pct: bfeStats.standardErrorPct,
      ci_95: bfeStats.ci95,
      ci_lower_gt_zero: bfeStats.ciLowerBoundPositive,
      devig_methods: methods,
    },
    sharp_clv_coverage: {
      covered_count: cov.distinctSharpCovered,
      settled_count: cov.settledCount,
      coverage_pct: cov.uniqueCoveragePct,
      pin_only_count: cov.pinOnlyCount,
      bfe_only_count: cov.bfeOnlyCount,
      overlap_count: cov.overlapCount,
      unmatched_count: cov.unmatchedCount,
      double_count_delta: 0,
      blended: false,
    },
  };
}, ['salmo-clv-benchmarks-v1'], { revalidate: PUBLIC_UPCOMING_REVALIDATE_SECONDS });

const cachedUpcoming = unstable_cache(
  async () => {
    const now = new Date();
    const horizon = new Date(now.getTime() + 7 * 86_400_000);
    const q = await publicDb()
      .from('salmo_picks_ledger')
      .select('*,offers:pick_bookmaker_offers(bookmaker_key,bookmaker_label,bookmaker_role,decimal_odds,net_odds,ev_pct,execution_band,is_best_price,quoted_at)')
      .eq('is_published', true)
      .eq('settlement_status', 'PENDING')
      .gt('kickoff_utc', now.toISOString())
      .lt('kickoff_utc', horizon.toISOString())
      .order('kickoff_utc', { ascending: true })
      .order('ev_pct', { ascending: false })
      .order('pick_id', { ascending: true })
      .order('net_odds', { referencedTable: 'offers', ascending: false })
      .order('bookmaker_key', { referencedTable: 'offers', ascending: true });
    if (q.error) throw new Error('Upcoming ledger unavailable');
    return ((q.data ?? []) as LedgerPick[]).map(row => ({ ...row, ...scoreFields(row) }));
  },
  ['salmo-forward-upcoming-v3'],
  { revalidate: PUBLIC_UPCOMING_REVALIDATE_SECONDS }
);

/** Strict prematch-only upcoming picks for the next 7 days (never leaks started fixtures). */
export async function upcoming(): Promise<LedgerPick[]> {
  const rows = await cachedUpcoming();
  const nowMs = Date.now();
  return rows.filter((p) => Date.parse(p.kickoff_utc) > nowMs);
}

export const summary = unstable_cache(
  async () => {
    const db = publicDb();
    const [kpisRes, curveRes, pendingRes, clvRes] = await Promise.all([
      db.from('v_salmo_ledger_kpis').select('*').order('scope').order('market').order('league_code'),
      db
        .from('v_salmo_equity_curve')
        .select('pick_id,settled_at,kickoff_utc,pnl_units,equity_units')
        .order('settled_at', { ascending: false })
        .order('kickoff_utc', { ascending: false })
        .order('pick_id', { ascending: false })
        .limit(500),
      db
        .from('salmo_picks_ledger')
        .select('pick_id', { count: 'exact', head: true })
        .eq('is_published', true)
        .or(ACTIVE_COHORT_FILTER)
        .eq('settlement_status', 'PENDING'),
      db.from('salmo_picks_ledger').select('pick_id', { count: 'exact', head: true })
        .eq('is_published', true).or(ACTIVE_COHORT_FILTER)
        .neq('settlement_status', 'PENDING').not('clv_pct', 'is', null),
    ]);
    if (kpisRes.error || curveRes.error) throw new Error('Ledger summary unavailable');
    const rawKpis = (kpisRes.data ?? []) as LedgerKpi[];
    const overall = { ...(rawKpis.find((x) => x.scope === 'OVERALL') ?? emptyOverallKpi(pendingRes.count ?? 0)), clv_matched_count: clvRes.error ? null : clvRes.count };
    const byMarket = rawKpis.filter((x) => x.scope === 'MARKET');
    const byLeague = rawKpis.filter((x) => x.scope === 'LEAGUE');
    const curve = ([...(curveRes.data ?? [])] as EquityPoint[]).reverse();
    return {
      overall,
      kpis: rawKpis.length ? rawKpis : [overall],
      byMarket,
      byLeague,
      curve,
      generatedAtUtc: new Date().toISOString(),
    };
  },
  ['salmo-forward-summary-v3'],
  { revalidate: PUBLIC_UPCOMING_REVALIDATE_SECONDS }
);

export const settled = unstable_cache(
  async (page: number) => {
    const safePage = Math.max(0, Math.floor(page));
    const q = await publicDb()
      .from('salmo_picks_ledger')
      .select('*', { count: 'exact' })
      .eq('is_published', true)
      .or(ACTIVE_COHORT_FILTER)
      .neq('settlement_status', 'PENDING')
      .order('settled_at', { ascending: false })
      .order('pick_id', { ascending: true })
      .range(safePage * 50, safePage * 50 + 49);
    if (q.error) throw new Error('Settled ledger unavailable');
    const rows = (q.data ?? []) as LedgerPick[];
    const evidence = await evidenceFor(rows.map(row => row.pick_id));
    const byPick = new Map(evidence.map(e => [e.pick_id, e]));
    return { rows: rows.map(row => ({ ...row, ...scoreFields(row), clv_evidence: byPick.get(row.pick_id) ?? null })), count: q.count ?? 0 };
  },
  ['salmo-forward-settled-v4'],
  { revalidate: PUBLIC_UPCOMING_REVALIDATE_SECONDS }
);

export const forwardTrackRecords = unstable_cache(async () => {
  const { data, error } = await publicDb().from('v_salmo_ledger_kpis')
    .select('league_code,total_settled_bets,voids').eq('scope', 'LEAGUE');
  if (error) throw new Error('Forward track records unavailable');
  return Object.fromEntries((data ?? []).map(row => [row.league_code, row.total_settled_bets - row.voids]));
}, ['salmo-forward-track-record-v1'], { revalidate: 30 });

const PICK_WITH_OFFERS_SELECT =
  '*,offers:pick_bookmaker_offers(bookmaker_key,bookmaker_label,bookmaker_role,decimal_odds,net_odds,ev_pct,execution_band,is_best_price,quoted_at)';

/** Resolve a published pick by full UUID or `<home>-vs-<away>-<8hex>` SEO slug (0 external API calls). */
export async function getPublishedPickByParam(rawParam: string): Promise<LedgerPick | null> {
  const parsed = parseMatchParam(rawParam);
  if (!parsed) return null;
  try {
    const db = publicDb();
    if (parsed.kind === 'uuid') {
      const q = await db
        .from('salmo_picks_ledger')
        .select(PICK_WITH_OFFERS_SELECT)
        .eq('is_published', true)
        .or(ACTIVE_COHORT_FILTER)
        .eq('pick_id', parsed.uuid)
        .order('net_odds', { referencedTable: 'offers', ascending: false })
        .maybeSingle();
      if (q.error || !q.data) return null;
      return { ...q.data, ...scoreFields(q.data as unknown as LedgerPick) } as LedgerPick;
    }

    const rangeStart = `${parsed.prefix}-0000-0000-0000-000000000000`;
    const rangeEnd = `${parsed.prefix}-ffff-ffff-ffff-ffffffffffff`;
    const q = await db
      .from('salmo_picks_ledger')
      .select(PICK_WITH_OFFERS_SELECT)
      .eq('is_published', true)
      .or(ACTIVE_COHORT_FILTER)
      .gte('pick_id', rangeStart)
      .lte('pick_id', rangeEnd)
      .order('sealed_at', { ascending: false })
      .order('net_odds', { referencedTable: 'offers', ascending: false })
      .limit(1);
    if (q.error || !q.data || !q.data.length) return null;
    return { ...q.data[0], ...scoreFields(q.data[0] as unknown as LedgerPick) } as LedgerPick;
  } catch {
    return null;
  }
}

/** Latest published SHA-256 sealed picks for `/api/public/proof` and match sitemaps. */
export async function latestSealedPicks(limit = 10): Promise<LedgerPick[]> {
  try {
    const q = await publicDb()
      .from('salmo_picks_ledger')
      .select('*')
      .eq('is_published', true)
      .or(ACTIVE_COHORT_FILTER)
      .order('sealed_at', { ascending: false })
      .limit(Math.max(1, Math.min(limit, 200)));
    if (q.error) return [];
    return ((q.data ?? []) as LedgerPick[]).map(row => ({ ...row, ...scoreFields(row) }));
  } catch {
    return [];
  }
}

export async function listPublishedPickSlugs(
  limit = 200
): Promise<Array<{ pick_id: string; slug: string; lastModified: Date }>> {
  const rows = await latestSealedPicks(limit);
  return rows.map((p) => ({
    pick_id: p.pick_id,
    slug: buildMatchSlug(p),
    lastModified: new Date(p.settled_at || p.sealed_at || p.kickoff_utc),
  }));
}

/**
 * Loads the verified 2023-2026 Walk-Forward Audit artifact for the secondary benchmark tab on /ledger.
 * Strictly separated from live forward PnL — never counted as live settled results.
 */
export function loadHistoricalAuditPreview(): WalkForwardAuditPreview | null {
  try {
    const filePath = path.join(
      process.cwd(),
      'docs',
      'research',
      'artifacts',
      'salmo_walkforward_edge_audit_2021_2027.json'
    );
    if (!fs.existsSync(filePath)) return null;
    const raw = JSON.parse(fs.readFileSync(filePath, 'utf-8'));
    const s2 = raw?.audit?.split2_expanding_walkforward;
    if (!s2) return null;

    const headline = (s2.venue_comparison_tau_2pct ?? []).find(
      (r: { strategy: string; venue: string }) =>
        r.strategy === 'M4_TopDown_SharpOpen' && r.venue === 'market_max_open'
    );
    if (!headline) return null;

    const seasons = (s2.seasonal_stability?.['M4_TopDown_SharpOpen@market_max_open (ALL)'] ?? []).map(
      (r: Record<string, unknown>) => ({
        seasonCode: String(r.season_code),
        bets: Number(r.bets ?? 0),
        meanClvPct: r.mean_clv_pct == null ? null : Number(r.mean_clv_pct),
        flatYieldPct: Number(r.flat_yield_pct ?? 0),
        pValue: Number(r.yield_p_value ?? 1),
      })
    );

    const marketVerdicts = (s2.league_market_pockets ?? [])
      .filter(
        (p: Record<string, unknown>) =>
          p.scope === 'ALL_LEAGUES' &&
          p.venue === 'market_max_open' &&
          (p.strategy === 'M4_TopDown_SharpOpen' || p.strategy === 'M3_Hybrid_MarketBlend')
      )
      .map((p: Record<string, unknown>) => ({
        market: String(p.market),
        strategy: String(p.strategy),
        venue: String(p.venue),
        bets: Number(p.bets ?? 0),
        meanClvPct: p.mean_clv_pct == null ? null : Number(p.mean_clv_pct),
        flatYieldPct: Number(p.flat_yield_pct ?? 0),
        pValue: Number(p.yield_p_value ?? 1),
        verdict: String(p.verdict),
      }));

    return {
      backtestRunId: String(raw.backtest_run_id ?? ''),
      generatedAtUtc: String(raw.generated_at_utc ?? ''),
      totalOosMatches: Number(s2.total_oos_matches ?? 0),
      sharpCloseCoveragePct: Number(raw.archive_health?.sharp_close_pct ?? 0),
      headlineStrategy: {
        strategy: String(headline.strategy),
        venue: String(headline.venue),
        bets: Number(headline.bets ?? 0),
        meanClvPct: Number(headline.mean_clv_pct ?? 0),
        flatYieldPct: Number(headline.flat_yield_pct ?? 0),
        yieldCi95: [Number(headline.yield_ci_95?.[0] ?? 0), Number(headline.yield_ci_95?.[1] ?? 0)],
        pValue: Number(headline.yield_p_value ?? 1),
        kellyGrowthPct: Number(headline.kelly_growth_pct ?? 0),
        sharpeWeekly: Number(headline.sharpe_weekly ?? 0),
      },
      seasons,
      marketVerdicts,
    };
  } catch {
    return null;
  }
}
