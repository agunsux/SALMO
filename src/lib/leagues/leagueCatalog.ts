import { LEAGUE_MARKET_EDGE_POLICIES, type LeagueMarketEdgePolicy } from '@/lib/archive/edgePolicyConfig';

export type LeaguePolicyTier = 'GO' | 'PILOT_WATCHLIST' | 'SHADOW' | 'ARCHIVED';

export interface ActiveLeagueMeta {
  code: string;
  slug: string;
  name: string;
  country: string;
  group: 'HIGH_DISPARITY' | 'POPULAR';
  policyTier: LeaguePolicyTier;
  minEvHcPct: number;
  minEvStdPct: number;
  efficiencyNote: string;
}

// Phase 7D Zero-Quota Slot Swap (10 active leagues across 2 OddsPapi batches x 5):
// Batch 1 (Published Core GO + Pilot): I1, T1, E1, I2, E2
// Batch 2 (Core Popular GO + Pilot + Shadow Observation): E0, D1, SC0, E3, G1
export const ACTIVE_10_LEAGUES: ReadonlyArray<ActiveLeagueMeta> = [
  {
    code: 'I1',
    slug: 'serie-a',
    name: 'Serie A',
    country: 'Italy',
    group: 'HIGH_DISPARITY',
    policyTier: 'GO',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Strongest Top-5 sharp-vs-soft Moneyline dispersion in the 2023–2026 walk-forward audit (+28.70% OOS ROI, +4.03% Mean CLV, n=191).',
  },
  {
    code: 'T1',
    slug: 'super-lig',
    name: 'Süper Lig',
    country: 'Türkiye',
    group: 'HIGH_DISPARITY',
    policyTier: 'GO',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Powered OOS Moneyline sample (208 bets, +16.33% ROI, +2.55% Mean CLV) driven by wide regional retail bookmaker disagreement.',
  },
  {
    code: 'E1',
    slug: 'championship',
    name: 'EFL Championship',
    country: 'England',
    group: 'HIGH_DISPARITY',
    policyTier: 'GO',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Dense 46-match fixture schedule creating persistent sharp-vs-soft Moneyline pricing lag (+16.65% OOS ROI, +2.34% Mean CLV, n=147).',
  },
  {
    code: 'I2',
    slug: 'serie-b',
    name: 'Serie B',
    country: 'Italy',
    group: 'HIGH_DISPARITY',
    policyTier: 'GO',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Independently calibrated Tier-2 breakout (+26.81% OOS ROI, +3.79% Mean CLV across 198 ML bets, p=0.0070, 4/4 seasons positive).',
  },
  {
    code: 'E2',
    slug: 'league-one',
    name: 'EFL League One',
    country: 'England',
    group: 'HIGH_DISPARITY',
    policyTier: 'PILOT_WATCHLIST',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Pilot · Building Track Record — independently calibrated Tier-2 league (+7.20% OOS ROI, +1.67% Mean CLV across 156 ML bets; live forward validation active).',
  },
  {
    code: 'E0',
    slug: 'premier-league',
    name: 'Premier League',
    country: 'England',
    group: 'POPULAR',
    policyTier: 'GO',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'Hyper-efficient global flagship league — guarded by stricter +3.5% High Confidence EV threshold (+10.72% OOS ROI, +3.34% Mean CLV, n=117).',
  },
  {
    code: 'D1',
    slug: 'bundesliga',
    name: 'Bundesliga',
    country: 'Germany',
    group: 'POPULAR',
    policyTier: 'GO',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'Core Top-5 league guarded by +3.5% High Confidence EV floor (+10.08% OOS ROI, +3.51% Mean CLV across 99 ML bets).',
  },
  {
    code: 'SC0',
    slug: 'scottish-premiership',
    name: 'Scottish Premiership',
    country: 'Scotland',
    group: 'HIGH_DISPARITY',
    policyTier: 'SHADOW',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Shadow observation — high OOS yield (+37.74%, +1.95% CLV) on a small 12-team sample (n=46); accumulating forward CLV evidence before promotion.',
  },
  {
    code: 'E3',
    slug: 'league-two',
    name: 'EFL League Two',
    country: 'England',
    group: 'HIGH_DISPARITY',
    policyTier: 'PILOT_WATCHLIST',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Historical walk-forward Moneyline: 159 bets, +2.307% mean CLV, +5.868% flat ROI, yield p=0.3247, ECE 0.01664; not a verified forward track record.',
  },
  {
    code: 'G1',
    slug: 'super-league-greece',
    name: 'Super League Greece',
    country: 'Greece',
    group: 'HIGH_DISPARITY',
    policyTier: 'SHADOW',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Shadow observation — privately tracking forward CLV (+4.50% OOS ROI, +1.47% Mean CLV across 90 ML bets); not yet published as live picks.',
  },
];

// Leagues retired from active scanning in Phases 7C and 7D.
// Retained strictly so historical immutable ledger entries and legacy league links resolve cleanly without 404.
export const ARCHIVED_LEAGUES: ReadonlyArray<ActiveLeagueMeta> = [
  {
    code: 'P1',
    slug: 'primeira-liga',
    name: 'Primeira Liga',
    country: 'Portugal',
    group: 'HIGH_DISPARITY',
    policyTier: 'ARCHIVED',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Retired from active scanning (−0.10% historical OOS ML CLV); historical records remain accessible.',
  },
  {
    code: 'B1',
    slug: 'pro-league',
    name: 'Belgian Pro League',
    country: 'Belgium',
    group: 'HIGH_DISPARITY',
    policyTier: 'ARCHIVED',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Retired from active scanning after negative walk-forward OOS Moneyline yield (-32.39% M3 / -27.27% M4); historical ledger records remain immutable.',
  },
  {
    code: 'SP1',
    slug: 'la-liga',
    name: 'La Liga',
    country: 'Spain',
    group: 'POPULAR',
    policyTier: 'ARCHIVED',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'Retired from active scanning after negative walk-forward OOS Moneyline yield (-9.88% across 154 bets); historical ledger records remain immutable.',
  },
  {
    code: 'F1',
    slug: 'ligue-1',
    name: 'Ligue 1',
    country: 'France',
    group: 'POPULAR',
    policyTier: 'ARCHIVED',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'Retired from active scanning after negative walk-forward OOS Moneyline yield (-2.27% across 129 bets); historical ledger records remain immutable.',
  },
];

export const CORE_GO_LEAGUES: ReadonlyArray<ActiveLeagueMeta> = ACTIVE_10_LEAGUES.filter(
  (l) => l.policyTier === 'GO'
);

export const PUBLIC_PILOT_LEAGUES: ReadonlyArray<ActiveLeagueMeta> = ACTIVE_10_LEAGUES.filter(
  (l) => l.policyTier === 'PILOT_WATCHLIST'
);

export const PUBLIC_PUBLISHED_LEAGUES: ReadonlyArray<ActiveLeagueMeta> = ACTIVE_10_LEAGUES.filter(
  (l) => l.policyTier === 'GO' || l.policyTier === 'PILOT_WATCHLIST'
);

export const SHADOW_OBSERVATION_LEAGUES: ReadonlyArray<ActiveLeagueMeta> = ACTIVE_10_LEAGUES.filter(
  (l) => l.policyTier === 'SHADOW'
);

export function findLeagueBySlugOrCode(param: string): ActiveLeagueMeta | undefined {
  const norm = param.trim().toLowerCase();
  return (
    ACTIVE_10_LEAGUES.find((l) => l.slug === norm || l.code.toLowerCase() === norm) ??
    ARCHIVED_LEAGUES.find((l) => l.slug === norm || l.code.toLowerCase() === norm)
  );
}

export function getLeagueName(code: string): string {
  return findLeagueBySlugOrCode(code)?.name ?? code;
}

export function getAuditPoliciesForLeague(leagueCode: string): LeagueMarketEdgePolicy[] {
  const code = leagueCode.trim().toUpperCase();
  return LEAGUE_MARKET_EDGE_POLICIES.filter((p) => p.leagueCode === code);
}
