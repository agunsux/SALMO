import { computeMiniKelly } from '@/lib/ledger/marketIntelligence';

/** Shared public allowlist; no server credentials or query module in client bundles. */
export const PUBLIC_FAIR_PRICE_LEAGUES = ['E0', 'E1', 'E2', 'E3', 'I1', 'I2', 'D1', 'T1'] as const;

/** Pure presentation and local-calculation helpers for approved fair-price snapshots. */
export type BookieVerdict = 'PLAYABLE' | 'MARGINAL' | 'NEGATIVE' | 'INVALID';

export interface BookieOddsCheck {
  evPct: number | null;
  verdict: BookieVerdict;
  explanation: 'Meets SALMO +2% bar' | 'Below SALMO +2% bar' | 'Skip / Negative EV' | 'Enter valid odds';
  flatStakeUnits: number | null;
  quarterKellyUnits: number | null;
}

export function fairOdds(probability: number): number | null {
  return Number.isFinite(probability) && probability > 0 && probability < 1 ? 1 / probability : null;
}

export function impliedProbability(decimalOdds: number): number | null {
  return Number.isFinite(decimalOdds) && decimalOdds > 1 ? 1 / decimalOdds : null;
}

export function minimumPlayableOdds(sharpFairOdds: number, threshold = 0.02): number | null {
  return Number.isFinite(sharpFairOdds) && sharpFairOdds > 1 && Number.isFinite(threshold) && threshold >= 0
    ? sharpFairOdds * (1 + threshold)
    : null;
}

export function strongValueOdds(sharpFairOdds: number): number | null {
  return minimumPlayableOdds(sharpFairOdds, 0.05);
}

export function marketSpreadTier(spreadPct: number | null | undefined): 'ALIGNED' | 'SOFT_LAGGING' | 'UNAVAILABLE' {
  if (spreadPct == null || !Number.isFinite(spreadPct)) return 'UNAVAILABLE';
  return spreadPct > 2 ? 'SOFT_LAGGING' : 'ALIGNED';
}

/** Readable odds formatter; invalid/unavailable observations remain an em dash, never a fabricated price. */
export function formatFairOdds(value: number | null | undefined, digits = 2): string {
  return value != null && Number.isFinite(value) && value > 1 ? value.toFixed(digits) : '—';
}

/** Local only: no network calls. A 0.25 Kelly recommendation is capped at 2% of bankroll. */
export function checkBookieOdds(userBookieOdds: number, sharpFairOdds: number, bankrollUnits = 100): BookieOddsCheck {
  if (!Number.isFinite(userBookieOdds) || userBookieOdds <= 1.01 || !Number.isFinite(sharpFairOdds) || sharpFairOdds <= 1
      || !Number.isFinite(bankrollUnits) || bankrollUnits < 0) {
    return { evPct: null, verdict: 'INVALID', explanation: 'Enter valid odds', flatStakeUnits: null, quarterKellyUnits: null };
  }
  const evPct = (userBookieOdds / sharpFairOdds - 1) * 100;
  const verdict: BookieVerdict = userBookieOdds >= sharpFairOdds * 1.02 ? 'PLAYABLE' : evPct < 0 ? 'NEGATIVE' : 'MARGINAL';
  const probability = 1 / sharpFairOdds;
  const kelly = computeMiniKelly({ bankroll: bankrollUnits, winProbPct: probability * 100,
    decimalOdds: userBookieOdds, kellyFraction: 0.25, maxCapPct: 2 });
  const quarterKellyUnits = verdict === 'PLAYABLE' ? kelly.recommendedStake : 0;
  return {
    evPct,
    verdict,
    explanation: verdict === 'PLAYABLE' ? 'Meets SALMO +2% bar' : verdict === 'MARGINAL' ? 'Below SALMO +2% bar' : 'Skip / Negative EV',
    flatStakeUnits: verdict === 'PLAYABLE' ? Math.min(1, bankrollUnits) : 0,
    quarterKellyUnits,
  };
}