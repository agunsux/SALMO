import {
  settled,
  clvBenchmarks,
  type ClvBenchmarkSummary,
  summary,
  upcoming,
  loadHistoricalAuditPreview,
  type EquityPoint,
  type LedgerKpi,
  type LedgerPick,
  type WalkForwardAuditPreview,
} from './ledgerQueries';
import { calculateLedgerRoiUncertainty, type RoiUncertainty } from './uncertainty';
import { computeMarketBreakdown, type MarketBreakdownResult } from './marketBreakdown';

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
  clvBenchmarks: ClvBenchmarkSummary | null;
  auditPreview: WalkForwardAuditPreview | null;
  ledgerAvailable: boolean;
  latestSealedAtUtc: string | null;
  roiUncertainty: RoiUncertainty;
  marketBreakdown: MarketBreakdownResult;
}

export function getLatestSealedTimestamp(
  upcomingPicks: ReadonlyArray<Pick<LedgerPick, 'sealed_at'>>,
  settledRows: ReadonlyArray<Pick<LedgerPick, 'sealed_at'>> = []
): string | null {
  let latestMs = -Infinity;
  let latestIso: string | null = null;
  for (const row of [...upcomingPicks, ...settledRows]) {
    if (!row?.sealed_at) continue;
    const ms = Date.parse(row.sealed_at);
    if (Number.isFinite(ms) && ms > latestMs) {
      latestMs = ms;
      latestIso = row.sealed_at;
    }
  }
  return latestIso;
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
  const [upcomingRes, summaryRes, settledRes, clvRes] = await Promise.all([
    upcoming().catch(() => [] as LedgerPick[]),
    summary().catch(() => null),
    settled(0).catch(() => ({ rows: [] as LedgerPick[], count: 0 })),
    clvBenchmarks().catch(() => null),
  ]);
  // Load all actual public settled pages for uncertainty, not merely the 50-row UI preview.
  const uncertaintyRows = [...settledRes.rows];
  let complete = uncertaintyRows.length === settledRes.count;
  try {
    for (let page = 1; uncertaintyRows.length < settledRes.count; page++) {
      const next = await settled(page);
      if (!next.rows.length || next.count !== settledRes.count) break;
      uncertaintyRows.push(...next.rows);
    }
    complete = uncertaintyRows.length === settledRes.count
      && new Set(uncertaintyRows.map(row => row.pick_id)).size === settledRes.count;
  } catch { complete = false; }

  const overall: LedgerKpi = summaryRes?.overall ?? {
    ...FALLBACK_OVERALL,
    pending_bets: upcomingRes.length,
  };

  const pendingByMarket: Record<string, number> = {};
  if (summaryRes?.byMarket.length) {
    for (const m of summaryRes.byMarket) {
      if (m.market) {
        pendingByMarket[m.market] = (pendingByMarket[m.market] ?? 0) + Number(m.pending_bets ?? 0);
      }
    }
  } else {
    for (const p of upcomingRes) {
      pendingByMarket[p.market] = (pendingByMarket[p.market] ?? 0) + 1;
    }
  }

  return {
    upcomingPicks: upcomingRes,
    overall,
    byMarket: summaryRes?.byMarket ?? [],
    byLeague: summaryRes?.byLeague ?? [],
    curve: summaryRes?.curve ?? [],
    settledRows: settledRes.rows,
    settledCount: settledRes.count,
    clvBenchmarks: clvRes,
    auditPreview: summaryRes ? auditPreview : null,
    ledgerAvailable: summaryRes !== null,
    latestSealedAtUtc: getLatestSealedTimestamp(upcomingRes, settledRes.rows),
    roiUncertainty: calculateLedgerRoiUncertainty(complete ? uncertaintyRows : []),
    marketBreakdown: computeMarketBreakdown(complete ? uncertaintyRows : [], pendingByMarket),
  };
}
