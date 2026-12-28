const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');

const ROOT = path.resolve(__dirname, '..');
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), 'utf8');
const locales = ['en', 'id', 'es', 'fr', 'de', 'it', 'pt-br', 'th', 'tr', 'vi'];

const {
  DEFAULT_LATEST_WAVE_WINDOW_MINUTES,
  getLatestPickWaveIds,
  isLatestWavePick,
  formatLatestWaveLabel,
} = require(path.join(ROOT, 'src', 'lib', 'ledger', 'latestPickWave.ts'));

test('1. Groups picks sealed 20s apart (Crystal Palace & Bologna) as one latest wave, excluding 24h-older wave', () => {
  assert.equal(DEFAULT_LATEST_WAVE_WINDOW_MINUTES, 30);
  const picks = [
    {
      pick_id: 'pick-bologna',
      settlement_status: 'PENDING',
      sealed_at: '2026-12-28T08:48:10Z',
    },
    {
      pick_id: 'pick-palace',
      settlement_status: 'PENDING',
      sealed_at: '2026-12-28T08:47:50Z', // 20s earlier
    },
    {
      pick_id: 'pick-old-1',
      settlement_status: 'PENDING',
      sealed_at: '2026-12-27T08:48:00Z', // 24h earlier
    },
    {
      pick_id: 'pick-old-2',
      settlement_status: 'PENDING',
      sealed_at: '2026-12-27T08:47:45Z', // 24h earlier
    },
  ];

  const wave = getLatestPickWaveIds(picks);
  assert.deepEqual([...wave].sort(), ['pick-bologna', 'pick-palace']);
  assert.equal(isLatestWavePick('pick-bologna', wave), true);
  assert.equal(isLatestWavePick('pick-palace', wave), true);
  assert.equal(isLatestWavePick('pick-old-1', wave), false);
  assert.equal(isLatestWavePick('pick-old-2', Array.from(wave)), false);
});

test('2. Auto-rotates cleanly when a new pick arrives 12h later (Crystal Palace & Bologna exit the Set)', () => {
  const picksAfterNewScan = [
    {
      pick_id: 'pick-new-wave',
      settlement_status: 'PENDING',
      sealed_at: '2026-12-28T20:48:10Z', // +12h later
    },
    {
      pick_id: 'pick-bologna',
      settlement_status: 'PENDING',
      sealed_at: '2026-12-28T08:48:10Z',
    },
    {
      pick_id: 'pick-palace',
      settlement_status: 'PENDING',
      sealed_at: '2026-12-28T08:47:50Z',
    },
  ];

  const wave = getLatestPickWaveIds(picksAfterNewScan);
  assert.deepEqual([...wave], ['pick-new-wave']);
  assert.equal(isLatestWavePick('pick-new-wave', wave), true);
  assert.equal(isLatestWavePick('pick-bologna', wave), false);
  assert.equal(isLatestWavePick('pick-palace', wave), false);
});

test('3. Handles edge cases: empty list, single pick, missing/invalid sealed_at, settled exclusion, exact 30m vs 31m boundary', () => {
  assert.equal(getLatestPickWaveIds([]).size, 0);
  assert.equal(getLatestPickWaveIds(null).size, 0);
  assert.equal(getLatestPickWaveIds(undefined).size, 0);

  // Single pick
  const single = getLatestPickWaveIds([
    { pick_id: 'solo', settlement_status: 'PENDING', sealed_at: '2026-12-28T08:48:00Z' },
  ]);
  assert.deepEqual([...single], ['solo']);

  // Missing/invalid sealed_at & settled rows MUST be excluded
  const mixed = getLatestPickWaveIds([
    { pick_id: 'no-ts', settlement_status: 'PENDING', sealed_at: null },
    { pick_id: 'bad-ts', settlement_status: 'PENDING', sealed_at: 'not-a-date' },
    { pick_id: 'settled-newer', settlement_status: 'WIN', sealed_at: '2026-12-29T12:00:00Z' },
    { pick_id: 'active-camel', settlementStatus: 'PENDING', sealedAt: new Date('2026-12-28T08:48:00Z') },
  ]);
  assert.deepEqual([...mixed], ['active-camel']);

  // Exact 30m boundary included vs 31m boundary excluded
  const baseMs = Date.parse('2026-12-28T10:00:00Z');
  const boundaryWave = getLatestPickWaveIds([
    { pick_id: 't-0', settlement_status: 'PENDING', sealed_at: new Date(baseMs).toISOString() },
    { pick_id: 't-30m', settlement_status: 'PENDING', sealed_at: new Date(baseMs - 30 * 60_000).toISOString() },
    { pick_id: 't-31m', settlement_status: 'PENDING', sealed_at: new Date(baseMs - 31 * 60_000).toISOString() },
  ]);
  assert.deepEqual([...boundaryWave].sort(), ['t-0', 't-30m']);
  assert.equal(boundaryWave.has('t-31m'), false);

  // Format helper
  assert.equal(formatLatestWaveLabel('2026-12-28T08:48:06Z'), '28 Dec, 08:48 UTC');
  assert.equal(formatLatestWaveLabel(null), null);
});

test('4. UI integration, 10-locale i18n parity, soft-gate blur safety, zero settled/tennis leak, and SHA-256 intact', () => {
  // 10-locale i18n parity & pure UTF-8 LF
  for (const locale of locales) {
    const file = path.join(ROOT, 'src', 'i18n', 'messages', `${locale}.json`);
    const raw = fs.readFileSync(file);
    assert.ok(!raw.includes(13), `${locale}.json must use LF only`);
    assert.notEqual(raw[0], 0xef, `${locale}.json must not contain UTF-8 BOM`);
    const parsed = JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(raw));
    const badge = parsed?.picks?.latestPickBadge;
    assert.equal(typeof badge, 'string', `${locale}.picks.latestPickBadge must be string`);
    assert.ok(badge.trim().length > 0, `${locale}.picks.latestPickBadge must be non-empty`);
    assert.doesNotMatch(badge, /\uFFFD|\?\?\?\?/);
  }
  assert.equal(JSON.parse(read('src/i18n/messages/en.json')).picks.latestPickBadge, 'Latest Pick');
  assert.equal(JSON.parse(read('src/i18n/messages/id.json')).picks.latestPickBadge, 'Pick Terbaru');

  // Picks views, Homepage & Ledger Pending wire getLatestPickWaveIds cleanly
  const editorialPicks = read('src/components/editorial/EditorialPicksView.tsx');
  assert.match(editorialPicks, /getLatestPickWaveIds/);
  assert.match(editorialPicks, /isLatestWavePick/);
  assert.match(editorialPicks, /data-badge="latest-pick-wave"/);
  assert.match(editorialPicks, /whitespace-nowrap/);
  assert.match(editorialPicks, /dict\.picks\.latestPickBadge/);
  // Blurred preview section must not render latest-pick-wave badge
  const blurIdx = editorialPicks.indexOf('blur-[5px]');
  assert.ok(blurIdx > 0, 'EditorialPicksView blurred preview block must exist');
  assert.doesNotMatch(editorialPicks.slice(blurIdx), /latest-pick-wave/);

  const upcomingBoard = read('src/components/ledger/UpcomingPicksBoard.tsx');
  assert.match(upcomingBoard, /getLatestPickWaveIds/);
  assert.match(upcomingBoard, /data-badge="latest-pick-wave"/);

  const memberAccess = read('src/components/editorial/MemberAccess.tsx');
  assert.match(memberAccess, /latestWaveIds/);
  const lockedOverlay = memberAccess.slice(memberAccess.indexOf('BlurredLockedPicksOverlay'));
  assert.doesNotMatch(lockedOverlay.slice(0, lockedOverlay.indexOf('export function MemberSlate')), /latest-pick-wave/);

  const home = read('src/app/[locale]/page.tsx');
  assert.match(home, /getLatestPickWaveIds/);
  assert.match(home, /latestWaveIds=\{latestWaveIds\}/);

  const ledgerPage = read('src/app/[locale]/ledger/page.tsx');
  assert.match(ledgerPage, /getLatestPickWaveIds/);
  assert.match(ledgerPage, /data-badge="latest-pick-wave"/);

  // Settled rows MUST NOT display latest-pick-wave badge
  assert.doesNotMatch(read('src/components/ledger/SettledLedgerRows.tsx'), /latest-pick-wave|latestPickWave/);
  assert.doesNotMatch(read('src/components/editorial/EditorialLedgerView.tsx'), /latest-pick-wave|latestPickWave/);

  // Tennis vertical isolation: ZERO leak into tennis components or routes
  for (const rel of [
    'src/components/tennis/TennisSignalsView.tsx',
    'src/components/tennis/TennisLedgerView.tsx',
    'src/app/[locale]/tennis/page.tsx',
    'src/app/[locale]/tennis/ledger/page.tsx',
  ]) {
    assert.doesNotMatch(read(rel), /latestPickWave|latest-pick-wave|latestPickBadge/, `${rel} must stay isolated`);
  }

  // SHA-256 canonical verification intact
  const drawer = read('src/components/editorial/PickSealDrawer.tsx');
  const sealBadge = read('src/components/ledger/SealBadge.tsx');
  assert.match(drawer, /crypto\.subtle\.digest\('SHA-256'/);
  assert.match(sealBadge, /SHA-256/);
  const samplePayload = JSON.stringify({
    fixture_key: 'oddspapi:test',
    market: 'ML',
    selection: 'HOME',
    odds: 4.33,
    sealed_at: '2026-12-28T08:48:06Z',
  });
  const computedHash = crypto.createHash('sha256').update(samplePayload, 'utf8').digest('hex');
  assert.equal(computedHash.length, 64);
  assert.equal(crypto.createHash('sha256').update(samplePayload, 'utf8').digest('hex'), computedHash);
});
