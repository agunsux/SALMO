const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const root = path.join(__dirname, '..');
const read = (file) => fs.readFileSync(path.join(root, file), 'utf8');
function load(file) {
  const { outputText } = ts.transpileModule(read(file), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX,
  } });
  const exports = {};
  new Function('exports', 'require', outputText)(exports, require);
  return exports;
}

test('Kambaba tokens and dark HTML default; exact locale key parity', () => {
  const css = read('src/styles/tokens.css');
  for (const [name, color] of Object.entries({ canvas: '#131712', surface: '#1B2019', elevated: '#2C3228' })) {
    assert.ok(css.includes(`--bg-${name}: ${color}`));
  }
  assert.match(read('src/app/layout.tsx'), /data-salmo-theme="dark"/);
  const localeDir = path.join(root, 'src/i18n/messages');
  const files = fs.readdirSync(localeDir).filter(f => f.endsWith('.json'));
  function keys(obj, prefix = '') {
    return Object.keys(obj).sort().flatMap(k => {
      const name = `${prefix}${k}`;
      return obj[k] && typeof obj[k] === 'object' ? [name, ...keys(obj[k], `${name}.`)] : [name];
    });
  }
  const english = keys(JSON.parse(read('src/i18n/messages/en.json')));
  assert.equal(files.length, 10);
  for (const file of files) assert.deepEqual(keys(JSON.parse(read(`src/i18n/messages/${file}`))), english, file);
});

test('server gate ranks the whole slate and redacts execution fields by allowlist', () => {
  const { softGate } = load('src/lib/ledger/softGate.ts');
  const now = Date.UTC(2026, 11, 1);
  const pick = (id, offset, high = false) => ({
    pick_id: id, kickoff_utc: new Date(now + offset).toISOString(), settlement_status: 'PENDING',
    confidence_tier: high ? 'HIGH_CONFIDENCE' : 'STANDARD_VALUE',
    selection: 'PRIVATE_SELECT', line: 2.25, best_odds: 2, best_bookmaker: 'PRIVATE_BOOK',
    seal_hash: '0123456789abcdef', seal_payload: 'PRIVATE_PAYLOAD', offers: ['PRIVATE_OFFER'],
    unexpected_sensitive_field: 'PRIVATE_FUTURE_FIELD',
  });
  const rows = [pick('standard', 2000), pick('later', 5000, true), pick('earlier', 4000, true), pick('started', -1000)];
  const guest = softGate(rows, false, now);
  assert.deepEqual(guest.map(p => [p.pick_id, p.isLocked]), [['earlier', false], ['later', false], ['standard', true]]);
  const locked = guest[2];
  for (const field of ['selection', 'line', 'best_odds', 'best_bookmaker', 'seal_payload']) assert.equal(locked[field], null, field);
  assert.deepEqual(locked.offers, []);
  assert.deepEqual(locked.bookmaker_offers, []);
  assert.equal(locked.seal_hash, '0123456789ab');
  assert.doesNotMatch(JSON.stringify(locked), /PRIVATE_/);
  assert.ok(softGate(rows, true, now).every(p => !p.isLocked && p.selection === 'PRIVATE_SELECT'));
});

test('ads are off by default and ads.txt only permits an exact publisher identifier', async () => {
  const original = process.env.NEXT_PUBLIC_ADSENSE_CLIENT;
  try {
    delete process.env.NEXT_PUBLIC_ADSENSE_CLIENT;
    const { AdSlot } = load('src/components/editorial/AdSlot.tsx');
    const { GET } = load('src/app/ads.txt/route.ts');
    assert.equal(AdSlot({ slotId: '123', format: 'horizontal' }), null);
    assert.equal(GET().status, 404);
    process.env.NEXT_PUBLIC_ADSENSE_CLIENT = 'ca-pub-1234567890123456\ninvalid';
    assert.equal(GET().status, 404);
    process.env.NEXT_PUBLIC_ADSENSE_CLIENT = 'ca-pub-1234567890123456';
    const response = GET();
    assert.equal(response.status, 200);
    assert.match(response.headers.get('content-type'), /^text\/plain/);
    assert.equal(await response.text(), 'google.com, pub-1234567890123456, DIRECT, f08c47fec0942fa0\n');
  } finally {
    if (original === undefined) delete process.env.NEXT_PUBLIC_ADSENSE_CLIENT;
    else process.env.NEXT_PUBLIC_ADSENSE_CLIENT = original;
  }
});
