import { createClient } from '@supabase/supabase-js';
import { Pool } from 'pg';
import { resolvePppTier, type DeviceType, type PppTier } from '@/lib/pppTier';
import type { OnboardingAnswers } from './onboardingConfig';

export interface MemberProfileRow {
  user_id: string;
  email: string;
  country_code: string;
  city: string | null;
  ppp_tier: PppTier;
  device_type: DeviceType;
  discovery_source: string | null;
  favorite_market: string | null;
  experience_level: string | null;
  primary_goal: string | null;
  willingness_to_pay: string | null;
  login_count: number;
  last_login_at: string;
  onboarding_completed_at: string | null;
  onboarding_skipped: boolean;
  created_at: string;
  updated_at: string;
}

export interface MemberGeoContext {
  userId: string;
  email: string;
  countryCode: string;
  city: string | null;
  pppTier: PppTier;
  deviceType: DeviceType;
}

let memberPool: Pool | null = null;

function getMemberPool(): Pool | null {
  const rawUrl = process.env.SUPABASE_DB_URL?.trim();
  if (!rawUrl) return null;
  if (memberPool) return memberPool;
  try {
    const parsed = new URL(rawUrl);
    parsed.searchParams.delete('sslmode');
    memberPool = new Pool({
      connectionString: parsed.toString(),
      ssl: { rejectUnauthorized: false },
      max: 2,
      idleTimeoutMillis: 15_000,
      connectionTimeoutMillis: 5_000,
    });
    return memberPool;
  } catch {
    return null;
  }
}

function getServiceClient() {
  const url = (process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL)?.trim();
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY?.trim();
  if (!url || !serviceKey) return null;
  return createClient(url, serviceKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}

function normalizeRow(raw: Record<string, unknown>): MemberProfileRow {
  const rawTier = Number(raw.ppp_tier);
  const pppTier: PppTier =
    rawTier === 1 || rawTier === 2 || rawTier === 3 || rawTier === 4
      ? rawTier
      : resolvePppTier(typeof raw.country_code === 'string' ? raw.country_code : 'UNKNOWN');

  const rawDevice = String(raw.device_type || 'desktop').toLowerCase();
  const deviceType: DeviceType =
    rawDevice === 'mobile' || rawDevice === 'tablet' ? rawDevice : 'desktop';

  return {
    user_id: String(raw.user_id),
    email: String(raw.email || '').trim().toLowerCase(),
    country_code: String(raw.country_code || 'UNKNOWN').trim().toUpperCase(),
    city: typeof raw.city === 'string' && raw.city.trim() ? raw.city.trim() : null,
    ppp_tier: pppTier,
    device_type: deviceType,
    discovery_source: typeof raw.discovery_source === 'string' ? raw.discovery_source : null,
    favorite_market: typeof raw.favorite_market === 'string' ? raw.favorite_market : null,
    experience_level: typeof raw.experience_level === 'string' ? raw.experience_level : null,
    primary_goal: typeof raw.primary_goal === 'string' ? raw.primary_goal : null,
    willingness_to_pay: typeof raw.willingness_to_pay === 'string' ? raw.willingness_to_pay : null,
    login_count: Math.max(1, Number(raw.login_count) || 1),
    last_login_at:
      raw.last_login_at instanceof Date
        ? raw.last_login_at.toISOString()
        : String(raw.last_login_at || new Date().toISOString()),
    onboarding_completed_at:
      raw.onboarding_completed_at instanceof Date
        ? raw.onboarding_completed_at.toISOString()
        : typeof raw.onboarding_completed_at === 'string'
          ? raw.onboarding_completed_at
          : null,
    onboarding_skipped: Boolean(raw.onboarding_skipped),
    created_at:
      raw.created_at instanceof Date
        ? raw.created_at.toISOString()
        : String(raw.created_at || new Date().toISOString()),
    updated_at:
      raw.updated_at instanceof Date
        ? raw.updated_at.toISOString()
        : String(raw.updated_at || new Date().toISOString()),
  };
}

/**
 * Called during `/auth/callback` whenever a user completes Magic Link authentication.
 * Upserts geo/device/PPP metadata, refreshes `last_login_at`, and atomically increments `login_count`.
 * Never overwrites existing onboarding completion or skip flags.
 */
export async function recordMemberLogin(ctx: MemberGeoContext): Promise<MemberProfileRow | null> {
  const email = ctx.email.trim().toLowerCase();
  const pool = getMemberPool();
  if (pool) {
    try {
      const res = await pool.query(
        `INSERT INTO public.salmo_member_profiles (
           user_id, email, country_code, city, ppp_tier, device_type, login_count, last_login_at
         ) VALUES ($1, $2, $3, $4, $5, $6, 1, NOW())
         ON CONFLICT (user_id) DO UPDATE SET
           email = EXCLUDED.email,
           country_code = CASE
             WHEN EXCLUDED.country_code <> 'UNKNOWN' THEN EXCLUDED.country_code
             ELSE public.salmo_member_profiles.country_code
           END,
           city = COALESCE(EXCLUDED.city, public.salmo_member_profiles.city),
           ppp_tier = CASE
             WHEN EXCLUDED.country_code <> 'UNKNOWN' THEN EXCLUDED.ppp_tier
             ELSE public.salmo_member_profiles.ppp_tier
           END,
           device_type = EXCLUDED.device_type,
           login_count = public.salmo_member_profiles.login_count + 1,
           last_login_at = NOW(),
           updated_at = NOW()
         RETURNING *`,
        [ctx.userId, email, ctx.countryCode, ctx.city, ctx.pppTier, ctx.deviceType]
      );
      return res.rows[0] ? normalizeRow(res.rows[0]) : null;
    } catch (err) {
      console.error('[memberProfile] recordMemberLogin pg failed:', err instanceof Error ? err.message : 'unknown');
    }
  }

  const db = getServiceClient();
  if (!db) return null;

  const { data: existing } = await db
    .from('salmo_member_profiles')
    .select('*')
    .eq('user_id', ctx.userId)
    .maybeSingle();

  const nowIso = new Date().toISOString();
  if (existing) {
    const useNewGeo = ctx.countryCode !== 'UNKNOWN';
    const { data: updated } = await db
      .from('salmo_member_profiles')
      .update({
        email,
        country_code: useNewGeo ? ctx.countryCode : existing.country_code,
        city: ctx.city ?? existing.city,
        ppp_tier: useNewGeo ? ctx.pppTier : existing.ppp_tier,
        device_type: ctx.deviceType,
        login_count: (Number(existing.login_count) || 1) + 1,
        last_login_at: nowIso,
        updated_at: nowIso,
      })
      .eq('user_id', ctx.userId)
      .select('*')
      .single();
    return updated ? normalizeRow(updated as Record<string, unknown>) : null;
  }

  const { data: inserted } = await db
    .from('salmo_member_profiles')
    .insert({
      user_id: ctx.userId,
      email,
      country_code: ctx.countryCode,
      city: ctx.city,
      ppp_tier: ctx.pppTier,
      device_type: ctx.deviceType,
      login_count: 1,
      last_login_at: nowIso,
    })
    .select('*')
    .single();
  return inserted ? normalizeRow(inserted as Record<string, unknown>) : null;
}

/**
 * Ensures a profile exists for an authenticated member (e.g. sessions created before migration)
 * without incrementing `login_count` on normal page visits.
 */
export async function ensureMemberProfile(ctx: MemberGeoContext): Promise<MemberProfileRow | null> {
  const email = ctx.email.trim().toLowerCase();
  const pool = getMemberPool();
  if (pool) {
    try {
      const res = await pool.query(
        `INSERT INTO public.salmo_member_profiles (
           user_id, email, country_code, city, ppp_tier, device_type, login_count, last_login_at
         ) VALUES ($1, $2, $3, $4, $5, $6, 1, NOW())
         ON CONFLICT (user_id) DO UPDATE SET
           email = EXCLUDED.email,
           country_code = CASE
             WHEN public.salmo_member_profiles.country_code = 'UNKNOWN' AND EXCLUDED.country_code <> 'UNKNOWN'
               THEN EXCLUDED.country_code
             ELSE public.salmo_member_profiles.country_code
           END,
           city = COALESCE(public.salmo_member_profiles.city, EXCLUDED.city),
           ppp_tier = CASE
             WHEN public.salmo_member_profiles.country_code = 'UNKNOWN' AND EXCLUDED.country_code <> 'UNKNOWN'
               THEN EXCLUDED.ppp_tier
             ELSE public.salmo_member_profiles.ppp_tier
           END,
           updated_at = NOW()
         RETURNING *`,
        [ctx.userId, email, ctx.countryCode, ctx.city, ctx.pppTier, ctx.deviceType]
      );
      return res.rows[0] ? normalizeRow(res.rows[0]) : null;
    } catch (err) {
      console.error('[memberProfile] ensureMemberProfile pg failed:', err instanceof Error ? err.message : 'unknown');
    }
  }

  const db = getServiceClient();
  if (!db) return null;

  const { data: existing } = await db
    .from('salmo_member_profiles')
    .select('*')
    .eq('user_id', ctx.userId)
    .maybeSingle();

  if (existing) {
    if (existing.country_code === 'UNKNOWN' && ctx.countryCode !== 'UNKNOWN') {
      const { data: refreshed } = await db
        .from('salmo_member_profiles')
        .update({
          country_code: ctx.countryCode,
          city: existing.city ?? ctx.city,
          ppp_tier: ctx.pppTier,
          updated_at: new Date().toISOString(),
        })
        .eq('user_id', ctx.userId)
        .select('*')
        .single();
      if (refreshed) return normalizeRow(refreshed as Record<string, unknown>);
    }
    return normalizeRow(existing as Record<string, unknown>);
  }

  const nowIso = new Date().toISOString();
  const { data: inserted } = await db
    .from('salmo_member_profiles')
    .insert({
      user_id: ctx.userId,
      email,
      country_code: ctx.countryCode,
      city: ctx.city,
      ppp_tier: ctx.pppTier,
      device_type: ctx.deviceType,
      login_count: 1,
      last_login_at: nowIso,
    })
    .select('*')
    .single();
  return inserted ? normalizeRow(inserted as Record<string, unknown>) : null;
}

export async function saveMemberOnboardingAnswers(
  ctx: MemberGeoContext,
  answers: OnboardingAnswers
): Promise<MemberProfileRow | null> {
  const email = ctx.email.trim().toLowerCase();
  const pool = getMemberPool();
  if (pool) {
    try {
      const res = await pool.query(
        `INSERT INTO public.salmo_member_profiles (
           user_id, email, country_code, city, ppp_tier, device_type,
           discovery_source, favorite_market, experience_level, primary_goal, willingness_to_pay,
           onboarding_completed_at, onboarding_skipped, login_count, last_login_at
         ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, NOW(), false, 1, NOW())
         ON CONFLICT (user_id) DO UPDATE SET
           email = EXCLUDED.email,
           discovery_source = EXCLUDED.discovery_source,
           favorite_market = EXCLUDED.favorite_market,
           experience_level = EXCLUDED.experience_level,
           primary_goal = EXCLUDED.primary_goal,
           willingness_to_pay = EXCLUDED.willingness_to_pay,
           onboarding_completed_at = COALESCE(public.salmo_member_profiles.onboarding_completed_at, NOW()),
           onboarding_skipped = false,
           updated_at = NOW()
         RETURNING *`,
        [
          ctx.userId,
          email,
          ctx.countryCode,
          ctx.city,
          ctx.pppTier,
          ctx.deviceType,
          answers.discovery_source,
          answers.favorite_market,
          answers.experience_level,
          answers.primary_goal,
          answers.willingness_to_pay,
        ]
      );
      return res.rows[0] ? normalizeRow(res.rows[0]) : null;
    } catch (err) {
      console.error('[memberProfile] saveAnswers pg failed:', err instanceof Error ? err.message : 'unknown');
    }
  }

  const db = getServiceClient();
  if (!db) return null;
  const nowIso = new Date().toISOString();
  const { data } = await db
    .from('salmo_member_profiles')
    .upsert(
      {
        user_id: ctx.userId,
        email,
        country_code: ctx.countryCode,
        city: ctx.city,
        ppp_tier: ctx.pppTier,
        device_type: ctx.deviceType,
        discovery_source: answers.discovery_source,
        favorite_market: answers.favorite_market,
        experience_level: answers.experience_level,
        primary_goal: answers.primary_goal,
        willingness_to_pay: answers.willingness_to_pay,
        onboarding_completed_at: nowIso,
        onboarding_skipped: false,
        updated_at: nowIso,
      },
      { onConflict: 'user_id' }
    )
    .select('*')
    .single();
  return data ? normalizeRow(data as Record<string, unknown>) : null;
}

export async function markMemberOnboardingSkipped(
  ctx: MemberGeoContext
): Promise<MemberProfileRow | null> {
  const email = ctx.email.trim().toLowerCase();
  const pool = getMemberPool();
  if (pool) {
    try {
      const res = await pool.query(
        `INSERT INTO public.salmo_member_profiles (
           user_id, email, country_code, city, ppp_tier, device_type,
           onboarding_skipped, login_count, last_login_at
         ) VALUES ($1, $2, $3, $4, $5, $6, true, 1, NOW())
         ON CONFLICT (user_id) DO UPDATE SET
           email = EXCLUDED.email,
           onboarding_skipped = CASE
             WHEN public.salmo_member_profiles.onboarding_completed_at IS NULL THEN true
             ELSE public.salmo_member_profiles.onboarding_skipped
           END,
           updated_at = NOW()
         RETURNING *`,
        [ctx.userId, email, ctx.countryCode, ctx.city, ctx.pppTier, ctx.deviceType]
      );
      return res.rows[0] ? normalizeRow(res.rows[0]) : null;
    } catch (err) {
      console.error('[memberProfile] markSkipped pg failed:', err instanceof Error ? err.message : 'unknown');
    }
  }

  const db = getServiceClient();
  if (!db) return null;
  const nowIso = new Date().toISOString();
  const { data } = await db
    .from('salmo_member_profiles')
    .upsert(
      {
        user_id: ctx.userId,
        email,
        country_code: ctx.countryCode,
        city: ctx.city,
        ppp_tier: ctx.pppTier,
        device_type: ctx.deviceType,
        onboarding_skipped: true,
        updated_at: nowIso,
      },
      { onConflict: 'user_id' }
    )
    .select('*')
    .single();
  return data ? normalizeRow(data as Record<string, unknown>) : null;
}

export async function listAllMemberProfiles(): Promise<MemberProfileRow[]> {
  const pool = getMemberPool();
  if (pool) {
    try {
      const res = await pool.query(
        `SELECT * FROM public.salmo_member_profiles ORDER BY last_login_at DESC, created_at DESC LIMIT 5000`
      );
      return res.rows.map((r) => normalizeRow(r as Record<string, unknown>));
    } catch (err) {
      console.error('[memberProfile] listAll pg failed:', err instanceof Error ? err.message : 'unknown');
    }
  }

  const db = getServiceClient();
  if (!db) return [];
  const { data } = await db
    .from('salmo_member_profiles')
    .select('*')
    .order('last_login_at', { ascending: false })
    .limit(5000);
  return (data ?? []).map((r) => normalizeRow(r as Record<string, unknown>));
}
