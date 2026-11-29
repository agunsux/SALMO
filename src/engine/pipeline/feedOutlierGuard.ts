// SALMO.DEV — EPIC 81: Feed Outlier Sanity Guard
// Automatically rejects malformed bookmaker quotes before inference:
// Condition 1: |ln(O_soft / O_sharp)| > 0.35
// Condition 2: |1/O_soft - 1/O_sharp| > 0.25

export interface OutlierCheckResult {
  valid: boolean;
  rejectionCode?: 'OUTLIER_QUOTE_REJECTED';
  logRatio?: number;
  probDiff?: number;
  reason?: string;
}

export class FeedOutlierGuard {
  public static readonly MAX_LOG_RATIO = 0.35;
  public static readonly MAX_PROB_DIFF = 0.25;

  /**
   * Validates a pair of soft and sharp bookmaker odds.
   * Returns valid: true if within bounds; valid: false with rejection detail if malformed.
   */
  public static validateQuote(oddsSoft: number, oddsSharp: number): OutlierCheckResult {
    if (oddsSoft <= 1.0 || oddsSharp <= 1.0 || isNaN(oddsSoft) || isNaN(oddsSharp)) {
      return {
        valid: false,
        rejectionCode: 'OUTLIER_QUOTE_REJECTED',
        reason: `Invalid decimal odds supplied: soft=${oddsSoft}, sharp=${oddsSharp}`,
      };
    }

    const logRatio = Math.abs(Math.log(oddsSoft / oddsSharp));
    const probDiff = Math.abs(1.0 / oddsSoft - 1.0 / oddsSharp);

    if (logRatio > this.MAX_LOG_RATIO || probDiff > this.MAX_PROB_DIFF) {
      return {
        valid: false,
        rejectionCode: 'OUTLIER_QUOTE_REJECTED',
        logRatio: Number(logRatio.toFixed(4)),
        probDiff: Number(probDiff.toFixed(4)),
        reason: `Quote rejected by Outlier Sanity Guard: |ln(soft/sharp)|=${logRatio.toFixed(4)} (max ${this.MAX_LOG_RATIO}) or |1/soft - 1/sharp|=${probDiff.toFixed(4)} (max ${this.MAX_PROB_DIFF})`,
      };
    }

    return {
      valid: true,
      logRatio: Number(logRatio.toFixed(4)),
      probDiff: Number(probDiff.toFixed(4)),
    };
  }
}
