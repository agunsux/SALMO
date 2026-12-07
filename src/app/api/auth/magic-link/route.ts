import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';
import { SlidingWindowRateLimiter } from '@/lib/gtm/subscribeValidation';
import { supabaseServer } from '@/lib/auth/supabaseServer';
import {
  buildDirectMagicLinkCallbackUrl,
  hasPurelymailSmtpConfig,
  resolvePublicOrigin,
  sendPurelymailMagicLink,
  validateMagicLinkRequest,
} from '@/lib/auth/magicLink';
import { isAdminUser } from '@/lib/auth/adminIdentity';
import {
  computeDailyVisitorHash,
  normalizeCountryCode,
  resolveAnalyticsSalt,
} from '@/lib/analytics/analyticsCore';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const ipRateLimiter = new SlidingWindowRateLimiter(6, 60_000);
const emailRateLimiter = new SlidingWindowRateLimiter(3, 60_000);

function resolveClientIp(request: NextRequest): string {
  const forwarded = request.headers.get('x-forwarded-for');
  if (forwarded) {
    const first = forwarded.split(',')[0]?.trim();
    if (first) return first;
  }
  return request.headers.get('x-real-ip')?.trim() || 'unknown';
}

export async function POST(request: NextRequest) {
  const ip = resolveClientIp(request);
  if (!ipRateLimiter.allow(ip)) {
    return NextResponse.json(
      { ok: false, error: 'Too many sign-in requests. Please wait a minute and try again.' },
      { status: 429, headers: { 'Cache-Control': 'no-store' } }
    );
  }

  let rawBody: unknown;
  try {
    rawBody = await request.json();
  } catch {
    return NextResponse.json(
      { ok: false, error: 'Invalid JSON request payload.' },
      { status: 400, headers: { 'Cache-Control': 'no-store' } }
    );
  }

  const parsed = validateMagicLinkRequest(rawBody);
  if (!parsed.ok) {
    return NextResponse.json(
      { ok: false, error: parsed.message },
      { status: parsed.status, headers: { 'Cache-Control': 'no-store' } }
    );
  }

  const { email, locale, next } = parsed.data;
  if (!emailRateLimiter.allow(email)) {
    return NextResponse.json(
      { ok: false, error: 'Please wait a minute before requesting another sign-in link.' },
      { status: 429, headers: { 'Cache-Control': 'no-store' } }
    );
  }

  const origin = resolvePublicOrigin({
    siteUrl: process.env.NEXT_PUBLIC_SITE_URL,
    forwardedHost: request.headers.get('x-forwarded-host'),
    forwardedProto: request.headers.get('x-forwarded-proto'),
    host: request.headers.get('host'),
    nodeEnv: process.env.NODE_ENV,
  });

  const supabaseUrl = (process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL)?.trim();
  const serviceRoleKey = process.env.SUPABASE_SERVICE_ROLE_KEY?.trim();
  const smtpConfigured = hasPurelymailSmtpConfig(process.env);

  // Primary Path: Generate hashed_token via Supabase Admin and send branded SALMO email via Purelymail SMTP
  if (supabaseUrl && serviceRoleKey && smtpConfigured) {
    try {
      const supabaseAdmin = createClient(supabaseUrl, serviceRoleKey, {
        auth: { persistSession: false, autoRefreshToken: false },
      });

      const { data, error } = await supabaseAdmin.auth.admin.generateLink({
        type: 'magiclink',
        email,
        options: {
          redirectTo: `${origin}/auth/callback?next=${encodeURIComponent(next)}`,
        },
      });

      const hashedToken = data?.properties?.hashed_token;
      const verificationType = data?.properties?.verification_type || 'magiclink';

      if (error || !hashedToken) {
        console.error('[auth/magic-link] generateLink failed:', error?.code ?? 'missing_token');
        return NextResponse.json(
          { ok: false, error: 'Unable to generate sign-in link right now. Please try again.' },
          { status: 503, headers: { 'Cache-Control': 'no-store' } }
        );
      }

      const callbackUrl = buildDirectMagicLinkCallbackUrl({
        origin,
        hashedToken,
        verificationType,
        nextPath: next,
      });

      await sendPurelymailMagicLink({
        email,
        callbackUrl,
        locale,
        env: process.env,
      });

      // Best-effort conversion funnel tracking (never fail magic link delivery if analytics insert fails)
      if (!isAdminUser({ email })) {
        try {
          const utcDate = new Date().toISOString().slice(0, 10);
          const visitorHash = computeDailyVisitorHash({
            ip,
            userAgent: request.headers.get('user-agent') || 'unknown',
            utcDate,
            salt: resolveAnalyticsSalt(process.env),
          });
          const countryCode = normalizeCountryCode({
            cfIpCountry: request.headers.get('cf-ipcountry'),
            vercelIpCountry: request.headers.get('x-vercel-ip-country'),
          });
          await supabaseAdmin.from('salmo_analytics_events').insert({
            event_date: utcDate,
            event_type: 'magic_link',
            visitor_hash: visitorHash,
            path: `/${locale}/login`,
            country_code: countryCode,
            source_group: 'Direct',
            source_detail: null,
          });
        } catch {
          // Non-fatal analytics write
        }
      }

      return NextResponse.json(
        { ok: true, delivery: 'purelymail' },
        { status: 200, headers: { 'Cache-Control': 'no-store' } }
      );
    } catch (err) {
      const code =
        typeof err === 'object' && err !== null && 'code' in err
          ? String((err as { code?: unknown }).code ?? 'smtp_error')
          : 'smtp_error';
      console.error('[auth/magic-link] purelymail delivery failed:', code);
      return NextResponse.json(
        { ok: false, error: 'Unable to send sign-in email right now. Please try again.' },
        { status: 503, headers: { 'Cache-Control': 'no-store' } }
      );
    }
  }

  // Never use Supabase's OTP sender as a production fallback.
  if (process.env.NODE_ENV === 'production') {
    return NextResponse.json(
      { ok: false, error: 'Authentication service is temporarily unavailable.' },
      { status: 503, headers: { 'Cache-Control': 'no-store' } }
    );
  }

  // Development fallback only.
  try {
    const client = await supabaseServer();
    if (!client) {
      return NextResponse.json(
        { ok: false, error: 'Authentication service is temporarily unavailable.' },
        { status: 503, headers: { 'Cache-Control': 'no-store' } }
      );
    }

    const { error } = await client.auth.signInWithOtp({
      email,
      options: {
        emailRedirectTo: `${origin}/auth/callback?next=${encodeURIComponent(next)}`,
      },
    });

    if (error) {
      console.error('[auth/magic-link] supabase fallback failed:', error.code ?? 'otp_error');
      return NextResponse.json(
        { ok: false, error: 'Unable to send sign-in link right now. Please try again.' },
        { status: 503, headers: { 'Cache-Control': 'no-store' } }
      );
    }

    return NextResponse.json(
      { ok: true, delivery: 'supabase_fallback' },
      { status: 200, headers: { 'Cache-Control': 'no-store' } }
    );
  } catch {
    console.error('[auth/magic-link] fallback delivery unavailable');
    return NextResponse.json(
      { ok: false, error: 'Unable to send sign-in link right now. Please try again.' },
      { status: 503, headers: { 'Cache-Control': 'no-store' } }
    );
  }
}
