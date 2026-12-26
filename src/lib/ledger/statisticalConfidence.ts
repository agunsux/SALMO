export interface ClvConfidenceSummary {
  n: number;
  meanClvPct: number | null;
  medianClvPct: number | null;
  stdDevPct: number | null;
  standardErrorPct: number | null;
  marginPct: number | null;
  ci95: readonly [number, number] | null;
  beatClosePct: number | null;
  ciLowerBoundPositive: boolean;
}

export interface RoiConfidenceSummary {
  n: number;
  netUnits: number;
  totalStakeUnits: number;
  roiPct: number | null;
  stdDevUnits: number | null;
  standardErrorPct: number | null;
  marginPct: number | null;
  ci95: readonly [number, number] | null;
}

export interface AntiDoubleCountCoverage {
  pinOnlyCount: number;
  bfeOnlyCount: number;
  overlapCount: number;
  unmatchedCount: number;
  distinctSharpCovered: number;
  settledCount: number;
  uniqueCoveragePct: number | null;
  doubleCountDelta: 0;
  blended: false;
}

export interface ValidationGatesStatus {
  gate1B2bPilot200: {
    targetSettled: 200;
    minSettledRange: '150–200';
    settledCount: number;
    sampleReady: boolean;
    positivePinClv: boolean;
    positiveBfeClv: boolean;
    pinCiLowerGtZero: boolean;
    bfeCiLowerGtZero: boolean;
    coverageGe80Pct: boolean;
    status: 'READY_FOR_PILOT_REVIEW' | 'COLLECTING_EVIDENCE';
  };
  gate2RoiStability500: {
    targetSettled: 500;
    settledCount: number;
    sampleReady: boolean;
    status: 'READY_FOR_STABILITY_REVIEW' | 'PENDING_SAMPLE';
  };
}

const Z_95 = 1.96;

function finiteNumbers(values: readonly unknown[]): number[] {
  const out: number[] = [];
  for (const v of values) {
    if (v === null || v === undefined || v === '') continue;
    const n = Number(v);
    if (Number.isFinite(n)) out.push(n);
  }
  return out;
}

export function sampleMean(xs: readonly number[]): number | null {
  if (!xs.length) return null;
  return xs.reduce((acc, x) => acc + x, 0) / xs.length;
}

export function sampleMedian(xs: readonly number[]): number | null {
  if (!xs.length) return null;
  const sorted = [...xs].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 1 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

export function sampleStdDev(xs: readonly number[]): number | null {
  if (xs.length < 2) return null;
  const mean = sampleMean(xs)!;
  const variance = xs.reduce((acc, x) => acc + (x - mean) ** 2, 0) / (xs.length - 1);
  return Math.sqrt(variance);
}

/** Unsigned proportion formatter for 0–100% metrics such as Beat close (never prefixes '+'). */
export function formatUnsignedPct(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
  return `${Number(value).toFixed(digits)}%`;
}

/** Signed percentage formatter for directional deltas such as CLV and ROI. */
export function formatSignedPct(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) return '—';
  const n = Number(value);
  return `${n > 0 ? '+' : ''}${n.toFixed(digits)}%`;
}

/** Normal-approximation 95% confidence interval for a single unblended CLV series. */
export function computeClvConfidence95(rawValues: readonly unknown[]): ClvConfidenceSummary {
  const xs = finiteNumbers(rawValues);
  const n = xs.length;
  if (!n) {
    return {
      n: 0,
      meanClvPct: null,
      medianClvPct: null,
      stdDevPct: null,
      standardErrorPct: null,
      marginPct: null,
      ci95: null,
      beatClosePct: null,
      ciLowerBoundPositive: false,
    };
  }
  const mean = sampleMean(xs)!;
  const median = sampleMedian(xs)!;
  const beatClosePct = (100 * xs.filter((x) => x > 0).length) / n;
  const stdDev = sampleStdDev(xs);
  const se = stdDev === null ? null : stdDev / Math.sqrt(n);
  const margin = se === null ? null : Z_95 * se;
  const ci95: readonly [number, number] | null = margin === null ? null : [mean - margin, mean + margin];
  return {
    n,
    meanClvPct: mean,
    medianClvPct: median,
    stdDevPct: stdDev,
    standardErrorPct: se,
    marginPct: margin,
    ci95,
    beatClosePct,
    ciLowerBoundPositive: ci95 !== null && ci95[0] > 0,
  };
}

/** Empirical normal-approximation 95% confidence interval for 1.00 U flat (or variable stake) ROI. */
export function computeRoiConfidence95(
  rows: readonly { pnl_units: unknown; stake_units?: unknown; settlement_status?: string }[]
): RoiConfidenceSummary {
  const valid = rows.filter((row) => {
    const status = String(row.settlement_status ?? '').toUpperCase();
    if (status === 'VOID' || status === 'PENDING') return false;
    const pnl = row.pnl_units === null || row.pnl_units === undefined || row.pnl_units === '' ? NaN : Number(row.pnl_units);
    const stake = row.stake_units === undefined || row.stake_units === null ? 1 : Number(row.stake_units);
    return Number.isFinite(pnl) && Number.isFinite(stake) && stake > 0;
  });
  const n = valid.length;
  if (!n) {
    return {
      n: 0,
      netUnits: 0,
      totalStakeUnits: 0,
      roiPct: null,
      stdDevUnits: null,
      standardErrorPct: null,
      marginPct: null,
      ci95: null,
    };
  }
  const pnls = valid.map((r) => Number(r.pnl_units));
  const stakes = valid.map((r) => (r.stake_units === undefined || r.stake_units === null ? 1 : Number(r.stake_units)));
  const totalPnl = pnls.reduce((a, b) => a + b, 0);
  const totalStake = stakes.reduce((a, b) => a + b, 0);
  const ratio = totalPnl / totalStake;
  const roiPct = ratio * 100;
  const avgStake = totalStake / n;
  const residuals = valid.map((_, i) => pnls[i] - ratio * stakes[i]);
  const stdDev = sampleStdDev(residuals);
  const sePct = stdDev === null ? null : (stdDev / Math.sqrt(n) / avgStake) * 100;
  const marginPct = sePct === null ? null : Z_95 * sePct;
  const ci95: readonly [number, number] | null = marginPct === null ? null : [roiPct - marginPct, roiPct + marginPct];
  return {
    n,
    netUnits: totalPnl,
    totalStakeUnits: totalStake,
    roiPct,
    stdDevUnits: stdDev,
    standardErrorPct: sePct,
    marginPct,
    ci95,
  };
}

/** Exact DISTINCT pick-id sharp CLV coverage preventing double-counting when both PIN and BFE exist. */
export function computeAntiDoubleCountCoverage(
  pinPickIds: Iterable<string>,
  bfePickIds: Iterable<string>,
  settledIds: Iterable<string>
): AntiDoubleCountCoverage {
  const settled = new Set(settledIds);
  const pinSet = new Set([...pinPickIds].filter((id) => settled.has(id)));
  const bfeSet = new Set([...bfePickIds].filter((id) => settled.has(id)));
  let pinOnlyCount = 0;
  let bfeOnlyCount = 0;
  let overlapCount = 0;
  let unmatchedCount = 0;
  for (const id of settled) {
    const hasPin = pinSet.has(id);
    const hasBfe = bfeSet.has(id);
    if (hasPin && hasBfe) overlapCount++;
    else if (hasPin) pinOnlyCount++;
    else if (hasBfe) bfeOnlyCount++;
    else unmatchedCount++;
  }
  const distinctSharpCovered = pinOnlyCount + bfeOnlyCount + overlapCount;
  const settledCount = settled.size;
  return {
    pinOnlyCount,
    bfeOnlyCount,
    overlapCount,
    unmatchedCount,
    distinctSharpCovered,
    settledCount,
    uniqueCoveragePct: settledCount > 0 ? (100 * distinctSharpCovered) / settledCount : null,
    doubleCountDelta: 0,
    blended: false,
  };
}

/** Transparent two-stage validation gate evaluation (200-pick B2B pilot vs 500-pick ROI stability). */
export function buildValidationGatesStatus(params: {
  settledCount: number;
  pinMeanClvPct: number | null;
  bfeMeanClvPct: number | null;
  pinCiLowPct: number | null;
  bfeCiLowPct: number | null;
  uniqueCoveragePct: number | null;
}): ValidationGatesStatus {
  const { settledCount, pinMeanClvPct, bfeMeanClvPct, pinCiLowPct, bfeCiLowPct, uniqueCoveragePct } = params;
  const sampleReady1 = settledCount >= 150;
  const positivePinClv = pinMeanClvPct !== null && pinMeanClvPct > 2.0;
  const positiveBfeClv = bfeMeanClvPct !== null && bfeMeanClvPct > 2.0;
  const pinCiLowerGtZero = pinCiLowPct !== null && pinCiLowPct > 0;
  const bfeCiLowerGtZero = bfeCiLowPct !== null && bfeCiLowPct > 0;
  const coverageGe80Pct = uniqueCoveragePct !== null && uniqueCoveragePct >= 80.0;
  const gate1Pass =
    settledCount >= 200 &&
    positivePinClv &&
    positiveBfeClv &&
    (pinCiLowerGtZero || bfeCiLowerGtZero) &&
    coverageGe80Pct;
  const gate2Ready = settledCount >= 500;
  return {
    gate1B2bPilot200: {
      targetSettled: 200,
      minSettledRange: '150–200',
      settledCount,
      sampleReady: sampleReady1,
      positivePinClv,
      positiveBfeClv,
      pinCiLowerGtZero,
      bfeCiLowerGtZero,
      coverageGe80Pct,
      status: gate1Pass ? 'READY_FOR_PILOT_REVIEW' : 'COLLECTING_EVIDENCE',
    },
    gate2RoiStability500: {
      targetSettled: 500,
      settledCount,
      sampleReady: gate2Ready,
      status: gate2Ready ? 'READY_FOR_STABILITY_REVIEW' : 'PENDING_SAMPLE',
    },
  };
}
