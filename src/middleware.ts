import { NextRequest, NextResponse } from 'next/server';
import { sessionClient } from './lib/auth/sessionClient';
import { isAdminUser } from './lib/auth/adminIdentity';
import { APP_LOCALES, detectLocaleFromAcceptLanguage } from './i18n/locales';
import { resolvePublicPageCacheHeader } from './lib/ledger/openAccess';

const LOCALIZED_BARE_ROUTES = new Set(['/', '/tools', '/pricing', '/radar']);

function applyPrivateNoStore(response: NextResponse): void {
  response.headers.set('Cache-Control', 'private, no-store');
  response.headers.set('CDN-Cache-Control', 'no-store');
  response.headers.set('Cloudflare-CDN-Cache-Control', 'no-store');
}

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Skip internal Next assets, APIs, sitemap/robots, and static files
  if (
    pathname === '/openapi.json' || pathname === '/llms.txt' || pathname.startsWith('/.well-known/') ||
    pathname.startsWith('/_next') ||
    (pathname.startsWith('/api') && pathname !== '/api/picks/upcoming') ||
    pathname.includes('.')
  ) {
    return NextResponse.next();
  }

  const firstSeg = pathname.split('/')[1]?.toLowerCase();
  if (pathname === '/radar' || /^\/fixtures\/[^/]+\/?$/i.test(pathname)) {
    const url = request.nextUrl.clone();
    url.pathname = pathname === '/radar' ? '/en/radar' : `/en${pathname}`;
    return NextResponse.redirect(url, 308);
  }
  const isAdminPath = pathname === '/admin' || pathname.startsWith('/admin/');
  const isDashboard = /^\/[^/]+\/dashboard\/?$/.test(pathname);

  function dashboardLogin() {
    const response = NextResponse.redirect(new URL(`/${firstSeg}/login?next=/${firstSeg}/dashboard`, request.url), 307);
    applyPrivateNoStore(response);
    response.headers.set('X-Robots-Tag', 'noindex, nofollow');
    return response;
  }

  if ((APP_LOCALES as readonly string[]).includes(firstSeg) || pathname === '/api/picks/upcoming' || isAdminPath) {
    const hasAuthCookie = request.cookies
      .getAll()
      .some(({ name }) => /^sb-.*-auth-token(?:\.\d+)?$/.test(name));

    let response = NextResponse.next({ request });
    if (hasAuthCookie) {
      const client = sessionClient({
        getAll: () => request.cookies.getAll(),
        setAll: (updates) => {
          for (const { name, value } of updates) request.cookies.set(name, value);
          response = NextResponse.next({ request });
          for (const { name, value, options } of updates) response.cookies.set(name, value, options);
        },
      });
      const auth = await client?.auth.getUser().catch(() => null);
      const user = auth && !auth.error ? auth.data.user : null;
      if (isDashboard && !user?.email_confirmed_at) {
        const denied = dashboardLogin();
        for (const cookie of response.cookies.getAll()) denied.cookies.set(cookie);
        return denied;
      }
      if (isAdminPath && user?.email_confirmed_at
          && !isAdminUser(user, { ADMIN_EMAILS: process.env.ADMIN_EMAILS })) {
        const denied = new NextResponse('403 — Admin Access Required', {
          status: 403,
          headers: { 'Content-Type': 'text/plain; charset=utf-8', 'X-Robots-Tag': 'noindex, nofollow' },
        });
        for (const cookie of response.cookies.getAll()) denied.cookies.set(cookie);
        applyPrivateNoStore(denied);
        return denied;
      }
      if (isAdminPath) {
        response.headers.set('X-Robots-Tag', 'noindex, nofollow');
      }
      applyPrivateNoStore(response);
    } else if (isDashboard) {
      return dashboardLogin();
    } else if (isAdminPath) {
      applyPrivateNoStore(response);
      response.headers.set('X-Robots-Tag', 'noindex, nofollow');
    } else if (pathname !== '/api/picks/upcoming') {
      const publicCacheControl = resolvePublicPageCacheHeader({
        method: request.method,
        pathname,
        hasAuthCookie: false,
      });
      if (publicCacheControl) {
        response.headers.set('Cache-Control', publicCacheControl);
        response.headers.set('CDN-Cache-Control', publicCacheControl);
        response.headers.set('Cloudflare-CDN-Cache-Control', publicCacheControl);
      } else {
        applyPrivateNoStore(response);
      }
    }
    return response;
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
    return NextResponse.redirect(url, pathname === '/' ? 308 : 307);
  }

  return NextResponse.next();
}

export const config = {
  // Explicit route allowlist: /brand/*, /icons/*, /favicon.svg,
  // /manifest.webmanifest, /sw.js and /offline never enter locale middleware.
  matcher: [
    '/',
    '/tools',
    '/pricing',
    '/radar',
    '/fixtures/:path*',
    '/admin',
    '/admin/:path*',
    '/leagues/:path*',
    '/api/picks/upcoming',
    '/:locale(en|es|pt-br|id|tr|it|de|fr|vi|th)/:path*',
  ],
};
