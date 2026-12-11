const test = require('node:test');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { formatKickoffWib } = require('../src/lib/ledger/formatKickoffWib.ts');

test('kickoff uses the Jakarta weekday and date, including midnight rollover', () => {
  assert.equal(formatKickoffWib('2026-12-13T14:00:00Z'), 'Sun, 13 Dec · 21:00 WIB');
  assert.equal(formatKickoffWib('2026-12-12T17:00:00Z'), 'Sun, 13 Dec · 00:00 WIB');
  assert.equal(formatKickoffWib('invalid'), '—');
});

test('pending audit preserves raw SHA-256 bytes, resolves aliases and detects cross-provider duplicates and kickoff anomalies', async () => {
  const { auditPending } = await import('../scripts/audit_pending_picks.mjs');
  const roster = [
    { league_code: 'E0', team_id: 'home', name: 'Clüb' },
    { league_code: 'E0', team_id: 'home', name: 'Club FC' },
    { league_code: 'E0', team_id: 'away', name: 'Away' },
    { league_code: 'E1', team_id: 'other', name: 'Other' },
  ];
  const seal_payload = 'canonical|raw|é\n';
  const row = { pick_id: 'a', fixture_key: 'oddspapi:1', league_code: 'E0', market: 'ML', selection: 'AWAY',
    home_team: 'Club', away_team: 'Away', kickoff_utc: '2026-12-13T14:00:00Z', best_quote_at: '2026-12-09T14:00:00Z',
    seal_payload, seal_hash: createHash('sha256').update(seal_payload).digest('hex') };
  const [a, b, c, d] = auditPending([row,
    { ...row, pick_id: 'b', fixture_key: 'the_odds_api:2', home_team: 'Club FC', kickoff_utc: '2026-12-13T16:00:00Z' },
    { ...row, pick_id: 'c', away_team: 'Other', kickoff_utc: '2026-12-10T14:00:00Z', seal_payload: seal_payload.trim() },
    { ...row, pick_id: 'd', away_team: 'Unknown', kickoff_utc: '2026-12-26T14:00:01Z' },
  ], roster, '2026-12-12T14:00:00Z');
  assert.deepEqual(a.cross_provider_duplicates, ['b']);
  assert.deepEqual(b.cross_provider_duplicates, ['a']);
  assert.equal(a.sha256_ok, true);
  assert.equal(a.best_quote_over_24h, true);
  assert.equal(a.home_roster, 'MATCH');
  assert.equal(c.away_roster, 'OTHER_DIVISION');
  assert.equal(c.kickoff_check, 'PAST');
  assert.equal(c.sha256_ok, false);
  assert.equal(d.away_roster, 'UNRECOGNIZED');
  assert.equal(d.kickoff_check, 'BEYOND_14_DAYS');
});

test('supplemental provider alias cannot create season membership', async () => {
  const { auditPending } = await import('../scripts/audit_pending_picks.mjs');
  const roster = [{ league_code: 'E1', team_id: 'eng_wrexham', name: 'Wrexham' }];
  const rows = ['E1', 'E2'].map((league_code) => ({ league_code, home_team: 'Wrexham AFC' }));
  const other = { league_code: 'E2', team_id: 'e2_other', name: 'Other' };
  assert.deepEqual(auditPending(rows, [...roster, other], '2026-12-12T14:00:00Z').map(p => p.home_roster), ['MATCH', 'OTHER_DIVISION']);
});