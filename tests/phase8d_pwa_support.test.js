const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { test } = require('node:test');
const { unstable_doesMiddlewareMatch } = require('next/experimental/testing/server');

const read = (file) => fs.readFileSync(path.join(__dirname, '..', file), 'utf8');
const site = 'https://salmo.dev';

function worker(overrides = {}) {
  const handlers = {};
  vm.runInNewContext(read('public/sw.js'), {
    URL, fetch, ...overrides,
    self: { location: new URL(site), addEventListener: (event, handler) => { handlers[event] = handler; },
      skipWaiting() {}, clients: { claim() {} } },
  });
  return handlers;
}

test('manifest, viewport, registration and worker headers agree', () => {
  const manifest = read('src/app/manifest.ts');
  assert.match(manifest, /background_color: '#141517',\s*theme_color: '#141517'/);
  assert.match(manifest, /icon-maskable-512x512\.png[\s\S]*purpose: 'maskable'/);
  assert.match(read('src/app/layout.tsx'), /themeColor: '#141517'/);
  assert.match(read('src/components/brand/RegisterServiceWorker.tsx'), /register\('\/sw\.js'/);
  assert.match(read('next.config.ts'), /source: "\/sw\.js",\s*headers: \[\{ key: "Cache-Control", value: "no-cache, no-store, must-revalidate"/);
});

test('public static brand and PWA URLs do not enter locale middleware', () => {
  const code = read('src/middleware.ts');
  const config = vm.runInNewContext(`(${code.split('export const config = ')[1].trim().replace(/;$/, '')})`);
  for (const url of ['/brand/salmo-symbol-dark.svg', '/favicon.svg', '/favicon.ico', '/icons/apple-touch-icon.png', '/manifest.webmanifest', '/sw.js', '/offline']) {
    assert.equal(unstable_doesMiddlewareMatch({ config, url }), false, url);
  }
  assert.equal(unstable_doesMiddlewareMatch({ config, url: '/en/picks' }), true);
  assert.match(code, /Cache-Control', 'private, no-store'/);
});

test('service worker never handles dynamic, authenticated, ranged, queried or cross-origin requests', async () => {
  const brand = '/favicon.svg';
  const handlers = worker({ caches: { open: async (name) => {
    assert.equal(name, 'salmo-pwa-v2');
    return { match: async (url) => url };
  } } });
  const handled = (url, init) => {
    let response;
    handlers.fetch({ request: new Request(new URL(url, site), init), respondWith: (value) => { response = value; } });
    return response;
  };
  for (const url of ['/api/picks/upcoming', '/auth/callback', '/admin/analytics', '/en/picks', '/en/ledger', '/en/tennis', '/en/tennis/ledger', '/en/login', '/offline', `${brand}?v=3`, 'https://elsewhere.invalid/favicon.svg']) {
    assert.equal(handled(url), undefined, url);
  }
  assert.equal(handled(brand, { method: 'POST' }), undefined);
  assert.equal(handled(brand, { headers: { authorization: 'Bearer mock' } }), undefined);
  assert.equal(handled(brand, { headers: { range: 'bytes=0-10' } }), undefined);
  assert.equal(await handled(brand), `${site}${brand}`);
});

test('precache rejects non-public responses and activation only removes prior SALMO PWA caches', async () => {
  const deleted = [];
  const handlers = worker({
    fetch: async (url, options) => {
      assert.equal(options.credentials, 'omit');
      assert.equal(options.redirect, 'error');
      return { url, status: 200, headers: new Headers({ 'content-type': url.endsWith('.svg') ? 'image/svg+xml' : 'image/png', 'cache-control': 'private, no-store' }) };
    },
    caches: { open: () => assert.fail('Invalid responses must not be cached'), keys: async () => ['salmo-pwa-v1', 'salmo-pwa-v2', 'sibling-cache'], delete: async (key) => deleted.push(key) },
  });
  const run = (event) => {
    let task;
    handlers[event]({ waitUntil: (value) => { task = value; } });
    return task;
  };
  await assert.rejects(run('install'), /Invalid SALMO brand asset/);
  await run('activate');
  assert.deepEqual(deleted, ['salmo-pwa-v1']);
});