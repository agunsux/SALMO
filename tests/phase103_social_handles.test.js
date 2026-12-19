const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const root = path.resolve(__dirname, '..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
const mod = { exports: {} };
new Function('module', 'exports', ts.transpileModule(read('src/lib/config/community.ts'), { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText)(mod, mod.exports);
test('official accounts and validated optional channel', () => {
  const s = mod.exports;
  assert.equal(s.X_HANDLE, '@salmo_dev'); assert.equal(s.X_URL, 'https://x.com/salmo_dev');
  assert.equal(s.TELEGRAM_BOT_HANDLE, '@salmodev_bot'); assert.equal(s.TELEGRAM_BOT_URL, 'https://t.me/salmodev_bot');
  const old = process.env.NEXT_PUBLIC_TELEGRAM_URL;
  try {
    for (const value of ['', 'http://t.me/testchannel', 'https://evil.test/testchannel', s.TELEGRAM_BOT_URL]) { process.env.NEXT_PUBLIC_TELEGRAM_URL = value; assert.equal(s.getTelegramChannelUrl(), null); }
    process.env.NEXT_PUBLIC_TELEGRAM_URL = 'https://t.me/salmodev_seal'; assert.equal(s.getTelegramChannelUrl(), 'https://t.me/salmodev_seal');
  } finally { if (old === undefined) delete process.env.NEXT_PUBLIC_TELEGRAM_URL; else process.env.NEXT_PUBLIC_TELEGRAM_URL = old; }
});
test('social discovery and preserved mirrors', () => {
  const shell = read('src/components/editorial/EditorialShell.tsx');
  const seo = read('src/lib/seo/metadata.ts');
  assert.match(shell, /href=\{X_URL\}/); assert.match(shell, /href=\{TELEGRAM_BOT_URL\}/);
  assert.match(seo, /sameAs: \[X_URL, TELEGRAM_BOT_URL/); assert.match(seo, /FOOTBALL_THIRD_PARTY_MIRRORS/);
  const mirrors = read('src/lib/ledger/thirdPartyMirrors.ts'); assert.match(mirrors, /bet2invest.com/); assert.match(mirrors, /tipstrr.com/);
  for (const file of ['public/llms.txt', 'public/.well-known/mcp.json']) {
    const content = read(file); assert.match(content, /https:\/\/x.com\/salmo_dev/); assert.match(content, /https:\/\/t.me\/salmodev_bot/);
    assert.match(content, /^[\x00-\x7f]*$/);
  }
});
