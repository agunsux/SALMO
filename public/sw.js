/* SALMO only precaches public brand images. App HTML and data stay network-only. */
const CACHE_VERSION = 'salmo-pwa-v2';
const STATIC_ASSETS = new Map([
  ['/favicon.svg', 'image/svg+xml'],
  ['/brand/salmo-symbol-dark.svg', 'image/svg+xml'],
  ['/brand/salmo-symbol-light.svg', 'image/svg+xml'],
  ['/icons/favicon-32x32.png', 'image/png'],
  ['/icons/icon-192x192.png', 'image/png'],
  ['/icons/icon-512x512.png', 'image/png'],
  ['/icons/icon-maskable-512x512.png', 'image/png'],
  ['/icons/apple-touch-icon.png', 'image/png'],
]);

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const assets = await Promise.all([...STATIC_ASSETS].map(async ([path, mime]) => {
      const url = new URL(path, self.location.origin).href;
      const response = await fetch(url, { credentials: 'omit', redirect: 'error', cache: 'reload' });
      if (response.status !== 200 || response.redirected || response.url !== url ||
          response.headers.get('content-type')?.split(';')[0].trim() !== mime ||
          /\b(?:private|no-store)\b/i.test(response.headers.get('cache-control') || '')) {
        throw new Error(`Invalid SALMO brand asset: ${path}`);
      }
      return [url, response];
    }));
    const cache = await caches.open(CACHE_VERSION);
    await Promise.all(assets.map(([url, response]) => cache.put(url, response)));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key.startsWith('salmo-pwa-') && key !== CACHE_VERSION).map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin || request.method !== 'GET' || url.search ||
      request.headers.has('authorization') || request.headers.has('range') ||
      /^\/(?:api|auth|admin)(?:\/|$)/.test(url.pathname) || !STATIC_ASSETS.has(url.pathname)) return;

  event.respondWith(caches.open(CACHE_VERSION).then((cache) => cache.match(url.href)).then((hit) => hit || fetch(request)));
});