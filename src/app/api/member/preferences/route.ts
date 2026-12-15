import { decimal, loadProfile, memberBody, memberDb, memberRequest, privateJson } from '@/lib/member/memberDashboard';
import { PUBLIC_FOOTBALL_LEAGUES } from '@/lib/member/trackerMath';

export const dynamic = 'force-dynamic';
export const PATCH = (req: Request) => memberRequest(async user => {
  const body = await memberBody(req);
  if (!body) return privateJson({ error: 'invalid_preferences' }, 400);
  const { preferred_leagues, default_bankroll, default_unit_size } = body;
  const fields: Record<string, unknown> = {};
  if (preferred_leagues !== undefined) {
    if (!Array.isArray(preferred_leagues) || preferred_leagues.length > PUBLIC_FOOTBALL_LEAGUES.length
      || new Set(preferred_leagues).size !== preferred_leagues.length
      || !preferred_leagues.every(value => (PUBLIC_FOOTBALL_LEAGUES as readonly string[]).includes(value))) {
      return privateJson({ error: 'invalid_leagues' }, 400);
    }
    fields.preferred_leagues = preferred_leagues;
  }
  if (default_bankroll !== undefined) {
    if (!decimal(default_bankroll, 0.01, 9999999999.99, 2)) return privateJson({ error: 'invalid_bankroll' }, 400);
    fields.default_bankroll = default_bankroll;
  }
  if (default_unit_size !== undefined) {
    if (!decimal(default_unit_size, 0.01, 99999999.99, 2)) return privateJson({ error: 'invalid_unit' }, 400);
    fields.default_unit_size = default_unit_size;
  }
  if (!Object.keys(fields).length) return privateJson({ error: 'invalid_preferences' }, 400);
  await loadProfile(user);
  const { error } = await memberDb().from('salmo_member_profiles').update(fields).eq('user_id', user.id);
  if (error) throw error;
  return privateJson({ ok: true });
});