import type { ClvEvidence } from './ledgerQueries';
import { computeClvConfidence95 } from './statisticalConfidence';
import { calculateLedgerRoiUncertainty } from './uncertainty';

export const SHADOW_LEAGUE_CODES = new Set([
  'SC0',
  'G1',
  'AUT',
  'DNK',
  'JPN',
  'POL',
  'SWZ',
]);

export const LEGACY_NON_CORE_LEAGUES = new Set(['SP1', 'P1', 'B1', 'F1']);

export type SamplePowerStatus = 'VALIDATED' | 'PILOT_SAMPLE' | 'INSUFFICIENT_SAMPLE';
export type MarketStatusTag = 'ACTIVE' | 'GATED' | 'LEGACY_LOCKED' | 'OTHER';

export interface MarketBreakdownPick {
  pick_id: string;
  league_code?: string | null;
  market?: string | null;
  confidence_tier?: string | null;
  status?: string | null;
  is_published?: boolean | null;
  settlement_status?: string | null;
  settled_at?: string | null;
  kickoff_utc?: string | null;
  sealed_at?: string | null;
  stake_units?: number | string | null;
  pnl_units?: number | string | null;
  model_prob?: number | string | null;
  sharp_source?: string | null;
  clv_pct?: number | string | null;
  clv_evidence?: Pick<ClvEvidence, 'benchmark_source' | 'clv_pct'> | null;
}

export interface UnblendedClvMetric {
  benchmarkSource: 'pinnacle_close_primary' | 'betfair_exchange_close';
  meanPct: number | null;
  ci95: readonly [number, number] | null;
  n: number;
  settledCount: number;
  coverageRatio: number | null;
  blended: false;
}

export interface MarketRecord {
  wins: number;
  halfWins: number;
  pushes: number;
  halfLosses: number;
  losses: number;
  voids: number;
}

export interface MarketBreakdownRow {
  market: string;
  statusTag: MarketStatusTag;
  settledCount: number;
  pendingCount: number;
  record: MarketRecord;
  totalStakedUnits: number;
  netUnits: number;
  roiPct: number | null;
  roiCi95: readonly [number, number] | null;
  maxDrawdownUnits: number;
  pinClv: UnblendedClvMetric;
  bfeClv: UnblendedClvMetric;
  brierScore: number | null;
  brierN: number;
  powerStatus: SamplePowerStatus;
}

export interface MarketBreakdownResult {
  rows: MarketBreakdownRow[];
  total: MarketBreakdownRow;
  legacyLeagueSettledCount: number;
  legacyLeagueCodes: string[];
  blended: false;
}

export interface HeadlineLedgerTotals {
  total_settled_bets: number;
  pending_bets: number;
  net_profit_units: number;
  wins: number;
  half_wins: number;
  pushes: number;
  half_losses: number;
  losses: number;
  voids: number;
}

export function normalizeMarketBucket(raw: string | null | undefined): string {
  const norm = String(raw ?? '').trim().toUpperCase().replace(/\s*\/\s*/g, '/');
  if (!norm) return 'UNKNOWN';
  if (norm === 'ML' || norm === '1X2' || norm === 'MONEYLINE' || norm === 'H2H' || norm === '1X2/MONEYLINE') {
    return 'ML';
  }
  if (norm === 'AH' || norm === 'ASIAN_HANDICAP' || norm === 'ASIAN HANDICAP' || norm === 'SPREADS') {
    return 'AH';
  }
  if (norm === 'OU' || norm === 'O/U' || norm === 'OU25' || norm === 'OVER_UNDER' || norm === 'OVER/UNDER' || norm === 'TOTALS') {
    return 'OU';
  }
  return norm;
}

export function marketStatusTag(bucket: string): MarketStatusTag {
  if (bucket === 'ML') return 'ACTIVE';
  if (bucket === 'AH') return 'GATED';
  if (bucket === 'OU') return 'LEGACY_LOCKED';
  return 'OTHER';
}

export function classifySamplePower(settledCount: number): SamplePowerStatus {
  if (settledCount >= 150) return 'VALIDATED';
  if (settledCount >= 30) return 'PILOT_SAMPLE';
  return 'INSUFFICIENT_SAMPLE';
}

function finiteNumber(value: unknown): number | null {
  if (value === null || value === undefined || value === '' || typeof value === 'boolean') return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

function sanitizeCi(
  ci: readonly [number, number] | null | undefined,
  n: number,
): readonly [number, number] | null {
  if (n < 2 || !ci) return null;
  const [lo, hi] = ci;
  if (!Number.isFinite(lo) || !Number.isFinite(hi)) return null;
  if (Math.abs(hi - lo) < 1e-12) return null;
  return [lo, hi] as const;
}

function isEligiblePublicPick(row: MarketBreakdownPick): boolean {
  if (row.is_published === false) return false;
  if (row.status !== undefined && row.status !== null && String(row.status).toUpperCase() !== 'ACTIVE') {
    return false;
  }
  const tier = String(row.confidence_tier ?? '').toUpperCase();
  if (tier === 'SHADOW') return false;
  const league = String(row.league_code ?? '').toUpperCase();
  if (league && SHADOW_LEAGUE_CODES.has(league)) return false;
  return true;
}

export function computeChronologicalMaxDrawdown(rows: readonly MarketBreakdownPick[]): number {
  const ordered = rows
    .filter((row) => {
      const status = String(row.settlement_status ?? '').toUpperCase();
      return status !== 'VOID' && status !== 'PENDING' && finiteNumber(row.pnl_units) !== null;
    })
    .sort((a, b) => {
      const ta = String(a.settled_at || a.kickoff_utc || a.sealed_at || '');
      const tb = String(b.settled_at || b.kickoff_utc || b.sealed_at || '');
      if (ta !== tb) return ta.localeCompare(tb);
      return String(a.pick_id).localeCompare(String(b.pick_id));
    });

  let equity = 0;
  let peak = 0;
  let maxDd = 0;
  for (const row of ordered) {
    equity += finiteNumber(row.pnl_units)!;
    if (equity > peak) peak = equity;
    const dd = peak - equity;
    if (dd > maxDd) maxDd = dd;
  }
  return maxDd;
}

function buildRow(
  market: string,
  settledRows: readonly MarketBreakdownPick[],
  pendingCount: number,
): MarketBreakdownRow {
  const record: MarketRecord = {
    wins: 0,
    halfWins: 0,
    pushes: 0,
    halfLosses: 0,
    losses: 0,
    voids: 0,
  };

  for (const row of settledRows) {
    const st = String(row.settlement_status ?? '').toUpperCase();
    if (st === 'WIN') record.wins += 1;
    else if (st === 'HALF_WIN') record.halfWins += 1;
    else if (st === 'PUSH') record.pushes += 1;
    else if (st === 'HALF_LOSS') record.halfLosses += 1;
    else if (st === 'LOSS') record.losses += 1;
    else if (st === 'VOID') record.voids += 1;
  }

  const nonVoidRows = settledRows
    .filter((row) => String(row.settlement_status ?? '').toUpperCase() !== 'VOID')
    .map((row) => {
      const rawStake = finiteNumber(row.stake_units);
      const stake = rawStake !== null && rawStake > 0 ? rawStake : 1;
      const pnl = finiteNumber(row.pnl_units);
      return {
        ...row,
        stake_units: stake,
        pnl_units: pnl,
        settlement_status: String(row.settlement_status ?? '').toUpperCase(),
      };
    });

  const validPnlRows = nonVoidRows.filter((row) => row.pnl_units !== null);
  const totalStakedUnits = validPnlRows.reduce((sum, row) => sum + row.stake_units, 0);
  const netUnits = validPnlRows.reduce((sum, row) => sum + (row.pnl_units ?? 0), 0);
  const roiEst = calculateLedgerRoiUncertainty(nonVoidRows);
  const roiPct = totalStakedUnits > 0 ? (netUnits / totalStakedUnits) * 100 : null;
  const roiCi95 = sanitizeCi(roiEst.ci95, roiEst.n);
  const maxDrawdownUnits = computeChronologicalMaxDrawdown(nonVoidRows);

  const settledCount = settledRows.length;

  // Strictly Primary Pinnacle CLV (never blended with Betfair Exchange)
  const pinValues = settledRows
    .filter((row) => {
      const src = String(row.sharp_source ?? '').toLowerCase();
      return !src.includes('betfair');
    })
    .map((row) => finiteNumber(row.clv_pct))
    .filter((v): v is number => v !== null);
  const pinStats = computeClvConfidence95(pinValues);

  // Strictly Secondary Betfair Exchange CLV (never blended with Pinnacle)
  const bfeValues = settledRows
    .filter((row) => row.clv_evidence?.benchmark_source === 'betfair_exchange_close')
    .map((row) => finiteNumber(row.clv_evidence?.clv_pct))
    .filter((v): v is number => v !== null);
  const bfeStats = computeClvConfidence95(bfeValues);

  // Exact settled Brier score convention matching src/lib/b2b/signals.ts
  const brierTerms: number[] = [];
  for (const row of settledRows) {
    const st = String(row.settlement_status ?? '').toUpperCase();
    if (st !== 'WIN' && st !== 'LOSS') continue;
    const p = finiteNumber(row.model_prob);
    if (p !== null && p >= 0 && p <= 1) {
      brierTerms.push((p - (st === 'WIN' ? 1 : 0)) ** 2);
    }
  }
  const brierN = brierTerms.length;
  const brierScore = brierN > 0 ? brierTerms.reduce((sum, x) => sum + x, 0) / brierN : null;

  return {
    market,
    statusTag: marketStatusTag(market),
    settledCount,
    pendingCount,
    record,
    totalStakedUnits,
    netUnits,
    roiPct: roiPct !== null && Number.isFinite(roiPct) ? roiPct : null,
    roiCi95,
    maxDrawdownUnits,
    pinClv: {
      benchmarkSource: 'pinnacle_close_primary',
      meanPct: pinStats.meanClvPct,
      ci95: sanitizeCi(pinStats.ci95, pinStats.n),
      n: pinStats.n,
      settledCount,
      coverageRatio: settledCount > 0 ? pinStats.n / settledCount : null,
      blended: false,
    },
    bfeClv: {
      benchmarkSource: 'betfair_exchange_close',
      meanPct: bfeStats.meanClvPct,
      ci95: sanitizeCi(bfeStats.ci95, bfeStats.n),
      n: bfeStats.n,
      settledCount,
      coverageRatio: settledCount > 0 ? bfeStats.n / settledCount : null,
      blended: false,
    },
    brierScore,
    brierN,
    powerStatus: classifySamplePower(settledCount),
  };
}

export function computeMarketBreakdown(
  settledInput: readonly MarketBreakdownPick[],
  pendingInput: readonly MarketBreakdownPick[] | Readonly<Record<string, number>> = {},
): MarketBreakdownResult {
  const settledEligible: MarketBreakdownPick[] = [];
  const pendingCounts = new Map<string, number>();

  for (const row of settledInput) {
    if (!isEligiblePublicPick(row)) continue;
    const st = String(row.settlement_status ?? '').toUpperCase();
    if (!st || st === 'PENDING') {
      const m = normalizeMarketBucket(row.market);
      pendingCounts.set(m, (pendingCounts.get(m) ?? 0) + 1);
      continue;
    }
    settledEligible.push(row);
  }

  if (Array.isArray(pendingInput)) {
    for (const row of pendingInput) {
      if (!isEligiblePublicPick(row)) continue;
      const m = normalizeMarketBucket(row.market);
      pendingCounts.set(m, (pendingCounts.get(m) ?? 0) + 1);
    }
  } else {
    for (const [rawMarket, rawCount] of Object.entries(pendingInput)) {
      const cnt = finiteNumber(rawCount);
      if (cnt !== null && cnt > 0) {
        const m = normalizeMarketBucket(rawMarket);
        pendingCounts.set(m, (pendingCounts.get(m) ?? 0) + Math.floor(cnt));
      }
    }
  }

  const byBucket = new Map<string, MarketBreakdownPick[]>();
  const legacyLeagues = new Set<string>();
  let legacyLeagueSettledCount = 0;

  for (const row of settledEligible) {
    const m = normalizeMarketBucket(row.market);
    const list = byBucket.get(m) ?? [];
    list.push(row);
    byBucket.set(m, list);
    const lg = String(row.league_code ?? '').toUpperCase();
    if (lg && LEGACY_NON_CORE_LEAGUES.has(lg)) {
      legacyLeagues.add(lg);
      legacyLeagueSettledCount += 1;
    }
  }

  const allBuckets = new Set<string>([...byBucket.keys(), ...pendingCounts.keys()]);
  const orderedMarkets: string[] = [];
  if (allBuckets.size > 0) {
    orderedMarkets.push('ML', 'AH');
    if (allBuckets.has('OU')) orderedMarkets.push('OU');
    const extras = [...allBuckets]
      .filter((m) => m !== 'ML' && m !== 'AH' && m !== 'OU')
      .sort((a, b) => a.localeCompare(b));
    orderedMarkets.push(...extras);
  }

  const rows = orderedMarkets.map((market) =>
    buildRow(market, byBucket.get(market) ?? [], pendingCounts.get(market) ?? 0),
  );
  const totalPending = [...pendingCounts.values()].reduce((sum, x) => sum + x, 0);
  const total = buildRow('TOTAL', settledEligible, totalPending);

  return {
    rows,
    total,
    legacyLeagueSettledCount,
    legacyLeagueCodes: [...legacyLeagues].sort((a, b) => a.localeCompare(b)),
    blended: false,
  };
}

export function verifyMarketBreakdownReconciliation(
  result: MarketBreakdownResult,
  headline: HeadlineLedgerTotals,
): { ok: boolean; mismatches: string[] } {
  const mismatches: string[] = [];
  const sumSettled = result.rows.reduce((s, r) => s + r.settledCount, 0);
  const sumPending = result.rows.reduce((s, r) => s + r.pendingCount, 0);
  const sumNet = result.rows.reduce((s, r) => s + r.netUnits, 0);
  const sumWins = result.rows.reduce((s, r) => s + r.record.wins, 0);
  const sumHw = result.rows.reduce((s, r) => s + r.record.halfWins, 0);
  const sumP = result.rows.reduce((s, r) => s + r.record.pushes, 0);
  const sumHl = result.rows.reduce((s, r) => s + r.record.halfLosses, 0);
  const sumL = result.rows.reduce((s, r) => s + r.record.losses, 0);
  const sumV = result.rows.reduce((s, r) => s + r.record.voids, 0);

  if (sumSettled !== headline.total_settled_bets) mismatches.push(`settled:${sumSettled}!=${headline.total_settled_bets}`);
  if (sumPending !== headline.pending_bets) mismatches.push(`pending:${sumPending}!=${headline.pending_bets}`);
  if (Math.abs(sumNet - Number(headline.net_profit_units)) >= 1e-6) {
    mismatches.push(`netUnits:${sumNet}!=${headline.net_profit_units}`);
  }
  if (sumWins !== headline.wins) mismatches.push(`wins:${sumWins}!=${headline.wins}`);
  if (sumHw !== headline.half_wins) mismatches.push(`halfWins:${sumHw}!=${headline.half_wins}`);
  if (sumP !== headline.pushes) mismatches.push(`pushes:${sumP}!=${headline.pushes}`);
  if (sumHl !== headline.half_losses) mismatches.push(`halfLosses:${sumHl}!=${headline.half_losses}`);
  if (sumL !== headline.losses) mismatches.push(`losses:${sumL}!=${headline.losses}`);
  if (sumV !== headline.voids) mismatches.push(`voids:${sumV}!=${headline.voids}`);

  return { ok: mismatches.length === 0, mismatches };
}
