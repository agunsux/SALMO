const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const root = path.join(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');

function loadTs(file) {
  const { outputText } = ts.transpileModule(read(file), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  new Function('exports', 'module', 'require', outputText)(mod.exports, mod, require);
  return mod.exports;
}

const magicLink = loadTs('src/lib/auth/magicLink.ts');

test('resolvePublicOrigin never emits localhost in production and honors valid https siteUrl', () => {
  assert.equal(
    magicLink.resolvePublicOrigin({
      siteUrl: 'https://salmo.dev/',
      host: 'localhost:3000',
      nodeEnv: 'production',
    }),
    'https://salmo.dev'
  );

  // Even if NEXT_PUBLIC_SITE_URL and headers are poisoned with localhost in prod, force https://salmo.dev
  assert.equal(
    magicLink.resolvePublicOrigin({
      siteUrl: 'http://localhost:3000',
      forwardedHost: 'localhost:3000',
      host: '127.0.0.1:3000',
      nodeEnv: 'production',
    }),
    'https://salmo.dev'
  );

  // Forwarded public host uses https in production
  assert.equal(
    magicLink.resolvePublicOrigin({
      siteUrl: undefined,
      forwardedHost: 'salmo.dev',
      forwardedProto: 'http',
      nodeEnv: 'production',
    }),
    'https://salmo.dev'
  );

  // Local development can still use http://localhost:3000 when NODE_ENV !== production
  assert.equal(
    magicLink.resolvePublicOrigin({
      siteUrl: undefined,
      host: 'localhost:3000',
      nodeEnv: 'development',
    }),
    'http://localhost:3000'
  );
});

test('buildDirectMagicLinkCallbackUrl & sanitizeNextPath produce direct salmo.dev URLs and block open redirects', () => {
  const safeNext = magicLink.sanitizeNextPath('/id/picks', 'id');
  assert.equal(safeNext, '/id/picks');
  assert.equal(magicLink.sanitizeNextPath('//evil.com/phish', 'en'), '/en/picks');
  assert.equal(magicLink.sanitizeNextPath('https://evil.com', 'es'), '/es/picks');
  assert.equal(magicLink.sanitizeNextPath('/en/../admin', 'en'), '/en/picks');

  const url = magicLink.buildDirectMagicLinkCallbackUrl({
    origin: 'https://salmo.dev/',
    hashedToken: 'tok_abc123+/=',
    verificationType: 'magiclink',
    nextPath: '/en/picks',
  });
  assert.equal(
    url,
    'https://salmo.dev/auth/callback?token_hash=tok_abc123%2B%2F%3D&type=magiclink&next=%2Fen%2Fpicks'
  );
  assert.doesNotMatch(url, /localhost|127\.0\.0\.1/i);
});

test('validateMagicLinkRequest validates email, normalizes casing, and rejects honeypot bots', () => {
  const valid = magicLink.validateMagicLinkRequest({
    email: '  Quant.User@Example.COM  ',
    locale: 'id',
    next: '/id/ledger',
    website: '',
  });
  assert.equal(valid.ok, true);
  assert.deepEqual(valid.data, {
    email: 'quant.user@example.com',
    locale: 'id',
    next: '/id/ledger',
  });

  const bot = magicLink.validateMagicLinkRequest({
    email: 'bot@example.com',
    website: 'https://spam.example',
  });
  assert.equal(bot.ok, false);
  assert.equal(bot.code, 'BOT_DETECTED');

  const invalid = magicLink.validateMagicLinkRequest({
    email: 'not-an-email',
  });
  assert.equal(invalid.ok, false);
  assert.equal(invalid.code, 'INVALID_EMAIL');
});

test('sendPurelymailMagicLink delivers branded SALMO HTML email over Purelymail SMTP with zero Supabase branding', async () => {
  let capturedTransportOpts = null;
  let capturedMail = null;

  const mockCreateTransport = (opts) => {
    capturedTransportOpts = opts;
    return {
      async sendMail(mail) {
        capturedMail = mail;
        return { messageId: '<msg-salmo-001@salmo.dev>' };
      },
    };
  };

  const callbackUrl = magicLink.buildDirectMagicLinkCallbackUrl({
    origin: 'https://salmo.dev',
    hashedToken: 'hashed_live_token_xyz',
    verificationType: 'magiclink',
    nextPath: '/en/picks',
  });

  const res = await magicLink.sendPurelymailMagicLink({
    email: 'member@example.com',
    callbackUrl,
    locale: 'en',
    env: {
      ADMIN_SMTP_HOST: 'smtp.purelymail.com',
      ADMIN_SMTP_PORT: '465',
      ADMIN_SMTP_USER: 'admin@salmo.dev',
      ADMIN_SMTP_PASS: 'test-smtp-pass-placeholder',
    },
    createTransport: mockCreateTransport,
  });

  assert.equal(res.messageId, '<msg-salmo-001@salmo.dev>');
  assert.equal(res.subject, 'Your SALMO Sign-In Link');
  assert.equal(res.from, 'SALMO <admin@salmo.dev>');

  assert.equal(capturedTransportOpts.host, 'smtp.purelymail.com');
  assert.equal(capturedTransportOpts.port, 465);
  assert.equal(capturedTransportOpts.secure, true);
  assert.deepEqual(capturedTransportOpts.auth, {
    user: 'admin@salmo.dev',
    pass: 'test-smtp-pass-placeholder',
  });

  assert.equal(capturedMail.to, 'member@example.com');
  assert.equal(capturedMail.subject, 'Your SALMO Sign-In Link');
  assert.match(capturedMail.html, /#131712/);
  assert.match(capturedMail.html, /Sign in to SALMO/);
  assert.match(capturedMail.html, /1 hour/i);
  assert.ok(capturedMail.html.includes('https://salmo.dev/auth/callback?token_hash=hashed_live_token_xyz'));
  assert.ok(capturedMail.text.includes(callbackUrl));
  assert.doesNotMatch(capturedMail.html, /powered by supabase|supabase/i);
  assert.doesNotMatch(capturedMail.text, /powered by supabase|supabase/i);
  assert.doesNotMatch(capturedMail.html, /localhost|127\.0\.0\.1/i);
});

test('server auth route and callback wiring enforce direct salmo.dev links and safe subscriber upsert', () => {
  const routeSrc = read('src/app/api/auth/magic-link/route.ts');
  assert.match(routeSrc, /admin\.generateLink\(/);
  assert.match(routeSrc, /buildDirectMagicLinkCallbackUrl/);
  assert.match(routeSrc, /sendPurelymailMagicLink/);
  assert.match(routeSrc, /signInWithOtp/);

  const clientSrc = read('src/lib/auth/requestMagicLink.ts');
  assert.match(clientSrc, /\/api\/auth\/magic-link/);
  assert.doesNotMatch(clientSrc, /signInWithOtp/);

  const callbackSrc = read('src/app/auth/callback/route.ts');
  assert.match(callbackSrc, /resolvePublicOrigin/);
  assert.match(callbackSrc, /verifyOtp/);
  assert.match(callbackSrc, /exchangeCodeForSession/);
  assert.match(callbackSrc, /ignoreDuplicates:\s*true/);
  assert.match(callbackSrc, /error=link_expired/);
  assert.doesNotMatch(callbackSrc, /new URL\([^,]+,\s*request\.url\)/);

  const loginSrc = read('src/app/[locale]/login/page.tsx');
  assert.match(loginSrc, /link_expired/);
});

test('Light Mode Mineral Paper palette & CSS cascade prevent invisible white text while preserving Kambaba Dark Mode', () => {
  const tokensCss = read('src/styles/tokens.css');
  const globalsCss = read('src/app/globals.css');

  // Preserve Kambaba Dark Mode default tokens
  for (const token of [
    '--bg-canvas: #131712;',
    '--bg-surface: #1B2019;',
    '--bg-elevated: #2C3228;',
    '--accent-terracotta: #D9683F;',
    'color-scheme: dark;',
  ]) {
    assert.ok(tokensCss.includes(token), `Missing Dark Mode token: ${token}`);
  }

  // Enforce Mineral Paper & Deep Kambaba Ink Light Mode tokens (WCAG AA/AAA)
  for (const token of [
    'color-scheme: light;',
    '--bg-canvas: #F4F3EE;',
    '--bg-surface: #FFFFFF;',
    '--bg-subtle: #EAECE5;',
    '--border-hairline: #D5DAD0;',
    '--border-strong: #B6BFB0;',
    '--text-primary: #151B13;',
    '--text-secondary: #3E483B;',
    '--text-tertiary: #5B6658;',
    '--accent-terracotta: #C24E25;',
    '--accent-terracotta-hover: #A43E1A;',
    '--quant-positive: #136F46;',
    '--quant-positive-soft: #E4F4EC;',
    '--quant-warning: #996000;',
    '--quant-warning-soft: #FCF1DA;',
    '--quant-negative: #B4232C;',
    '--quant-negative-soft: #FDEBEB;',
  ]) {
    assert.ok(tokensCss.includes(token), `Missing Light Mode token: ${token}`);
  }

  // Prevent regression of the globals.css :root cascade bug that turned --text-primary white in Light Mode
  assert.doesNotMatch(globalsCss, /^:root\s*\{[\s\S]*?--text-primary:\s*#F8FAFC/m);

  // Guard key UI files against dark-only hardcoded classes
  const guardedFiles = [
    'src/app/[locale]/login/page.tsx',
    'src/components/editorial/MagicLinkForm.tsx',
    'src/components/editorial/EditorialShell.tsx',
    'src/components/editorial/LeadCaptureCard.tsx',
    'src/components/editorial/MatchProofClient.tsx',
    'src/components/editorial/LineShopping.tsx',
  ];
  for (const file of guardedFiles) {
    const content = read(file);
    assert.doesNotMatch(content, /text-\[#131712\]|text-\[#F2F4EE\]|text-rose-300|text-rose-400/, file);
  }

  // Ensure every text-white in MagicLinkForm and EditorialShell is paired with solid Terracotta accent
  const magicFormSrc = read('src/components/editorial/MagicLinkForm.tsx');
  assert.match(magicFormSrc, /bg-\[var\(--accent-terracotta\)\][^\n]*text-white/);
  assert.doesNotMatch(magicFormSrc, /text-\[#131712\]/);
});
