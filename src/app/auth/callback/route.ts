import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';
import { supabaseServer } from '@/lib/auth/supabaseServer';
import {
  extractLocaleFromPath,
  normalizeEmailOtpType,
  resolvePublicOrigin,
  sanitizeNextPath,
} from '@/lib/auth/magicLink';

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
        'Cache-Control': 'private, no-store, max-age=0',
        Vary: 'Cookie',
        'Referrer-Policy': 'no-referrer',
      },
    });

  const failed = () => redirect(`/${locale}/login?error=link_expired`);

  const client = await supabaseServer();
  const code = query.get('code')?.trim() || null;
  const tokenHash = query.get('token_hash')?.trim() || null;
  if (!client || (!code && !tokenHash)) return failed();

  let userEmail: string | undefined;
  let emailConfirmedAt: string | undefined | null;
  let authError: unknown = null;

  if (tokenHash) {
    const otpType = normalizeEmailOtpType(query.get('type'));
    const { data, error } = await client.auth.verifyOtp({
      token_hash: tokenHash,
      type: otpType,
    });
    authError = error;
    userEmail = data.user?.email?.trim().toLowerCase();
    emailConfirmedAt = data.user?.email_confirmed_at;
  } else if (code) {
    const { data, error } = await client.auth.exchangeCodeForSession(code);
    authError = error;
    userEmail = data.user?.email?.trim().toLowerCase();
    emailConfirmedAt = data.user?.email_confirmed_at;
  }

  if (authError || !userEmail || !emailConfirmedAt) {
    return failed();
  }

  const supabaseUrl = (process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL)?.trim();
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY?.trim();
  if (supabaseUrl && serviceKey) {
    try {
      const db = createClient(supabaseUrl, serviceKey, {
        auth: { persistSession: false, autoRefreshToken: false },
      });
      // Idempotent enrollment: never re-subscribe opted-out users or overwrite an existing waitlist intent.
      const result = await db.from('salmo_subscribers').upsert(
        {
          email: userEmail,
          locale,
          intent: 'weekly_digest',
          is_active: true,
          source_path: '/auth/callback',
        },
        { onConflict: 'email', ignoreDuplicates: true }
      );
      if (result.error) console.error('[auth] digest enrollment failed', result.error.code);
    } catch {
      console.error('[auth] digest enrollment unavailable');
    }
  }

  return redirect(safeNext);
}
