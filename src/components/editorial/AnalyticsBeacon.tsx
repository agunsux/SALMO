'use client';

import { Suspense, useEffect } from 'react';
import { usePathname, useSearchParams } from 'next/navigation';
import {
  classifyTrafficSource, hasExplicitUtm, PAGEVIEW_UTM_KEYS, readAttributionCookie,
  readPageviewUtm, serializeAttributionCookie,
} from '@/lib/analytics/trafficAttribution';

// Preserve document-level state even when a client layout remounts during navigation.
let lastPage: string | null = null;

/**
 * Lightweight, privacy-first client analytics beacon.
 * Uses `navigator.sendBeacon` to POST `/api/analytics/collect` (`Cache-Control: no-store`),
 * preserving Cloudflare `CF-IPCountry` and original `document.referrer` / UTM parameters
 * even when the HTML page itself is served from Cloudflare Edge Cache.
 */
export function AnalyticsBeacon({ isAdmin = false }: { isAdmin?: boolean }) {
  return <Suspense fallback={null}><PageviewBeacon isAdmin={isAdmin} /></Suspense>;
}

function PageviewBeacon({ isAdmin }: { isAdmin: boolean }) {
  const pathname = usePathname();
  const search = useSearchParams()?.toString() ?? '';

  useEffect(() => {
    if (!pathname || typeof window === 'undefined') return;
    const dedupeKey = `${pathname}?${search}`;
    if (lastPage === dedupeKey) return;
    const referrer = lastPage === null ? document.referrer : '';
    lastPage = dedupeKey;
    if (isAdmin) return;
    if (pathname.startsWith('/admin') || pathname.startsWith('/api') || pathname.startsWith('/auth')) {
      return;
    }

    const params = new URLSearchParams(search);
    const smokeMarkers = [...PAGEVIEW_UTM_KEYS, 'source_detail'].map((key) => params.get(key));
    if (smokeMarkers.some((val) => typeof val === 'string' && val.toLowerCase().includes('rollout_smoke'))) {
      return;
    }

    const payload = JSON.stringify({
      path: pathname,
      referrer: referrer.slice(0, 512),
      ...Object.fromEntries(PAGEVIEW_UTM_KEYS.map((key) => [key, params.get(key)?.slice(0, 100)])),
    });

    const utm = readPageviewUtm((key) => params.get(key));
    const traffic = classifyTrafficSource({ ...utm, referrer, siteHostname: window.location.hostname });
    try {
      if (traffic.sourceGroup !== 'Direct' && (hasExplicitUtm(utm) || !readAttributionCookie(document.cookie))) {
        document.cookie = serializeAttributionCookie(traffic, window.location.protocol === 'https:');
      }
    } catch {
      // Tracking still works when the browser blocks cookies.
    }

    try {
      if (typeof navigator !== 'undefined' && typeof navigator.sendBeacon === 'function') {
        const blob = new Blob([payload], { type: 'application/json' });
        const queued = navigator.sendBeacon('/api/analytics/collect', blob);
        if (queued) return;
      }
      fetch('/api/analytics/collect', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: payload,
        keepalive: true,
        credentials: 'same-origin',
      }).catch(() => {});
    } catch {
      // Never block or disturb user navigation
    }
  }, [pathname, search, isAdmin]);

  return null;
}
