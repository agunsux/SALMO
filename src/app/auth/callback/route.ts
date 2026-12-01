import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';
import { isAppLocale } from '@/i18n/locales';
import { supabaseServer } from '@/lib/auth/supabaseServer';

export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams;
  const match = /^\/([a-z-]+)\/picks$/.exec(query.get('next') ?? '');
  const locale = match && isAppLocale(match[1]) ? match[1] : 'en';
  const redirect = (path: string) => NextResponse.redirect(new URL(path, request.url), {
    headers: { 'Cache-Control': 'private, no-store', 'Referrer-Policy': 'no-referrer' },
  });
  const failed = () => redirect(`/${locale}/login?error=link`);
  const client = await supabaseServer();
  const code = query.get('code');
  const tokenHash = query.get('token_hash');
  if (!client || (!code && !tokenHash)) return failed();
  const { data, error } = code ? await client.auth.exchangeCodeForSession(code)
    : await client.auth.verifyOtp({ token_hash: tokenHash!, type: 'email' });
  const email = data.user?.email?.trim().toLowerCase();
  if (error || !email || !data.user?.email_confirmed_at) return failed();
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (url && key) {
    try {
      const db = createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
      // Do not re-subscribe opted-out users or overwrite an existing waitlist intent.
      const result = await db.from('salmo_subscribers').upsert({
        email, locale, intent: 'weekly_digest', is_active: true, source_path: '/auth/callback',
      }, { onConflict: 'email', ignoreDuplicates: true });
      if (result.error) console.error('[auth] digest enrollment failed', result.error.code);
    } catch { console.error('[auth] digest enrollment unavailable'); }
  }
  return redirect(`/${locale}/picks`);
}
