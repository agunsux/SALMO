import { LEAGUE_MARKET_EDGE_POLICIES, type LeagueMarketEdgePolicy } from '@/lib/archive/edgePolicyConfig';

export interface ActiveLeagueMeta {
  code: string;
  slug: string;
  name: string;
  country: string;
  group: 'HIGH_DISPARITY' | 'POPULAR';
  minEvHcPct: number;
  minEvStdPct: number;
  efficiencyNote: string;
}

export const ACTIVE_10_LEAGUES: ReadonlyArray<ActiveLeagueMeta> = [
  {
    code: 'I1',
    slug: 'serie-a',
    name: 'Serie A',
    country: 'Italy',
    group: 'HIGH_DISPARITY',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Strongest Top-5 sharp-vs-soft Moneyline dispersion in the 2023–2026 walk-forward audit (+4.03% OOS Mean CLV).',
  },
  {
    code: 'T1',
    slug: 'super-lig',
    name: 'Süper Lig',
    country: 'Türkiye',
    group: 'HIGH_DISPARITY',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Powered OOS Moneyline sample (208 bets, +2.55% Mean CLV) driven by wide regional retail bookmaker disagreement.',
  },
  {
    code: 'E1',
    slug: 'championship',
    name: 'EFL Championship',
    country: 'England',
    group: 'HIGH_DISPARITY',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Dense 46-match fixture schedule creates frequent soft-book lag on quarter-line Asian Handicap and Asian Goal Lines.',
  },
  {
    code: 'P1',
    slug: 'primeira-liga',
    name: 'Primeira Liga',
    country: 'Portugal',
    group: 'HIGH_DISPARITY',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Top-heavy club strength gradient makes Asian Handicap quarter lines (-0.75 / -1.25) sharper than fixed 1X2 retail lines.',
  },
  {
    code: 'B1',
    slug: 'pro-league',
    name: 'Belgian Pro League',
    country: 'Belgium',
    group: 'HIGH_DISPARITY',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'High-tempo scoring variance with meaningful Asian Total line movement between Pinnacle open and soft retail books.',
  },
  {
    code: 'SC0',
    slug: 'scottish-premiership',
    name: 'Scottish Premiership',
    country: 'Scotland',
    group: 'HIGH_DISPARITY',
    minEvHcPct: 3.0,
    minEvStdPct: 2.5,
    efficiencyNote: 'Lower retail liquidity produces selective +EV pockets when verified strictly against Pinnacle opening benchmarks.',
  },
  {
    code: 'E0',
    slug: 'premier-league',
    name: 'Premier League',
    country: 'England',
    group: 'POPULAR',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'Hyper-efficient global flagship league — guarded by stricter +3.5% High Confidence EV threshold and FeedOutlierGuard.',
  },
  {
    code: 'SP1',
    slug: 'la-liga',
    name: 'La Liga',
    country: 'Spain',
    group: 'POPULAR',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'Tight pricing on headline 1X2 favorites; highest discipline required with +3.5% High Confidence EV gate.',
  },
  {
    code: 'D1',
    slug: 'bundesliga',
    name: 'Bundesliga',
    country: 'Germany',
    group: 'POPULAR',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'High-scoring profile creates attractive Asian Goal Line (2.75 / 3.00 / 3.25) pricing opportunities vs soft books.',
  },
  {
    code: 'F1',
    slug: 'ligue-1',
    name: 'Ligue 1',
    country: 'France',
    group: 'POPULAR',
    minEvHcPct: 3.5,
    minEvStdPct: 2.0,
    efficiencyNote: 'Guarded by +3.5% High Confidence floor and strict 1.50 minimum odds to eliminate heavy-favorite hit-rate padding.',
  },
];

export function findLeagueBySlugOrCode(param: string): ActiveLeagueMeta | undefined {
  const norm = param.trim().toLowerCase();
  return ACTIVE_10_LEAGUES.find((l) => l.slug === norm || l.code.toLowerCase() === norm);
}

export function getAuditPoliciesForLeague(leagueCode: string): LeagueMarketEdgePolicy[] {
  const code = leagueCode.trim().toUpperCase();
  return LEAGUE_MARKET_EDGE_POLICIES.filter((p) => p.leagueCode === code);
}
