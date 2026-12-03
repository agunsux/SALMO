import { NextRequest, NextResponse } from 'next/server';
import { isAppLocale } from '@/i18n/locales';
import { supabaseServer } from '@/lib/auth/supabaseServer';
import { resolvePublicOrigin } from '@/lib/auth/magicLink';

export const dynamic = 'force-dynamic';

export async function POST(request: NextRequest) {
  const publicOrigin = resolvePublicOrigin({
    siteUrl: process.env.NEXT_PUBLIC_SITE_URL,
    forwardedHost: request.headers.get('x-forwarded-host'),
    forwardedProto: request.headers.get('x-forwarded-proto'),
    host: request.headers.get('host'),
    nodeEnv: process.env.NODE_ENV,
  });

  const reqOrigin = request.headers.get('origin');
  const privateHeaders = {
    'Cache-Control': 'private, no-store, max-age=0',
    Vary: 'Cookie',
  };
  if (reqOrigin !== request.nextUrl.origin && reqOrigin !== publicOrigin) {
    return new Response(null, { status: 403, headers: privateHeaders });
  }

  const input = request.nextUrl.searchParams.get('locale') ?? '';
  const locale = isAppLocale(input) ? input : 'en';
  const client = await supabaseServer();
  const result = await client?.auth.signOut({ scope: 'local' });
  if (result?.error && result.error.name !== 'AuthSessionMissingError') {
    return new Response('Unable to sign out. Please try again.', {
      status: 503,
      headers: privateHeaders,
    });
  }

  return NextResponse.redirect(new URL(`/${locale}/picks`, publicOrigin), {
    status: 303,
    headers: privateHeaders,
  });
}
