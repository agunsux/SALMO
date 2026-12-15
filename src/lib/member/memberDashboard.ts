import { createClient } from '@supabase/supabase-js';
import { cache } from 'react';
import type { User } from '@supabase/supabase-js';
import { currentMember } from '@/lib/auth/supabaseServer';
import { personalPnl, trackerStats, PUBLIC_FOOTBALL_LEAGUES, PUBLIC_FOOTBALL_MARKETS, PUBLIC_FOOTBALL_TIERS } from './trackerMath';

export function memberDb() {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) throw new Error('Service client unavailable');
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false },
    global: { fetch: (input, init) => fetch(input, { ...init, cache: 'no-store' }) } });
}

const PROFILE = 'member_code,signup_at,preferred_leagues,default_bankroll,default_unit_size';
const PICK = 'league_code,home_team,away_team,kickoff_utc,market,line,selection,best_odds,settlement_status,settled_at,closing_sharp_prob,clv_pct';

export const loadProfile = cache(async (user: User) => {
  const profiles = memberDb().from('salmo_member_profiles');
  const lookup = () => profiles.select(PROFILE).eq('user_id', user.id).maybeSingle();
  let { data, error } = await lookup();
  if (!data && !error) {
    const created = await profiles.upsert({ user_id: user.id, email: user.email?.trim().toLowerCase() }, { onConflict: 'user_id', ignoreDuplicates: true });
    if (created.error) throw created.error;
    ({ data, error } = await lookup());
  }
  if (error || !data) throw new Error('Member profile unavailable');
  return data;
});

export async function loadDashboard(user: User) {
  const profile = await loadProfile(user);
  const db = memberDb();
  const tracked = [];
  for (let offset = 0; ; offset += 250) {
    const { data, error } = await db.from('salmo_member_tracked_picks')
      .select(`pick_id,stake_units,odds_taken,notes,pick:salmo_picks_ledger!inner(${PICK})`)
      .eq('user_id', user.id).eq('pick.is_published', true)
      .or('status.is.null,status.eq.ACTIVE', { referencedTable: 'pick' })
      .in('pick.league_code', PUBLIC_FOOTBALL_LEAGUES).in('pick.market', PUBLIC_FOOTBALL_MARKETS)
      .in('pick.confidence_tier', PUBLIC_FOOTBALL_TIERS)
      .order('created_at', { ascending: false }).order('pick_id').range(offset, offset + 249);
    if (error) throw error;
    for (const { pick_id, stake_units, odds_taken, notes, pick } of data) {
      // PostgREST relationship is many-to-one; untyped SDKs can infer an array.
      const row = Array.isArray(pick) ? pick[0] : pick;
      if (!row) continue;
      const odds = Number(odds_taken ?? row.best_odds);
      const { closing_sharp_prob, clv_pct, ...fields } = row;
      tracked.push({ ...fields, pick_id, notes: notes as string | null, stake_units: Number(stake_units),
        odds_taken: odds_taken == null ? null : Number(odds_taken),
        pnl_units: personalPnl(row.settlement_status, odds, Number(stake_units)),
        clv_pct: closing_sharp_prob != null ? (Number(closing_sharp_prob) * odds - 1) * 100
          : odds_taken == null && clv_pct != null ? Number(clv_pct) : null });
    }
    if (data.length < 250) break;
  }
  return { ...profile, tracked_picks: tracked, stats: trackerStats(tracked) };
}

const UUID = /^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i;
export const isPickId = (value: unknown): value is string => typeof value === 'string' && UUID.test(value);
export const privateJson = (body: unknown, status = 200) => Response.json(body, { status, headers: {
  'Cache-Control': 'private, no-store', 'CDN-Cache-Control': 'no-store', 'Cloudflare-CDN-Cache-Control': 'no-store',
} });

export async function memberRequest(fn: (user: User) => Promise<Response>) {
  const user = await currentMember();
  if (!user) return privateJson({ error: 'unauthorized' }, 401);
  try { return await fn(user); }
  catch { return privateJson({ error: 'unavailable' }, 503); }
}

export async function memberBody(req: Request): Promise<Record<string, unknown> | null> {
  if (req.headers.get('content-type')?.split(';')[0].trim() !== 'application/json') return null;
  const value = await req.json().catch(() => null);
  return value && typeof value === 'object' && !Array.isArray(value) ? value : null;
}

export function decimal(value: unknown, min: number, max: number, digits: number): value is number {
  return typeof value === 'number' && value >= min && value <= max && Number(value.toFixed(digits)) === value;
}