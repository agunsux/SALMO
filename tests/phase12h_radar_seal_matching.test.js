const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const read = file => fs.readFileSync(file, 'utf8');
function load(file, mocks = {}) {
  const { outputText } = ts.transpileModule(read(file), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } });
  const m = { exports: {} };
  new Function('require', 'module', 'exports', outputText)(id => {
    if (Object.hasOwn(mocks, id)) return mocks[id];
    if (id.startsWith('.')) return load(path.join(path.dirname(file), `${id}.ts`), mocks);
    return require(id);
  }, m, m.exports);
  return m.exports;
}

const { canonicalizeClubName: name, matchesSealedOutcome: match, resolveSealedMatchForOutcome: resolve } = load('src/lib/radar/sealMatching.ts');
const { rankFixtureOutcomesByCurrentEv: rank } = load('src/lib/radar/radarAnalytics.ts');
const bologna = { home_team: 'Bologna', away_team: 'Juventus', league_code: 'I1', kickoff_utc: '2027-01-03T19:45:00Z', market: 'ML', selection: 'HOME', line: null };
const old = { ...bologna, home_team: 'Bologna FC', away_team: 'Juventus Turin', sealed_at: '2026-12-28T08:48:06.127495Z', ev_pct: 6.14, odds: 4.33, pick_id: 'old' };
const newer = { ...old, pick_id: 'new', sealed_at: '2027-01-01T08:00:00.000001Z', ev_pct: 2.50, odds: 4.38 };
const now = Date.parse('2027-01-02T00:00:00Z');

test('exact canonical club matching, ordered fixture, league, market, side and line', () => {
  for (const [a,b] of [['Brighton & Hove Albion','Brighton and Hove Albion'], ['AC Monza','Monza'], ['Luton Town','Luton'], ['Plymouth Argyle','Plymouth Argyle'], ['Südtirol','Sudtirol'], ['Köln','Koln'], ['Manchester Utd','Manchester United']]) assert.equal(name(a), name(b));
  for (const [a,b] of [['Manchester City','Manchester United'], ['AC Milan','Inter Milan'], ['Bristol City','Bristol Rovers'], ['Sheffield United','Sheffield Wednesday'], ['Monza II','Monza'], ['Luton Women','Luton']]) assert.notEqual(name(a), name(b));
  assert.equal(name('FC'), 'fc');
  assert.ok(match(bologna, old));
  assert.ok(match(bologna, { ...old, kickoff_utc: '2027-01-04T01:45:00Z' }));
  for (const mismatch of [{ kickoff_utc: '2027-01-04T01:45:01Z' }, { home_team: old.away_team, away_team: old.home_team }, { league_code: 'I2' }, { selection: 'DRAW' }, { market: 'AH' }, { line: 0 }]) assert.equal(match(bologna, { ...old, ...mismatch }), false);
  assert.ok(match({ ...bologna, market: 'AH', line: -0.25 }, { ...old, market: 'AH', line: '-0.250' }));
});

test('newest first, retaining microseconds, then EV, then ID, without mutating ledger inputs', () => {
  const input = Object.freeze([old, newer]);
  assert.deepEqual(resolve(input, 4.25, now), { sealedAt: newer.sealed_at, sealedAgeHours: 16, priorSealCount: 1, sealEdgeStatus: 'INTACT' });
  assert.equal(resolve([{...newer, sealed_at: '2027-01-01T08:00:00.000000Z', ev_pct: 99, odds: 1}, newer], 4.25, now).sealedAt, newer.sealed_at);
  const low = { ...newer, pick_id: 'a', ev_pct: 1, odds: 1 };
  const high = { ...newer, pick_id: 'b', ev_pct: 10, odds: 4.38 };
  assert.equal(resolve([low, high], 4.25, now).sealEdgeStatus, 'INTACT');
  assert.equal(resolve([high, { ...low, ev_pct: 10 }], 4.25, now).sealEdgeStatus, 'BELOW_FAIR');
  assert.equal(resolve([], 4.25, now), null);
});

test('server projection exposes derived edge only; personal action ranks by supplied current EV', () => {
  for (const [fair, status] of [[4.25, 'COMPRESSED'], [4.41, 'BELOW_FAIR'], [4.08, 'INTACT'], [4.33, 'COMPRESSED'], [0, 'UNKNOWN']]) assert.equal(resolve([old], fair, now).sealEdgeStatus, status);
  assert.equal(resolve([{...old, odds: null}], 4.25, 0).sealEdgeStatus, 'UNKNOWN');
  assert.equal(resolve([old], 4.25, 0).sealedAgeHours, 0);
  const home = { side: 'HOME', tier: 'BELOW_FAIR', currentRadarFair: 4, candidateOdds: 4.4 };
  const draw = { side: 'DRAW', tier: 'SEALED', currentRadarFair: 3.5, candidateOdds: 3.6 };
  assert.deepEqual(rank([draw, home]).map(x => x.side), ['HOME', 'DRAW']);
  assert.deepEqual(rank([home, draw].map(x => ({ ...x, candidateOdds: undefined }))).map(x => x.side), ['DRAW', 'HOME']);
});

test('Radar feed preserves separate outcomes, ignores stale snapshot pointers, and emits no private inputs', async () => {
  const rows = ['HOME', 'DRAW', 'AWAY'].map(selection => ({ ...bologna, selection, updated_at: newer.sealed_at, sharp_fair_odds: 4.25, min_playable_odds: 4.34, status: 'SIGNAL_ACTIVE', linked_pick_id: 'untrusted' }));
  const { getRadarFeed } = load('src/lib/radar/radarFeed.ts', {
    'server-only': {}, 'next/cache': { unstable_cache: f => f }, '@supabase/supabase-js': {},
    '@/lib/markets/fairPrice': { PUBLIC_FAIR_PRICE_LEAGUES: ['I1'] },
    '@/lib/ledger/fairPriceQueries': { getUpcomingFairPriceFixtures: async () => [{ ...bologna, markets: rows }] },
    './pendingRadarSeals': { getPendingRadarSeals: async () => [old, { ...newer, selection: 'DRAW', best_bookmaker: 'private' }] },
  });
  const [f] = await getRadarFeed();
  assert.equal(f.rank, 0);
  assert.deepEqual(f.markets.map(m => m.tier), ['SEALED', 'SEALED', 'BELOW_FAIR']);
  assert.deepEqual(Object.keys(f.markets[0].seal).sort(), ['priorSealCount', 'sealEdgeStatus', 'sealedAgeHours', 'sealedAt']);
  assert.doesNotMatch(JSON.stringify(f), /best_bookmaker|best_odds|sealed_odds|sharp_open_odds|sharp_close_odds|bookmaker_offers|ev_pct|pick_id|linked_pick_id|"odds"/);
  assert.match(read('pipelines/scanner/fair_price_telemetry.py'), /RADAR_ALLOW_ODDSPAPI = False/);
  assert.match(read('src/lib/ledger/fairPriceQueries.ts'), /eq\('source_provider', 'the-odds-api'\)/);
});

test('all ten locales preserve keys, placeholders and UTF-8 scripts', () => {
  const keys = ['COMPRESSED', 'BELOW_FAIR', 'age', 'prior'];
  for (const l of ['en','id','es','fr','de','it','pt-br','th','tr','vi']) {
    const s = read(`src/i18n/messages/${l}.json`);
    const block = JSON.parse(s).radarSeal;
    assert.deepEqual(Object.keys(block), keys);
    assert.doesNotMatch(s, new RegExp('\\?{4}|shi' + 'nerva', 'i'));
    assert.doesNotMatch(JSON.stringify(block), /\uFFFD|\u00C3.|\u00C2\u00B7|\u00E2\u20AC|\u00E0\u00B8/);
    const placeholders = Object.values(block).map(v => v.match(/\{\w+\}/g) ?? []);
    assert.deepEqual(placeholders, [[], [], ['{hours}'], ['{count}']]);
    if (l === 'th') assert.match(block.age, /\p{Script=Thai}/u);
    if (['fr','tr','vi'].includes(l)) assert.match(block.age, /[^\x00-\x7F]/);
  }
});
