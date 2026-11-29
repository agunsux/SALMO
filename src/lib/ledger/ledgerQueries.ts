// src/lib/ledger/ledgerQueries.ts
// Server-side read-only Supabase ledger queries (ZERO external odds API calls from frontend).

import fs from 'fs';
import path from 'path';
import { createClient } from '@supabase/supabase-js';
import { unstable_cache } from 'next/cache';

export type LedgerPick = {
  pick_id: string;
  fixture_key: string;
  provider_fixture_id: string;
  league_code: string;
  league_name: string;
  league_group: 'HIGH_DISPARITY' | 'POPULAR' | string;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  market: 'ML' | 'AH' | 'OU' | 'BTTS' | string;
  line: number | null;
  selection: string;
  confidence_tier: 'HIGH_CONFIDENCE' | 'STANDARD_VALUE' | 'SHADOW' | string;
  strategy_tag: string;
  sharp_source: string;
  sharp_fair_prob: number;
  sharp_fair_odds: number;
  best_bookmaker: string;
  best_odds: number;
  ev_pct: number;
  model_prob: number | null;
  regime: string;
  stake_units: number;
  sealed_at: string;
  seal_hash: string;
  seal_payload: string;
  settlement_status: 'PENDING' | 'WIN' | 'HALF_WIN' | 'PUSH' | 'HALF_LOSS' | 'LOSS' | 'VOID' | string;
  final_home_goals: number | null;
  final_away_goals: number | null;
  pnl_units: number | null;
  closing_sharp_prob: number | null;
  clv_pct: number | null;
  settled_at: string | null;
  is_published: boolean;
};

// Alias kept for backward compatibility
export type Pick = LedgerPick;

export type LedgerKpiRow = {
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
  kickoff_utc?: string;
  pnl_units?: number;
  equity_units: number;
};

export type WalkForwardAuditSnapshot = {
  runId: string;
  generatedAtUtc: string;
  oosMatches: number;
  sharpCoveragePct: number;
  headline: {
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
  markets: Array<{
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

export const EMPTY_OVERALL_KPI: LedgerKpiRow = {
  scope: 'OVERALL',
  market: null,
  league_code: null,
  total_settled_bets: 0,
  pending_bets: 0,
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

function publicDb() {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_ANON_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) {
    throw new Error('Ledger is not configured (missing SUPABASE_URL / SUPABASE_ANON_KEY)');
  }
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
}

const cachedUpcoming = unstable_cache(
  async () => {
    const now = new Date();
    const q = await publicDb()
      .from('salmo_picks_ledger')
      .select('*')
      .eq('is_published', true)
      .eq('settlement_status', 'PENDING')
      .gt('kickoff_utc', now.toISOString())
      .lt('kickoff_utc', new Date(now.getTime() + 7 * 86400000).toISOString())
      .order('kickoff_utc')
      .order('ev_pct', { ascending: false })
      .order('pick_id');
    if (q.error) throw new Error(`Upcoming ledger unavailable: ${q.error.message}`);
    return (q.data ?? []) as LedgerPick[];
  },
  ['salmo-forward-upcoming-v2'],
  { revalidate: 30 }
);

export async function upcoming(): Promise<LedgerPick[]> {
  const rows = await cachedUpcoming();
  const nowMs = Date.now();
  return rows.filter((p) => Date.parse(p.kickoff_utc) > nowMs);
}

export const summary = unstable_cache(
  async () => {
    const db = publicDb();
    const [kpisRes, curveRes] = await Promise.all([
      db.from('v_salmo_ledger_kpis').select('*').order('scope').order('market').order('league_code'),
      db
        .from('v_salmo_equity_curve')
        .select('pick_id,settled_at,kickoff_utc,pnl_units,equity_units')
        .order('settled_at', { ascending: false })
        .order('kickoff_utc', { ascending: false })
        .order('pick_id', { ascending: false })
        .limit(500),
    ]);
    if (kpisRes.error || curveRes.error) {
      throw new Error('Ledger summary unavailable');
    }
    const rawKpis = (kpisRes.data ?? []) as LedgerKpiRow[];
    const overall = rawKpis.find((x) => x.scope === 'OVERALL') ?? EMPTY_OVERALL_KPI;
    const kpis = rawKpis.some((x) => x.scope === 'OVERALL') ? rawKpis : [overall, ...rawKpis];
    const curve = [...((curveRes.data ?? []) as EquityPoint[])].reverse();
    return { overall, kpis, curve };
  },
  ['salmo-forward-summary-v2'],
  { revalidate: 30 }
);

export const settled = unstable_cache(
  async (page: number) => {
    const q = await publicDb()
      .from('salmo_picks_ledger')
      .select('*', { count: 'exact' })
      .eq('is_published', true)
      .neq('settlement_status', 'PENDING')
      .order('settled_at', { ascending: false })
      .order('pick_id')
      .range(page * 50, page * 50 + 49);
    if (q.error) throw new Error('Settled ledger unavailable');
    return { rows: (q.data ?? []) as LedgerPick[], count: q.count ?? 0 };
  },
  ['salmo-forward-settled-v2'],
  { revalidate: 30 }
);

export function loadWalkForwardAudit(): WalkForwardAuditSnapshot | null {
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

    const headlineRow = (s2.venue_comparison_tau_2pct ?? []).find(
      (r: Record<string, unknown>) =>
        r.strategy === 'M4_TopDown_SharpOpen' && r.venue === 'market_max_open'
    );
    if (!headlineRow) return null;

    const seasonsRaw = s2.seasonal_stability?.['M4_TopDown_SharpOpen@market_max_open (ALL)'] ?? [];
    const marketsRaw = (s2.league_market_pockets ?? []).filter(
      (p: Record<string, unknown>) =>
        p.scope === 'ALL_LEAGUES' &&
        p.venue === 'market_max_open' &&
        (p.strategy === 'M4_TopDown_SharpOpen' || p.strategy === 'M3_Hybrid_MarketBlend')
    );

    return {
      runId: String(raw.backtest_run_id ?? ''),
      generatedAtUtc: String(raw.generated_at_utc ?? ''),
      oosMatches: Number(s2.total_oos_matches ?? 0),
      sharpCoveragePct: Number(raw.archive_health?.sharp_close_pct ?? 99.87),
      headline: {
        strategy: 'M4_TopDown_SharpOpen',
        venue: 'market_max_open',
        bets: Number(headlineRow.bets ?? 0),
        meanClvPct: Number(headlineRow.mean_clv_pct ?? 0),
        flatYieldPct: Number(headlineRow.flat_yield_pct ?? 0),
        yieldCi95: [
          Number(headlineRow.yield_ci_95?.[0] ?? 0),
          Number(headlineRow.yield_ci_95?.[1] ?? 0),
        ],
        pValue: Number(headlineRow.yield_p_value ?? 1),
        kellyGrowthPct: Number(headlineRow.kelly_growth_pct ?? 0),
        sharpeWeekly: Number(headlineRow.sharpe_weekly ?? 0),
      },
      seasons: seasonsRaw.map((s: Record<string, unknown>) => ({
        seasonCode: String(s.season_code),
        bets: Number(s.bets ?? 0),
        meanClvPct: s.mean_clv_pct == null ? null : Number(s.mean_clv_pct),
        flatYieldPct: Number(s.flat_yield_pct ?? 0),
        pValue: Number(s.yield_p_value ?? 1),
      })),
      markets: marketsRaw.map((m: Record<string, unknown>) => ({
        market: String(m.market),
        strategy: String(m.strategy),
        venue: String(m.venue),
        bets: Number(m.bets ?? 0),
        meanClvPct: m.mean_clv_pct == null ? null : Number(m.mean_clv_pct),
        flatYieldPct: Number(m.flat_yield_pct ?? 0),
        pValue: Number(m.yield_p_value ?? 1),
        verdict: String(m.verdict ?? 'NO-GO / DISABLE'),
      })),
    };
  } catch {
    return null;
  }
}
