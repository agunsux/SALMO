const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const { spawn, execFileSync } = require('node:child_process');

const ROOT = path.resolve(__dirname, '..');

function findFreePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on('error', reject);
    srv.listen(0, '127.0.0.1', () => {
      const addr = srv.address();
      const port = typeof addr === 'object' && addr ? addr.port : 0;
      srv.close((err) => (err ? reject(err) : resolve(port)));
    });
  });
}

function findFirstStaticFile(dir, exts) {
  if (!fs.existsSync(dir)) return null;
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      const nested = findFirstStaticFile(full, exts);
      if (nested) return nested;
    } else if (exts.some((ext) => entry.name.endsWith(ext))) {
      return full;
    }
  }
  return null;
}

function parseTokens(headerValue) {
  return String(headerValue || '')
    .split(',')
    .map((part) => part.trim().toLowerCase())
    .filter(Boolean);
}

function assertPrivateNoStore(headers, label) {
  const cc = parseTokens(headers.get('cache-control'));
  assert.ok(cc.includes('private'), `${label}: expected private in Cache-Control, got "${headers.get('cache-control')}"`);
  assert.ok(cc.includes('no-store'), `${label}: expected no-store in Cache-Control, got "${headers.get('cache-control')}"`);
  assert.ok(cc.includes('max-age=0'), `${label}: expected max-age=0 in Cache-Control, got "${headers.get('cache-control')}"`);
}

function assertVaryHasCookie(headers, label) {
  const vary = parseTokens(headers.get('vary'));
  assert.ok(vary.includes('cookie'), `${label}: expected Cookie in Vary, got "${headers.get('vary')}"`);
}

function assertVaryNoCookie(headers, label) {
  const vary = parseTokens(headers.get('vary'));
  assert.ok(!vary.includes('cookie'), `${label}: expected Vary without Cookie, got "${headers.get('vary')}"`);
}

async function waitForServer(baseUrl, child, getLogs) {
  const deadline = Date.now() + 25_000;
  let lastErr;
  while (Date.now() < deadline) {
    if (child.exitCode !== null) {
      throw new Error(`next start exited early with code ${child.exitCode}\n${getLogs()}`);
    }
    try {
      const res = await fetch(`${baseUrl}/robots.txt`, { redirect: 'manual' });
      if (res.status > 0) return;
    } catch (err) {
      lastErr = err;
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  throw new Error(`Timed out waiting for local Next.js server (${lastErr?.message || 'no response'})\n${getLogs()}`);
}

async function stopServer(child) {
  if (!child || child.exitCode !== null) return;
  try {
    child.kill('SIGTERM');
  } catch {}
  await new Promise((resolve) => {
    const timer = setTimeout(resolve, 2500);
    child.once('exit', () => {
      clearTimeout(timer);
      resolve();
    });
  });
  if (child.exitCode === null) {
    if (process.platform === 'win32' && child.pid) {
      try {
        execFileSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore' });
      } catch {}
    } else {
      try {
        child.kill('SIGKILL');
      } catch {}
    }
  }
}

test('built Next.js HTTP server enforces auth-safe edge caching, Vary isolation, and immutable assets', async () => {
  const buildIdPath = path.join(ROOT, '.next', 'BUILD_ID');
  assert.ok(fs.existsSync(buildIdPath), 'Production build missing (.next/BUILD_ID not found); run npm run build first');

  const nextBin = path.join(ROOT, 'node_modules', 'next', 'dist', 'bin', 'next');
  assert.ok(fs.existsSync(nextBin), 'Next.js CLI binary missing in node_modules');

  const staticChunkAbs = findFirstStaticFile(path.join(ROOT, '.next', 'static', 'chunks'), ['.js']);
  assert.ok(staticChunkAbs, 'Expected a built JS chunk under .next/static/chunks');
  const staticChunkUrlPath = '/' + path.relative(ROOT, staticChunkAbs).replace(/^\.next[\\/]/, '_next/').replace(/\\/g, '/');

  const staticCssAbs = findFirstStaticFile(path.join(ROOT, '.next', 'static', 'css'), ['.css']);
  const staticCssUrlPath = staticCssAbs
    ? '/' + path.relative(ROOT, staticCssAbs).replace(/^\.next[\\/]/, '_next/').replace(/\\/g, '/')
    : null;

  const port = await findFreePort();
  const baseUrl = `http://127.0.0.1:${port}`;
  let logs = '';

  const child = spawn(process.execPath, [nextBin, 'start', '-H', '127.0.0.1', '-p', String(port)], {
    cwd: ROOT,
    env: {
      ...process.env,
      NODE_ENV: 'production',
      NEXT_PUBLIC_SITE_URL: 'https://salmo.dev',
      NEXT_PUBLIC_APP_URL: 'https://salmo.dev',
    },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  child.stdout.on('data', (d) => {
    logs += d.toString();
  });
  child.stderr.on('data', (d) => {
    logs += d.toString();
  });

  try {
    await waitForServer(baseUrl, child, () => logs);

    // 1. Public SEO endpoints (/robots.txt, /sitemap.xml): 200, public, s-maxage=1800, stale-while-revalidate=86400, NO Vary: Cookie
    for (const seoPath of ['/robots.txt', '/sitemap.xml']) {
      const res = await fetch(`${baseUrl}${seoPath}`, { redirect: 'manual' });
      assert.equal(res.status, 200, `${seoPath}: expected 200, got ${res.status}`);
      const cc = parseTokens(res.headers.get('cache-control'));
      assert.ok(cc.includes('public'), `${seoPath}: expected public in Cache-Control, got "${res.headers.get('cache-control')}"`);
      assert.ok(cc.includes('s-maxage=1800'), `${seoPath}: expected s-maxage=1800 in Cache-Control, got "${res.headers.get('cache-control')}"`);
      assert.ok(cc.includes('stale-while-revalidate=86400'), `${seoPath}: expected stale-while-revalidate=86400 in Cache-Control, got "${res.headers.get('cache-control')}"`);
      assertVaryNoCookie(res.headers, seoPath);
    }

    // 2. App Router SSR pages (/en, /en/pricing, /dashboard): 200, private, no-store, max-age=0
    for (const pagePath of ['/en', '/en/pricing', '/dashboard']) {
      const res = await fetch(`${baseUrl}${pagePath}`, { redirect: 'manual' });
      assert.equal(res.status, 200, `${pagePath}: expected 200, got ${res.status}`);
      assertPrivateNoStore(res.headers, `GET ${pagePath}`);
    }

    // 3. Auth route handler & callback: private, no-store, max-age=0 AND Vary contains Cookie
    const magicLinkPost = await fetch(`${baseUrl}/api/auth/magic-link`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: '{}',
      redirect: 'manual',
    });
    assert.equal(magicLinkPost.status, 400, `POST /api/auth/magic-link invalid payload should return 400`);
    assertPrivateNoStore(magicLinkPost.headers, 'POST /api/auth/magic-link');
    assertVaryHasCookie(magicLinkPost.headers, 'POST /api/auth/magic-link');

    const callbackGet = await fetch(`${baseUrl}/auth/callback`, { redirect: 'manual' });
    assert.ok(callbackGet.status >= 300 && callbackGet.status < 400, `GET /auth/callback without token should redirect cleanly, got ${callbackGet.status}`);
    assertPrivateNoStore(callbackGet.headers, 'GET /auth/callback');
    assertVaryHasCookie(callbackGet.headers, 'GET /auth/callback');

    // 4. Non-GET requests (POST, PUT, DELETE against safe non-mutating/rejected endpoints): private, no-store, max-age=0
    const logoutPostForbidden = await fetch(`${baseUrl}/api/auth/logout`, {
      method: 'POST',
      headers: { origin: 'https://invalid.example' },
      redirect: 'manual',
    });
    assert.equal(logoutPostForbidden.status, 403, 'POST /api/auth/logout with mismatched origin should return 403 without side effects');
    assertPrivateNoStore(logoutPostForbidden.headers, 'POST /api/auth/logout (403)');

    for (const method of ['PUT', 'DELETE']) {
      const res = await fetch(`${baseUrl}/api/auth/magic-link`, {
        method,
        redirect: 'manual',
      });
      assert.equal(res.status, 405, `${method} /api/auth/magic-link should reject with 405`);
      assertPrivateNoStore(res.headers, `${method} /api/auth/magic-link`);
    }

    // 5. Representative static assets: 200, public, immutable, NO Vary: Cookie
    const assetPaths = [staticChunkUrlPath];
    if (staticCssUrlPath) assetPaths.push(staticCssUrlPath);
    if (fs.existsSync(path.join(ROOT, 'public', 'icon.svg'))) assetPaths.push('/icon.svg');

    for (const assetPath of assetPaths) {
      const res = await fetch(`${baseUrl}${assetPath}`, { redirect: 'manual' });
      assert.equal(res.status, 200, `${assetPath}: expected 200, got ${res.status}`);
      const cc = parseTokens(res.headers.get('cache-control'));
      assert.ok(cc.includes('public'), `${assetPath}: expected public in Cache-Control, got "${res.headers.get('cache-control')}"`);
      assert.ok(cc.includes('immutable'), `${assetPath}: expected immutable in Cache-Control, got "${res.headers.get('cache-control')}"`);
      assertVaryNoCookie(res.headers, assetPath);
    }
  } finally {
    await stopServer(child);
  }
});
