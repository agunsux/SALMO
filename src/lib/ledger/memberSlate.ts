import { currentMember } from '@/lib/auth/supabaseServer';
import { isAdminUser } from '@/lib/auth/adminIdentity';
import { getSafeUpcomingPicks } from './safeLedgerData';
import { getLatestPickWaveIds } from './latestPickWave';
import { isPublicOpenAccess } from './openAccess';
import { softGate } from './softGate';
import type { LedgerPick } from './ledgerQueries';

export async function getMemberSlate() {
  const openAccess = isPublicOpenAccess();
  const [picks, memberUser] = await Promise.all([
    getSafeUpcomingPicks(),
    openAccess ? Promise.resolve(null) : currentMember(),
  ]);
  const member = Boolean(memberUser);
  const isAdmin = isAdminUser(memberUser);
  return {
    picks: softGate(picks, openAccess || member || isAdmin),
    latestWaveIds: Array.from(getLatestPickWaveIds(picks)),
    member,
    isAdmin,
    openAccess,
  };
}

export async function canReadPending(pick: LedgerPick) {
  if (pick.settlement_status !== 'PENDING' || isPublicOpenAccess() || await currentMember()) {
    return true;
  }
  return (await getMemberSlate()).picks.some(p => p.pick_id === pick.pick_id && !p.isLocked);
}
