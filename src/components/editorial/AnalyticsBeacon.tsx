'use client';

import { useEffect, useRef } from 'react';
import { usePathname } from 'next/navigation';

/**
 * Lightweight, privacy-first client analytics beacon.
 * Uses `navigator.sendBeacon` to POST `/api/analytics/collect` (`Cache-Control: no-store`),
 * preserving Cloudflare `CF-IPCountry` and original `document.referrer` / UTM parameters
 * even when the HTML page itself is served from Cloudflare Edge Cache.
 */
export function AnalyticsBeacon({ isAdmin = false }: { isAdmin?: boolean }) {
  const pathname = usePathname();
  const lastTrackedRef = useRef<string>('');

  useEffect(() => {
    if (!pathname || typeof window === 'undefined' || isAdmin) return;
    if (pathname.startsWith('/admin') || pathname.startsWith('/api') || pathname.startsWith('/auth')) {
      return;
    }

    const search = window.location.search || '';
    const dedupeKey = `${pathname}${search}`;
    if (lastTrackedRef.current === dedupeKey) return;
    lastTrackedRef.current = dedupeKey;

    const params = new URLSearchParams(search);
    const smokeMarkers = [
      params.get('utm_source'),
      params.get('utm_campaign'),
      params.get('utm_content'),
      params.get('source_detail'),
    ];
    if (smokeMarkers.some((val) => typeof val === 'string' && val.toLowerCase().includes('rollout_smoke'))) {
      return;
    }

    const campaign = Object.fromEntries(['utm_source', 'utm_medium', 'utm_campaign']
      .map((key) => [key, (params.get(key) || '').slice(0, 80)]).filter(([, value]) => value));
    if (Object.keys(campaign).length) {
      const secure = window.location.protocol === 'https:' ? '; Secure' : '';
      document.cookie = `salmo_attr=${encodeURIComponent(JSON.stringify(campaign))}; Path=/; Max-Age=2592000; SameSite=Lax${secure}`;
    }

    const payload = JSON.stringify({
      path: pathname,
      referrer: document.referrer || '',
      utm_source: params.get('utm_source') || undefined,
      utm_medium: params.get('utm_medium') || undefined,
      utm_campaign: params.get('utm_campaign') || undefined,
      utm_content: params.get('utm_content') || undefined,
    });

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
  }, [pathname, isAdmin]);

  return null;
}
