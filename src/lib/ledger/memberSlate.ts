import { currentMember } from '@/lib/auth/supabaseServer';
import { getSafeUpcomingPicks } from './safeLedgerData';
import { softGate } from './softGate';
import type { LedgerPick } from './ledgerQueries';

export async function getMemberSlate() {
  const [picks, member] = await Promise.all([getSafeUpcomingPicks(), currentMember()]);
  return { picks: softGate(picks, Boolean(member)), member: Boolean(member) };
}

export async function canReadPending(pick: LedgerPick) {
  if (pick.settlement_status !== 'PENDING' || await currentMember()) return true;
  return (await getMemberSlate()).picks.some(p => p.pick_id === pick.pick_id && !p.isLocked);
}
