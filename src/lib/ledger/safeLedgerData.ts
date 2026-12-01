import {
  settled,
  summary,
  upcoming,
  loadHistoricalAuditPreview,
  type EquityPoint,
  type LedgerKpi,
  type LedgerPick,
  type WalkForwardAuditPreview,
} from './ledgerQueries';

const FALLBACK_OVERALL: LedgerKpi = {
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

export interface SafeLedgerBundle {
  upcomingPicks: LedgerPick[];
  overall: LedgerKpi;
  byMarket: LedgerKpi[];
  byLeague: LedgerKpi[];
  curve: EquityPoint[];
  settledRows: LedgerPick[];
  settledCount: number;
  auditPreview: WalkForwardAuditPreview | null;
}

export async function getSafeUpcomingPicks(): Promise<LedgerPick[]> {
  try {
    return await upcoming();
  } catch {
    return [];
  }
}

export async function getSafeLedgerBundle(): Promise<SafeLedgerBundle> {
  const auditPreview = loadHistoricalAuditPreview();
  const [upcomingRes, summaryRes, settledRes] = await Promise.all([
    upcoming().catch(() => [] as LedgerPick[]),
    summary().catch((e) => { console.error('[ledger] summary unavailable', e); return null; }),
    settled(0).catch(() => ({ rows: [] as LedgerPick[], count: 0 })),
  ]);

  const overall: LedgerKpi = summaryRes?.overall ?? {
    ...FALLBACK_OVERALL,
    pending_bets: upcomingRes.length,
  };

  return {
    upcomingPicks: upcomingRes,
    overall,
    byMarket: summaryRes?.byMarket ?? [],
    byLeague: summaryRes?.byLeague ?? [],
    curve: summaryRes?.curve ?? [],
    settledRows: settledRes.rows,
    settledCount: settledRes.count,
    auditPreview,
  };
}
