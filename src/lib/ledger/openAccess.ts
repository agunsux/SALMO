/**
 * Controls SALMO's public free-access mode (zero login wall for active prematch picks)
 * and safe CDN/edge caching headers for anonymous read traffic (Reddit spikes / Cloudflare).
 *
 * When `PUBLIC_OPEN_ACCESS=true` (or `NEXT_PUBLIC_PUBLIC_OPEN_ACCESS=true`),
 * 100% of active prematch picks, execution bookmaker lines, and match proof pages
 * are openly visible to anonymous visitors while preserving Magic Link auth for future use.
 */
export const PUBLIC_READ_CACHE_CONTROL = 'public, s-maxage=60, stale-while-revalidate=300';
export const FAIR_PRICE_RADAR_CACHE_CONTROL = 'public, s-maxage=120, stale-while-revalidate=300';

export function isPublicOpenAccess(
  env: Record<string, string | undefined> = process.env
): boolean {
  return (
    env.PUBLIC_OPEN_ACCESS?.trim().toLowerCase() === 'true' ||
    env.NEXT_PUBLIC_PUBLIC_OPEN_ACCESS?.trim().toLowerCase() === 'true'
  );
}

const ALWAYS_PUBLIC_PAGE_RE =
  /^\/(en|es|pt-br|id|tr|it|de|fr|vi|th)\/(ledger|tennis(\/ledger)?|blog(\/[^/]+)?|guides(\/[^/]+)?|glossary|tools|disclaimer|pricing|radar|fixtures\/[^/]+|acceptable-use|terms|privacy|quickstart|changelog|status|coverage|compare|calculators(\/(clv|no-vig|kelly))?)\/?$/i;

const OPEN_ACCESS_CACHEABLE_PAGE_RE =
  /^\/(en|es|pt-br|id|tr|it|de|fr|vi|th)(\/(picks|leagues\/[^/]+|match\/[^/]+))?\/?$/i;

export function isPublicCacheablePagePath(pathname: string): boolean {
  return ALWAYS_PUBLIC_PAGE_RE.test(pathname) || OPEN_ACCESS_CACHEABLE_PAGE_RE.test(pathname);
}

export function resolvePublicPageCacheHeader({
  method,
  pathname,
  hasAuthCookie,
  env = process.env,
}: {
  method: string;
  pathname: string;
  hasAuthCookie: boolean;
  env?: Record<string, string | undefined>;
}): string | null {
  const upperMethod = method.toUpperCase();
  if (upperMethod !== 'GET' && upperMethod !== 'HEAD') return null;
  if (hasAuthCookie) return null;

  if (/^\/(en|es|pt-br|id|tr|it|de|fr|vi|th)\/api-docs\/?$/i.test(pathname)) {
    return 'public, s-maxage=300, stale-while-revalidate=600';
  }

  if (/^\/(en|es|pt-br|id|tr|it|de|fr|vi|th)\/(radar|fixtures\/[^/]+)\/?$/i.test(pathname)) {
    return FAIR_PRICE_RADAR_CACHE_CONTROL;
  }

  if (ALWAYS_PUBLIC_PAGE_RE.test(pathname)) {
    return PUBLIC_READ_CACHE_CONTROL;
  }
  if (OPEN_ACCESS_CACHEABLE_PAGE_RE.test(pathname) && isPublicOpenAccess(env)) {
    return PUBLIC_READ_CACHE_CONTROL;
  }
  return null;
}
