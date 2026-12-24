export interface RoiUncertainty {
  n: number;
  meanUnitPnl: number | null;
  standardErrorPct: number | null;
  roiPct: number | null;
  ci95: readonly [number, number] | null;
  note: string | null;
}

/** Empirical normal-approximation interval from settled per-unit ledger PnL; VOID is excluded. */
export function calculateRoiUncertainty(
  unitPnls: readonly unknown[],
  stakedPerPick = 1,
  statuses?: readonly string[],
): RoiUncertainty {
  const returns = unitPnls.filter((value, index): value is number =>
    typeof value === 'number' && Number.isFinite(value) && statuses?.[index]?.toUpperCase() !== 'VOID'
  );
  const n = returns.length;
  if (!n || !Number.isFinite(stakedPerPick) || stakedPerPick <= 0) {
    return { n: 0, meanUnitPnl: null, standardErrorPct: null, roiPct: null, ci95: null, note: 'Insufficient settled observations to estimate an ROI interval.' };
  }
  const mean = returns.reduce((sum, value) => sum + value, 0) / n;
  const sampleVariance = n > 1 ? returns.reduce((sum, value) => sum + (value - mean) ** 2, 0) / (n - 1) : null;
  const roiPct = (mean / stakedPerPick) * 100;
  const standardErrorPct = sampleVariance === null ? null : Math.sqrt(sampleVariance / n) / stakedPerPick * 100;
  const ci95 = standardErrorPct === null ? null : [roiPct - 1.96 * standardErrorPct, roiPct + 1.96 * standardErrorPct] as const;
  return { n, meanUnitPnl: mean, standardErrorPct, roiPct, ci95,
    note: n < 150 ? 'Early sample — track Sharp CLV toward the 150–200 validation gate.' : null };
}

/** Ratio-of-means ROI interval; accommodates actual variable stakes without assuming 1U. */
export function calculateLedgerRoiUncertainty(rows: readonly {
  pnl_units: number | null; stake_units: number; settlement_status: string;
}[]): RoiUncertainty {
  const valid = rows.filter(row => row.settlement_status !== 'VOID' && row.settlement_status !== 'PENDING'
    && row.pnl_units !== null && Number.isFinite(Number(row.pnl_units))
    && Number.isFinite(Number(row.stake_units)) && Number(row.stake_units) > 0);
  if (!valid.length) return calculateRoiUncertainty([]);
  const n = valid.length;
  const totalStake = valid.reduce((sum, row) => sum + Number(row.stake_units), 0);
  const totalPnl = valid.reduce((sum, row) => sum + Number(row.pnl_units), 0);
  const ratio = totalPnl / totalStake;
  const residuals = valid.map(row => Number(row.pnl_units) - ratio * Number(row.stake_units));
  const estimate = calculateRoiUncertainty(residuals, totalStake / n);
  const roiPct = ratio * 100;
  return { ...estimate, meanUnitPnl: totalPnl / n, roiPct,
    ci95: estimate.standardErrorPct === null ? null : [roiPct - 1.96 * estimate.standardErrorPct, roiPct + 1.96 * estimate.standardErrorPct] };
}