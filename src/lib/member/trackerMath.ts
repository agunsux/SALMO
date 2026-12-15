export const PUBLIC_FOOTBALL_LEAGUES = ['E0', 'E1', 'E2', 'E3', 'I1', 'I2', 'D1', 'T1'] as const;
export const PUBLIC_FOOTBALL_MARKETS = ['ML', 'AH', 'OU'] as const;
export const PUBLIC_FOOTBALL_TIERS = ['HIGH_CONFIDENCE', 'STANDARD_VALUE'] as const;

export function isTrackableFootballPick(pick: { league_code: string; market: string; confidence_tier: string }) {
  return (PUBLIC_FOOTBALL_LEAGUES as readonly string[]).includes(pick.league_code)
    && (PUBLIC_FOOTBALL_MARKETS as readonly string[]).includes(pick.market)
    && (PUBLIC_FOOTBALL_TIERS as readonly string[]).includes(pick.confidence_tier);
}

export function personalPnl(status: string, odds: number, stake: number): number | null {
  switch (status) {
    case 'WIN': return (odds - 1) * stake;
    case 'HALF_WIN': return (odds - 1) * stake / 2;
    case 'LOSS': return -stake;
    case 'HALF_LOSS': return -stake / 2;
    case 'PUSH': case 'VOID': return 0;
    default: return null;
  }
}

export type TrackedPick = {
  pick_id: string; league_code: string; home_team: string; away_team: string; kickoff_utc: string;
  market: string; line: number | null; selection: string; best_odds: number; odds_taken: number | null;
  stake_units: number; notes: string | null; settlement_status: string; settled_at: string | null;
  pnl_units: number | null; clv_pct: number | null;
};

export function trackerStats(picks: TrackedPick[]) {
  const settled = picks.filter(p => p.pnl_units !== null).sort((a, b) =>
    Date.parse(a.settled_at ?? a.kickoff_utc) - Date.parse(b.settled_at ?? b.kickoff_utc) || a.pick_id.localeCompare(b.pick_id));
  let net = 0, staked = 0, wins = 0, losses = 0, pushes = 0, clv = 0, clvCount = 0;
  const curve = settled.map(p => {
    net += p.pnl_units ?? 0;
    if (p.settlement_status !== 'VOID') staked += p.stake_units;
    if (['WIN', 'HALF_WIN'].includes(p.settlement_status)) wins++;
    if (['LOSS', 'HALF_LOSS'].includes(p.settlement_status)) losses++;
    if (p.settlement_status === 'PUSH') pushes++;
    if (p.clv_pct !== null) { clv += p.clv_pct; clvCount++; }
    return { at: p.settled_at ?? p.kickoff_utc, units: net };
  });
  return { pending_count: picks.length - settled.length, settled_count: settled.length, wins, losses, pushes,
    net_units: net, roi_pct: staked ? net / staked * 100 : null,
    win_rate_pct: wins + losses ? wins / (wins + losses) * 100 : null,
    mean_clv_pct: clvCount ? clv / clvCount : null, curve };
}