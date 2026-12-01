import { NextRequest, NextResponse } from 'next/server';
import { isAppLocale } from '@/i18n/locales';
import { supabaseServer } from '@/lib/auth/supabaseServer';

export async function POST(request: NextRequest) {
  if (request.headers.get('origin') !== request.nextUrl.origin) return new Response(null, { status: 403 });
  const input = request.nextUrl.searchParams.get('locale') ?? '';
  const locale = isAppLocale(input) ? input : 'en';
  const client = await supabaseServer();
  const result = await client?.auth.signOut({ scope: 'local' });
  if (result?.error && result.error.name !== 'AuthSessionMissingError') {
    return new Response('Unable to sign out. Please try again.', { status: 503 });
  }
  return NextResponse.redirect(new URL(`/${locale}/picks`, request.url), {
    status: 303, headers: { 'Cache-Control': 'private, no-store' },
  });
}
