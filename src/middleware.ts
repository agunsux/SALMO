import { NextRequest, NextResponse } from 'next/server';
import { sessionClient } from './lib/auth/sessionClient';
import { APP_LOCALES, detectLocaleFromAcceptLanguage } from './i18n/locales';

const LOCALIZED_BARE_ROUTES = new Set(['/', '/tools', '/pricing']);
const PRIVATE_CACHE = 'private, no-store, max-age=0';

function privateResponse(response: NextResponse) {
  response.headers.set('Cache-Control', PRIVATE_CACHE);
  response.headers.append('Vary', 'Cookie');
  return response;
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Skip internal Next assets, APIs, sitemap/robots, and already localized paths
  if (
    pathname.startsWith('/_next') ||
    (pathname.startsWith('/api') && pathname !== '/api/picks/upcoming') ||
    pathname.includes('.')
  ) {
    return privateResponse(NextResponse.next());
  }

  const firstSeg = pathname.split('/')[1]?.toLowerCase();
  if ((APP_LOCALES as readonly string[]).includes(firstSeg) || pathname === '/api/picks/upcoming') {
    let response = NextResponse.next({ request });
    if (request.cookies.getAll().some(({ name }) => /^sb-.*-auth-token(?:\.\d+)?$/.test(name))) {
      const client = sessionClient({
        getAll: () => request.cookies.getAll(),
        setAll: (updates) => {
          for (const { name, value } of updates) request.cookies.set(name, value);
          response = NextResponse.next({ request });
          for (const { name, value, options } of updates) response.cookies.set(name, value, options);
        },
      });
      await client?.auth.getUser().catch(() => null);
    }
    return privateResponse(response);
  }

  // Redirect bare editorial entry routes (`/`, `/tools`, `/pricing`, `/leagues/*`) to best locale subpath
  if (LOCALIZED_BARE_ROUTES.has(pathname) || pathname.startsWith('/leagues/')) {
    const cookieLocale = request.cookies.get('salmo_locale')?.value;
    const targetLocale = pathname === '/' ? 'en' : (
      cookieLocale && (APP_LOCALES as readonly string[]).includes(cookieLocale)
        ? cookieLocale
        : detectLocaleFromAcceptLanguage(request.headers.get('accept-language')));
    const url = request.nextUrl.clone();
    url.pathname = pathname === '/' ? `/${targetLocale}` : `/${targetLocale}${pathname}`;
    return privateResponse(NextResponse.redirect(url));
  }

  return privateResponse(NextResponse.next());
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|assets/|images/|fonts/|favicon\\.ico|robots\\.txt|sitemap\\.xml|.*\\.(?:svg|png|jpg|jpeg|webp|woff2|css|js)$).*)'],
};
