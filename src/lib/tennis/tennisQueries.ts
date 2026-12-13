import { createClient } from '@supabase/supabase-js';
import { unstable_cache } from 'next/cache';

export const TENNIS_REVALIDATE_SECONDS = 30;

export type TennisPick = {
  pick_id: string;
  tour: 'ATP' | 'WTA' | string;
  sport_key: string;
  tournament_name: string;
  event_id: string;
  player_a: string;
  player_b: string;
  selection: string;
  surface: 'Hard' | 'Clay' | 'Grass' | string;
  best_of: number;
  market: string;
  retirement_rule: string;
  soft_book: string;
  soft_odds: number;
  sharp_book: string;
  elo_prob: number;
  sharp_prob: number;
  sharp_fair_odds: number;
  ev_pct: number; // fractional return (0.045 = +4.5%)
  elo_status: 'ACTIVE' | 'WARMING_UP' | string;
  player_a_matches: number;
  player_b_matches: number;
  quoted_at: string;
  starts_at: string;
  sealed_at: string;
  model_version: string;
  stake_units: number;
  seal_payload: string;
  seal_hash: string;
  settlement_status: 'PENDING' | 'WIN' | 'LOSS' | 'VOID' | string;
  match_status: 'COMPLETED' | 'RET' | 'W/O' | null;
  winner: string | null;
  score_summary: string | null;
  sets_completed: number | null;
  pnl_units: number | null;
  settled_at: string | null;
};

export type TennisKpi = {
  scope: 'OVERALL' | 'TOUR' | string;
  tour: string | null;
  total_settled_bets: number;
  pending_bets: number;
  wins: number;
  losses: number;
  voids: number;
  total_staked_units: number;
  net_profit_units: number;
  roi_yield_pct: number | null;
  win_rate_pct: number | null;
  avg_odds: number | null;
  avg_ev_pct: number | null;
  active_elo_picks: number;
  warming_up_elo_picks: number;
};

export type TennisEquityPoint = {
  pick_id: string;
  tour: string;
  settled_at: string;
  starts_at: string;
  pnl_units: number;
  equity_units: number;
};

export type TennisRatingsSummary = {
  totalPlayers: number;
  activePlayers: number;
  warmingUpPlayers: number;
  atpPlayers: number;
  wtaPlayers: number;
};

export interface TennisLedgerBundle {
  upcomingPicks: TennisPick[];
  overall: TennisKpi;
  byTour: TennisKpi[];
  curve: TennisEquityPoint[];
  settledRows: TennisPick[];
  ratingsSummary: TennisRatingsSummary;
}

export function emptyTennisOverallKpi(pendingBets = 0): TennisKpi {
  return {
    scope: 'OVERALL',
    tour: null,
    total_settled_bets: 0,
    pending_bets: pendingBets,
    wins: 0,
    losses: 0,
    voids: 0,
    total_staked_units: 0,
    net_profit_units: 0,
    roi_yield_pct: null,
    win_rate_pct: null,
    avg_odds: null,
    avg_ev_pct: null,
    active_elo_picks: 0,
    warming_up_elo_picks: 0,
  };
}

export function emptyTennisRatingsSummary(): TennisRatingsSummary {
  return {
    totalPlayers: 0,
    activePlayers: 0,
    warmingUpPlayers: 0,
    atpPlayers: 0,
    wtaPlayers: 0,
  };
}

export function formatTennisEvPct(evFraction: number | null | undefined, digits = 1): string {
  if (evFraction == null || !Number.isFinite(Number(evFraction))) return '—';
  const pct = Number(evFraction) * 100;
  return `${pct > 0 ? '+' : ''}${pct.toFixed(digits)}%`;
}

export function isTennisOffSeasonOrEmpty(upcomingPicks: ReadonlyArray<TennisPick>): boolean {
  return upcomingPicks.length === 0;
}

export function computeTennisKpisFromRows(rows: ReadonlyArray<TennisPick>): {
  overall: TennisKpi;
  byTour: TennisKpi[];
} {
  const summarize = (scope: 'OVERALL' | 'TOUR', tour: string | null, subset: ReadonlyArray<TennisPick>): TennisKpi => {
    const settled = subset.filter((r) => r.settlement_status !== 'PENDING');
    const pending = subset.filter((r) => r.settlement_status === 'PENDING');
    const staked = settled.filter((r) => r.settlement_status !== 'VOID');
    const wins = settled.filter((r) => r.settlement_status === 'WIN').length;
    const losses = settled.filter((r) => r.settlement_status === 'LOSS').length;
    const voids = settled.filter((r) => r.settlement_status === 'VOID').length;
    const netProfit = settled.reduce((acc, r) => acc + Number(r.pnl_units ?? 0), 0);
    const totalStaked = staked.length;
    const roi = totalStaked > 0 ? (100 * netProfit) / totalStaked : null;
    const winRate = totalStaked > 0 ? (100 * wins) / totalStaked : null;
    const avgOdds = settled.length
      ? settled.reduce((acc, r) => acc + Number(r.soft_odds), 0) / settled.length
      : null;
    const avgEv = settled.length
      ? settled.reduce((acc, r) => acc + Number(r.ev_pct), 0) / settled.length
      : null;

    return {
      scope,
      tour,
      total_settled_bets: settled.length,
      pending_bets: pending.length,
      wins,
      losses,
      voids,
      total_staked_units: totalStaked,
      net_profit_units: netProfit,
      roi_yield_pct: roi,
      win_rate_pct: winRate,
      avg_odds: avgOdds,
      avg_ev_pct: avgEv,
      active_elo_picks: subset.filter((r) => r.elo_status === 'ACTIVE').length,
      warming_up_elo_picks: subset.filter((r) => r.elo_status === 'WARMING_UP').length,
    };
  };

  const overall = summarize('OVERALL', null, rows);
  const byTour: TennisKpi[] = [];
  for (const tour of ['ATP', 'WTA'] as const) {
    const tourRows = rows.filter((r) => r.tour === tour);
    if (tourRows.length > 0) {
      byTour.push(summarize('TOUR', tour, tourRows));
    }
  }
  return { overall, byTour };
}

function tennisPublicDb() {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key =
    process.env.SUPABASE_ANON_KEY ||
    process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ||
    process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) {
    throw new Error('Supabase tennis client is not configured');
  }
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
}

const cachedUpcomingTennis = unstable_cache(
  async () => {
    const now = new Date();
    const horizon = new Date(now.getTime() + 7 * 86_400_000);
    const q = await tennisPublicDb()
      .from('salmo_tennis_picks_ledger')
      .select('*')
      .eq('is_published', true)
      .eq('settlement_status', 'PENDING')
      .gt('starts_at', now.toISOString())
      .lt('starts_at', horizon.toISOString())
      .order('starts_at', { ascending: true })
      .order('ev_pct', { ascending: false })
      .order('pick_id', { ascending: true });
    if (q.error) throw new Error('Upcoming tennis ledger unavailable');
    return (q.data ?? []) as TennisPick[];
  },
  ['salmo-tennis-upcoming-v1'],
  { revalidate: TENNIS_REVALIDATE_SECONDS }
);

const cachedTennisSummary = unstable_cache(
  async () => {
    const db = tennisPublicDb();
    const [kpisRes, curveRes, settledRes, ratingsRes] = await Promise.all([
      db.from('v_salmo_tennis_kpis').select('*').order('scope').order('tour'),
      db
        .from('v_salmo_tennis_equity_curve')
        .select('pick_id,tour,settled_at,starts_at,pnl_units,equity_units')
        .order('settled_at', { ascending: true })
        .order('starts_at', { ascending: true })
        .order('pick_id', { ascending: true })
        .limit(500),
      db
        .from('salmo_tennis_picks_ledger')
        .select('*')
        .eq('is_published', true)
        .neq('settlement_status', 'PENDING')
        .order('settled_at', { ascending: false })
        .order('pick_id', { ascending: true })
        .limit(100),
      db
        .from('salmo_tennis_player_ratings')
        .select('tour,matches_played'),
    ]);
    if (kpisRes.error || curveRes.error || settledRes.error) {
      throw new Error('Tennis ledger summary unavailable');
    }

    const kpis = (kpisRes.data ?? []) as TennisKpi[];
    const overall = kpis.find((x) => x.scope === 'OVERALL') ?? emptyTennisOverallKpi(0);
    const byTour = kpis.filter((x) => x.scope === 'TOUR');
    const curve = (curveRes.data ?? []) as TennisEquityPoint[];
    const settledRows = (settledRes.data ?? []) as TennisPick[];

    const ratings = (ratingsRes.data ?? []) as Array<{ tour: string; matches_played: number }>;
    const ratingsSummary: TennisRatingsSummary = {
      totalPlayers: ratings.length,
      activePlayers: ratings.filter((r) => Number(r.matches_played) >= 5).length,
      warmingUpPlayers: ratings.filter((r) => Number(r.matches_played) < 5).length,
      atpPlayers: ratings.filter((r) => r.tour === 'ATP').length,
      wtaPlayers: ratings.filter((r) => r.tour === 'WTA').length,
    };

    return { overall, byTour, curve, settledRows, ratingsSummary };
  },
  ['salmo-tennis-ledger-summary-v1'],
  { revalidate: TENNIS_REVALIDATE_SECONDS }
);

export async function getSafeTennisPicks(): Promise<TennisPick[]> {
  try {
    const rows = await cachedUpcomingTennis();
    const nowMs = Date.now();
    return rows.filter((p) => Date.parse(p.starts_at) > nowMs);
  } catch {
    return [];
  }
}

export async function getSafeTennisLedgerBundle(): Promise<TennisLedgerBundle> {
  const [upcomingPicks, summaryRes] = await Promise.all([
    getSafeTennisPicks(),
    cachedTennisSummary().catch(() => null),
  ]);

  return {
    upcomingPicks,
    overall: summaryRes?.overall ?? emptyTennisOverallKpi(upcomingPicks.length),
    byTour: summaryRes?.byTour ?? [],
    curve: summaryRes?.curve ?? [],
    settledRows: summaryRes?.settledRows ?? [],
    ratingsSummary: summaryRes?.ratingsSummary ?? emptyTennisRatingsSummary(),
  };
}
