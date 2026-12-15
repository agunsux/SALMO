import { decimal, isPickId, memberBody, memberDb, memberRequest, privateJson } from '@/lib/member/memberDashboard';
import { PUBLIC_FOOTBALL_LEAGUES, PUBLIC_FOOTBALL_MARKETS, PUBLIC_FOOTBALL_TIERS } from '@/lib/member/trackerMath';

export const dynamic = 'force-dynamic';
export const POST = (req: Request) => memberRequest(async user => {
  const body = await memberBody(req);
  const pickId = body?.pick_id;
  if (!body || !isPickId(pickId)) return privateJson({ error: 'invalid_pick' }, 400);
  const { stake_units, odds_taken, notes } = body;
  if ((stake_units !== undefined && !decimal(stake_units, 0.01, 100, 2))
    || (odds_taken !== undefined && odds_taken !== null && !decimal(odds_taken, 1.01, 99999.999, 3))
    || (notes !== undefined && notes !== null && (typeof notes !== 'string' || [...notes].length > 280 || notes.includes('\0')))) {
    return privateJson({ error: 'invalid_tracker_fields' }, 400);
  }
  const db = memberDb();
  const { data, error } = await db.from('salmo_picks_ledger').select('pick_id').eq('pick_id', pickId)
    .eq('is_published', true).or('status.is.null,status.eq.ACTIVE')
    .in('league_code', PUBLIC_FOOTBALL_LEAGUES).in('market', PUBLIC_FOOTBALL_MARKETS)
    .in('confidence_tier', PUBLIC_FOOTBALL_TIERS).maybeSingle();
  if (error) throw error;
  if (!data) return privateJson({ error: 'pick_not_found' }, 404);
  const edits = { ...(stake_units !== undefined ? { stake_units } : {}), ...(odds_taken !== undefined ? { odds_taken } : {}),
    ...(notes !== undefined ? { notes } : {}) };
  const editing = Object.keys(edits).length > 0;
  const result = await db.from('salmo_member_tracked_picks').upsert({ user_id: user.id, pick_id: pickId,
    ...(editing ? { ...edits, updated_at: new Date().toISOString() } : {}) },
  { onConflict: 'user_id,pick_id', ignoreDuplicates: !editing });
  if (result.error) throw result.error;
  return privateJson({ ok: true });
});