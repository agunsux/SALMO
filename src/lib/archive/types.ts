// src/lib/archive/types.ts
// SALMO / HandicapLab — Strict TypeScript Contracts for Historical Football Archive (`archive` schema)
// Completely decoupled from ProbabilityEngine to preserve "Freeze the Interfaces, Not the Intelligence".

export type ArchiveOutcome1X2 = 'H' | 'D' | 'A';

export type ArchiveAHSide = 'home' | 'away';

export type ArchiveAHOutcome = 'WIN' | 'HALF_WIN' | 'PUSH' | 'HALF_LOSS' | 'LOSS';

export interface AHSettlementResult {
  outcome: ArchiveAHOutcome;
  /** Exact stake-unit multiplier: +1.0 (WIN), +0.5 (HALF_WIN), 0.0 (PUSH), -0.5 (HALF_LOSS), -1.0 (LOSS) */
  pnlMultiplier: number;
}

export interface ArchiveLeague {
  leagueCode: string;
  leagueName: string;
  country: string;
  tier: 1 | 2;
  understatSlug: string | null;
  apiFootballLeagueId: number | null;
  isActive: boolean;
}

export interface MatchXgMetrics {
  homeXg: number | null;
  awayXg: number | null;
  homeNpxg: number | null;
  awayNpxg: number | null;
  homeShots: number | null;
  awayShots: number | null;
  homeSot: number | null;
  awaySot: number | null;
  homePpda: number | null;
  awayPpda: number | null;
  homeDeep: number | null;
  awayDeep: number | null;
}

export interface PinnacleOddsSnapshot {
  open1x2: { home: number | null; draw: number | null; away: number | null };
  close1x2: { home: number | null; draw: number | null; away: number | null };
  openOu25: { over: number | null; under: number | null };
  closeOu25: { over: number | null; under: number | null };
  openAh: { line: number | null; home: number | null; away: number | null };
  closeAh: { line: number | null; home: number | null; away: number | null };
  overroundClose: {
    oneXTwo: number | null;
    ou25: number | null;
    ah: number | null;
  };
}

export interface DeviggedProbabilities {
  /** 3-way Shin de-vigged Pinnacle opening probabilities (sum = 1.0) */
  open1x2: { home: number | null; draw: number | null; away: number | null };
  /** 3-way Shin de-vigged Pinnacle closing probabilities (sum = 1.0) */
  close1x2: { home: number | null; draw: number | null; away: number | null };
  /** 2-way Power de-vigged Pinnacle opening O/U 2.5 probabilities (sum = 1.0) */
  openOu25: { over: number | null; under: number | null };
  /** 2-way Power de-vigged Pinnacle closing O/U 2.5 probabilities (sum = 1.0) */
  closeOu25: { over: number | null; under: number | null };
  /** 2-way Power de-vigged Pinnacle opening AH probabilities (sum = 1.0) */
  openAh: { home: number | null; away: number | null };
  /** 2-way Power de-vigged Pinnacle closing AH probabilities (sum = 1.0) */
  closeAh: { home: number | null; away: number | null };
}

export interface SoftReferenceOdds {
  b365Open1x2: { home: number | null; draw: number | null; away: number | null };
  b365Close1x2: { home: number | null; draw: number | null; away: number | null };
  b365Ou25: { over: number | null; under: number | null };
  b365Ah: { home: number | null; away: number | null };
  max1x2: { home: number | null; draw: number | null; away: number | null };
  avg1x2: { home: number | null; draw: number | null; away: number | null };
  maxOu25: { over: number | null; under: number | null };
  maxAh: { home: number | null; away: number | null };
}

export type SharpBenchmarkSource = 'pinnacle' | 'betfair_exchange' | 'market_avg';

export interface UnifiedSharpProbabilities {
  open1x2Source: SharpBenchmarkSource | null;
  open1x2: { home: number | null; draw: number | null; away: number | null };
  close1x2Source: SharpBenchmarkSource | null;
  close1x2: { home: number | null; draw: number | null; away: number | null };
  openOu25Source: SharpBenchmarkSource | null;
  openOu25: { over: number | null; under: number | null };
  closeOu25Source: SharpBenchmarkSource | null;
  closeOu25: { over: number | null; under: number | null };
  openAhSource: SharpBenchmarkSource | null;
  openAhLine: number | null;
  openAh: { home: number | null; away: number | null };
  closeAhSource: SharpBenchmarkSource | null;
  closeAhLine: number | null;
  closeAh: { home: number | null; away: number | null };
}

export interface CanonicalHistoricalMatch {
  matchUid: string;
  leagueCode: string;
  seasonCode: string;
  /** ISO date YYYY-MM-DD (point-in-time ordering boundary) */
  matchDate: string;
  kickoffUtc: string | null;
  homeTeamId: string;
  awayTeamId: string;
  homeTeamName: string;
  awayTeamName: string;
  homeGoals: number;
  awayGoals: number;
  htHomeGoals: number | null;
  htAwayGoals: number | null;
  outcome1x2: ArchiveOutcome1X2;
  bttsYes: boolean;
  over25: boolean;
  goalDiff: number;
  xg: MatchXgMetrics;
  pinnacleOdds: PinnacleOddsSnapshot;
  deviggedProbabilities: DeviggedProbabilities;
  sharpProbabilities?: UnifiedSharpProbabilities;
  softOdds: SoftReferenceOdds;
  hasPinnacleClose: boolean;
  hasSharpClose?: boolean;
  hasXg: boolean;
  understatMatchId: number | null;
  updatedAt: string;
}

export interface TeamPointInTimeMatch {
  matchUid: string;
  leagueCode: string;
  seasonCode: string;
  matchDate: string;
  kickoffUtc: string | null;
  teamId: string;
  teamName: string;
  opponentId: string;
  opponentName: string;
  isHome: boolean;
  goalsFor: number;
  goalsAgainst: number;
  xgFor: number | null;
  xgAgainst: number | null;
  npxgFor: number | null;
  npxgAgainst: number | null;
  shotsFor: number | null;
  shotsAgainst: number | null;
  sotFor: number | null;
  sotAgainst: number | null;
  ppda: number | null;
  points: 0 | 1 | 3;
}

export interface LeagueQueryOptions {
  seasons?: string[];
  /** Inclusive lower bound YYYY-MM-DD */
  fromDate?: string;
  /** Inclusive upper bound YYYY-MM-DD */
  toDate?: string;
  /** Strictly exclusive upper bound YYYY-MM-DD (LeakageGuard: match_date < beforeDate) */
  beforeDate?: string;
  requirePinnacleClose?: boolean;
  requireSharpClose?: boolean;
  requireXg?: boolean;
  limit?: number;
}

export interface WalkForwardSplitOptions {
  seasons?: string[];
  /** Optional exclusive upper bound YYYY-MM-DD on the validation window */
  validationBeforeDate?: string;
  /** Optional inclusive lower bound YYYY-MM-DD on the training window */
  trainFromDate?: string;
  requirePinnacleClose?: boolean;
  requireSharpClose?: boolean;
  requireXg?: boolean;
}

export interface WalkForwardSplit {
  leagueCode: string;
  splitDate: string;
  /** Strictly causal training set: every row satisfies matchDate < splitDate */
  train: CanonicalHistoricalMatch[];
  /** Out-of-sample validation set: every row satisfies matchDate >= splitDate */
  validation: CanonicalHistoricalMatch[];
}

export interface TeamHistoryQueryOptions {
  /** Mandatory LeakageGuard cutoff (YYYY-MM-DD): strictly enforces match_date < beforeDate */
  beforeDate: string;
  limit?: number;
  leagueCode?: string;
  venue?: 'all' | 'home' | 'away';
}

/**
 * Minimal parameterized PostgreSQL query interface compatible with `pg.Pool`, `pg.PoolClient`,
 * and deterministic unit-test stubs (zero ORM bloat).
 */
export interface ArchiveQueryable {
  query<T extends Record<string, unknown> = Record<string, unknown>>(
    text: string,
    params?: unknown[]
  ): Promise<{ rows: T[] }>;
}
