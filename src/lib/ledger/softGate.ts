import type { LedgerPick } from './ledgerQueries';

export type LockedPick = Pick<LedgerPick,
  'pick_id' | 'league_code' | 'league_name' | 'home_team' | 'away_team' | 'kickoff_utc' |
  'market' | 'confidence_tier' | 'ev_pct' | 'seal_hash'> & {
  isLocked: true; selection: null; line: null; best_bookmaker: null; best_odds: null;
  seal_payload: null; bookmaker_offers: []; offers: [];
};
export type OpenPick = LedgerPick & { isLocked: false };
export type GatedPick = OpenPick | LockedPick;

export function resolveFreePreviewPickCount(
  env: Record<string, string | undefined> = process.env
): number {
  const raw = env.FREE_PREVIEW_PICKS?.trim();
  if (!raw) return 2;
  const parsed = Number.parseInt(raw, 10);
  if (!Number.isFinite(parsed) || parsed < 0 || parsed > 10) return 2;
  return parsed;
}

export function softGate(
  picks: LedgerPick[],
  member: boolean,
  now = Date.now(),
  freePreviewCount = resolveFreePreviewPickCount()
): GatedPick[] {
  const upcoming = picks.filter(p => p.settlement_status === 'PENDING' && Date.parse(p.kickoff_utc) > now)
    .sort((a, b) => Number(b.confidence_tier === 'HIGH_CONFIDENCE') - Number(a.confidence_tier === 'HIGH_CONFIDENCE')
      || Date.parse(a.kickoff_utc) - Date.parse(b.kickoff_utc) || a.pick_id.localeCompare(b.pick_id));
  return upcoming.map((p, i) => {
    if (member || i < freePreviewCount) return { ...p, isLocked: false };
    const { pick_id, league_code, league_name, home_team, away_team, kickoff_utc, market, confidence_tier, ev_pct } = p;
    return { pick_id, league_code, league_name, home_team, away_team, kickoff_utc, market, confidence_tier, ev_pct,
      seal_hash: (p.seal_hash ?? '').slice(0, 12), isLocked: true, selection: null, line: null,
      best_bookmaker: null, best_odds: null, seal_payload: null, bookmaker_offers: [], offers: [] };
  });
}

export function isOpenPick(pick: GatedPick): pick is OpenPick { return !pick.isLocked; }
