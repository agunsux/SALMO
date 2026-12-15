import { isPickId, memberDb, memberRequest, privateJson } from '@/lib/member/memberDashboard';

export const dynamic = 'force-dynamic';
export const DELETE = (req: Request, { params }: { params: Promise<{ pickId: string }> }) => memberRequest(async user => {
  const origin = req.headers.get('origin');
  if (origin && origin !== new URL(req.url).origin && req.headers.get('sec-fetch-site') !== 'same-origin') {
    return privateJson({ error: 'invalid_origin' }, 403);
  }
  const { pickId } = await params;
  if (!isPickId(pickId)) return privateJson({ error: 'invalid_pick' }, 400);
  const { error } = await memberDb().from('salmo_member_tracked_picks').delete().eq('user_id', user.id).eq('pick_id', pickId);
  if (error) throw error;
  return privateJson({ ok: true });
});