import { NextRequest, NextResponse } from 'next/server';
import { APP_LOCALES, detectLocaleFromAcceptLanguage } from './i18n/locales';

const LOCALIZED_BARE_ROUTES = new Set(['/', '/tools', '/pricing']);

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Skip internal Next assets, APIs, sitemap/robots, and already localized paths
  if (
    pathname.startsWith('/_next') ||
    pathname.startsWith('/api') ||
    pathname.includes('.')
  ) {
    return NextResponse.next();
  }

  const firstSeg = pathname.split('/')[1]?.toLowerCase();
  if ((APP_LOCALES as readonly string[]).includes(firstSeg)) {
    return NextResponse.next();
  }

  // Redirect bare editorial entry routes (`/`, `/tools`, `/pricing`, `/leagues/*`) to best locale subpath
  if (LOCALIZED_BARE_ROUTES.has(pathname) || pathname.startsWith('/leagues/')) {
    const cookieLocale = request.cookies.get('salmo_locale')?.value;
    const targetLocale =
      cookieLocale && (APP_LOCALES as readonly string[]).includes(cookieLocale)
        ? cookieLocale
        : detectLocaleFromAcceptLanguage(request.headers.get('accept-language'));
    const url = request.nextUrl.clone();
    url.pathname = pathname === '/' ? `/${targetLocale}` : `/${targetLocale}${pathname}`;
    return NextResponse.redirect(url);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ['/', '/tools', '/pricing', '/leagues/:path*'],
};
