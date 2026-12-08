import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';
import { supabaseServer } from '@/lib/auth/supabaseServer';
import { isAdminUser, isAnalyticsExcludedUser } from '@/lib/auth/adminIdentity';
import {
  extractLocaleFromPath,
  normalizeEmailOtpType,
  resolvePublicOrigin,
  sanitizeNextPath,
} from '@/lib/auth/magicLink';
import {
  computeDailyVisitorHash,
  normalizeCountryCode,
  resolveAnalyticsSalt,
} from '@/lib/analytics/analyticsCore';
import { extractGeoAndDeviceFromHeaders } from '@/lib/pppTier';
import { recordMemberLogin } from '@/lib/onboarding/memberProfileService';

export const dynamic = 'force-dynamic';

export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams;
  const origin = resolvePublicOrigin({
    siteUrl: process.env.NEXT_PUBLIC_SITE_URL,
    forwardedHost: request.headers.get('x-forwarded-host'),
    forwardedProto: request.headers.get('x-forwarded-proto'),
    host: request.headers.get('host'),
    nodeEnv: process.env.NODE_ENV,
  });

  const rawNext = query.get('next');
  const locale = extractLocaleFromPath(rawNext, 'en');
  const safeNext = sanitizeNextPath(rawNext, locale);

  const redirect = (path: string) =>
    NextResponse.redirect(new URL(path, origin), {
      headers: {
        'Cache-Control': 'private, no-store',
        'Referrer-Policy': 'no-referrer',
      },
    });

  const failed = () => redirect(`/${locale}/login?error=link_expired`);

  const client = await supabaseServer();
  const code = query.get('code')?.trim() || null;
  const tokenHash = query.get('token_hash')?.trim() || null;
  if (!client || (!code && !tokenHash)) return failed();

  let userId: string | undefined;
  let userEmail: string | undefined;
  let emailConfirmedAt: string | undefined | null;
  let userAppMetadata: Record<string, unknown> | null | undefined;
  let authError: unknown = null;

  if (tokenHash) {
    const otpType = normalizeEmailOtpType(query.get('type'));
    const { data, error } = await client.auth.verifyOtp({
      token_hash: tokenHash,
      type: otpType,
    });
    authError = error;
    userId = data.user?.id;
    userEmail = data.user?.email?.trim().toLowerCase();
    emailConfirmedAt = data.user?.email_confirmed_at;
    userAppMetadata = data.user?.app_metadata;
  } else if (code) {
    const { data, error } = await client.auth.exchangeCodeForSession(code);
    authError = error;
    userId = data.user?.id;
    userEmail = data.user?.email?.trim().toLowerCase();
    emailConfirmedAt = data.user?.email_confirmed_at;
    userAppMetadata = data.user?.app_metadata;
  }

  if (authError || !userId || !userEmail || !emailConfirmedAt) {
    return failed();
  }

  const userIdentity = { id: userId, email: userEmail, app_metadata: userAppMetadata };
  // Never pollute member onboarding or signup conversion analytics with internal admin logins.
  if (isAdminUser(userIdentity)) {
    return redirect(safeNext);
  }

  // Always record/update member geo, PPP tier, device, last_login_at, and login_count on Magic Link callback.
  try {
    const geo = extractGeoAndDeviceFromHeaders((name) => request.headers.get(name));
    await recordMemberLogin({
      userId,
      email: userEmail,
      ...geo,
    });
  } catch {
    console.error('[auth] member profile login tracking unavailable');
  }

  const supabaseUrl = (process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL)?.trim();
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY?.trim();
  if (supabaseUrl && serviceKey) {
    try {
      const db = createClient(supabaseUrl, serviceKey, {
        auth: { persistSession: false, autoRefreshToken: false },
      });
      // Idempotent enrollment: never re-subscribe opted-out users or overwrite an existing waitlist intent.
      const result = await db
        .from('salmo_subscribers')
        .upsert(
          {
            email: userEmail,
            locale,
            intent: 'weekly_digest',
            is_active: true,
            source_path: '/auth/callback',
          },
          { onConflict: 'email', ignoreDuplicates: true }
        )
        .select('id');
      if (result.error) console.error('[auth] digest enrollment failed', result.error.code);

      // Record privacy-first signup conversion event on first-time enrollment for non-excluded accounts
      if (
        !result.error &&
        Array.isArray(result.data) &&
        result.data.length > 0 &&
        !isAnalyticsExcludedUser(userIdentity)
      ) {
        const utcDate = new Date().toISOString().slice(0, 10);
        const cfIp =
          request.headers.get('cf-connecting-ip')?.trim() ||
          request.headers.get('x-forwarded-for')?.split(',')[0]?.trim() ||
          request.headers.get('x-real-ip')?.trim() ||
          '0.0.0.0';
        const ua = request.headers.get('user-agent') || 'unknown';
        const countryCode = normalizeCountryCode({
          cfIpCountry: request.headers.get('cf-ipcountry'),
          vercelIpCountry: request.headers.get('x-vercel-ip-country'),
        });
        const visitorHash = computeDailyVisitorHash({
          ip: cfIp,
          userAgent: ua,
          utcDate,
          salt: resolveAnalyticsSalt(process.env),
        });
        await db.from('salmo_analytics_events').insert({
          event_date: utcDate,
          event_type: 'signup',
          visitor_hash: visitorHash,
          path: safeNext,
          country_code: countryCode,
          source_group: 'Direct',
          source_detail: 'magic_link',
        });
      }
    } catch {
      console.error('[auth] digest enrollment unavailable');
    }
  }

  return redirect(safeNext);
}
