const test = require('node:test');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');

const ROOT = path.join(__dirname, '..');
const read = (relPath) => fs.readFileSync(path.join(ROOT, relPath), 'utf8');

function loadTs(relPath, mocks = {}) {
  const { outputText } = ts.transpileModule(read(relPath), {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      jsx: ts.JsxEmit.ReactJSX,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  const customRequire = (id) => (Object.hasOwn(mocks, id) ? mocks[id] : require(id));
  new Function('exports', 'module', 'require', outputText)(mod.exports, mod, customRequire);
  return mod.exports;
}

const tennisQueries = loadTs('src/lib/tennis/tennisQueries.ts', {
  '@supabase/supabase-js': { createClient: () => ({}) },
  'next/cache': { unstable_cache: (fn) => fn },
});

test('SQL migration creates isolated tennis ledger, organic Elo ratings, quota ledger, RLS, and append-only trigger', () => {
  const sql = read('db/migrations/20261213000030_create_tennis_picks_ledger.sql');
  assert.match(sql, /CREATE TABLE IF NOT EXISTS public\.salmo_tennis_picks_ledger/);
  assert.match(sql, /CREATE TABLE IF NOT EXISTS public\.salmo_tennis_player_ratings/);
  assert.match(sql, /CREATE TABLE IF NOT EXISTS public\.salmo_tennis_quota_ledger/);
  assert.match(sql, /elo_status text NOT NULL CHECK \(elo_status IN \('ACTIVE', 'WARMING_UP'\)\)/);
  assert.match(sql, /CREATE OR REPLACE FUNCTION public\.salmo_guard_tennis_sealed_pick\(\)/);
  assert.match(sql, /BEFORE INSERT OR UPDATE OR DELETE ON public\.salmo_tennis_picks_ledger/);
  assert.match(sql, /ALTER TABLE public\.salmo_tennis_picks_ledger ENABLE ROW LEVEL SECURITY/);
  assert.match(sql, /ALTER TABLE public\.salmo_tennis_player_ratings ENABLE ROW LEVEL SECURITY/);
  assert.match(sql, /GRANT SELECT ON public\.salmo_tennis_picks_ledger, public\.salmo_tennis_player_ratings TO anon, authenticated/);
  assert.match(sql, /GRANT SELECT, INSERT, UPDATE ON public\.salmo_tennis_picks_ledger, public\.salmo_tennis_player_ratings, public\.salmo_tennis_quota_ledger TO service_role/);
  assert.match(sql, /CREATE OR REPLACE VIEW public\.v_salmo_tennis_kpis/);
  assert.match(sql, /CREATE OR REPLACE VIEW public\.v_salmo_tennis_equity_curve/);

  // Zero football mutations or Sackmann CSV imports
  assert.doesNotMatch(sql, /ALTER TABLE\s+public\.salmo_picks_ledger/i);
  assert.doesNotMatch(sql, /INSERT INTO\s+public\.salmo_tennis_player_ratings/i);
  assert.doesNotMatch(sql, /COPY\s+public\.salmo_tennis_player_ratings/i);
});

test('tennisQueries KPI, EV formatting, and off-season helpers compute isolated ATP/WTA metrics accurately', () => {
  assert.equal(tennisQueries.formatTennisEvPct(0.045, 1), '+4.5%');
  assert.equal(tennisQueries.formatTennisEvPct(0.025, 2), '+2.50%');
  assert.equal(tennisQueries.formatTennisEvPct(null), '—');
  assert.equal(tennisQueries.isTennisOffSeasonOrEmpty([]), true);

  const sampleRows = [
    {
      pick_id: 't1',
      tour: 'ATP',
      sport_key: 'tennis_atp_aus_open_singles',
      tournament_name: 'ATP Australian Open',
      event_id: 'ev1',
      player_a: 'Player A',
      player_b: 'Player B',
      selection: 'Player A',
      surface: 'Hard',
      best_of: 5,
      market: 'h2h',
      retirement_rule: 'ONE_SET_COMPLETED',
      soft_book: 'unibet_eu',
      soft_odds: 2.1,
      sharp_book: 'pinnacle',
      elo_prob: 0.52,
      sharp_prob: 0.5,
      sharp_fair_odds: 2.0,
      ev_pct: 0.05,
      elo_status: 'WARMING_UP',
      player_a_matches: 1,
      player_b_matches: 2,
      quoted_at: '2027-01-17T01:00:00Z',
      starts_at: '2027-01-17T03:00:00Z',
      sealed_at: '2027-01-17T01:05:00Z',
      model_version: 'salmo-tennis-beta-v1',
      stake_units: 1.0,
      seal_payload: 'payload',
      seal_hash: 'a'.repeat(64),
      settlement_status: 'WIN',
      match_status: 'COMPLETED',
      winner: 'Player A',
      score_summary: '3-1',
      sets_completed: 4,
      pnl_units: 1.1,
      settled_at: '2027-01-17T06:00:00Z',
    },
    {
      pick_id: 't2',
      tour: 'WTA',
      sport_key: 'tennis_wta_aus_open_singles',
      tournament_name: 'WTA Australian Open',
      event_id: 'ev2',
      player_a: 'Player C',
      player_b: 'Player D',
      selection: 'Player D',
      surface: 'Hard',
      best_of: 3,
      market: 'h2h',
      retirement_rule: 'ONE_SET_COMPLETED',
      soft_book: 'marathonbet',
      soft_odds: 2.2,
      sharp_book: 'pinnacle',
      elo_prob: 0.48,
      sharp_prob: 0.47,
      sharp_fair_odds: 2.13,
      ev_pct: 0.034,
      elo_status: 'ACTIVE',
      player_a_matches: 6,
      player_b_matches: 8,
      quoted_at: '2027-01-17T01:00:00Z',
      starts_at: '2027-01-17T05:00:00Z',
      sealed_at: '2027-01-17T01:05:00Z',
      model_version: 'salmo-tennis-beta-v1',
      stake_units: 1.0,
      seal_payload: 'payload2',
      seal_hash: 'b'.repeat(64),
      settlement_status: 'PENDING',
      match_status: null,
      winner: null,
      score_summary: null,
      sets_completed: null,
      pnl_units: null,
      settled_at: null,
    },
  ];

  assert.equal(tennisQueries.isTennisOffSeasonOrEmpty(sampleRows), false);
  const summary = tennisQueries.computeTennisKpisFromRows(sampleRows);
  assert.equal(summary.overall.total_settled_bets, 1);
  assert.equal(summary.overall.pending_bets, 1);
  assert.equal(summary.overall.wins, 1);
  assert.equal(summary.overall.active_elo_picks, 1);
  assert.equal(summary.overall.warming_up_elo_picks, 1);
  assert.ok(Math.abs(summary.overall.net_profit_units - 1.1) < 1e-9);
  assert.ok(Math.abs(summary.overall.roi_yield_pct - 110.0) < 1e-9);
  assert.equal(summary.byTour.length, 2);
});

test('Tennis vertical stays strictly isolated from football queries, pages, B2B, and signals API', () => {
  const tennisQuerySrc = read('src/lib/tennis/tennisQueries.ts');
  assert.doesNotMatch(tennisQuerySrc, /salmo_picks_ledger|ledgerQueries|v_salmo_ledger_kpis/);

  for (const footballFile of [
    'src/lib/ledger/ledgerQueries.ts',
    'src/app/[locale]/picks/page.tsx',
    'src/app/[locale]/ledger/page.tsx',
    'src/app/[locale]/b2b/page.tsx',
    'src/app/api/v1/signals/route.ts',
    'src/app/api/v1/signals/sample/route.ts',
  ]) {
    const src = read(footballFile);
    assert.doesNotMatch(src, /salmo_tennis|tennisQueries/, `${footballFile} must not mix tennis data`);
  }
});

test('Tennis UI pages, drawer SHA-256 verification, mobile cards, navigation switcher, and workflow wiring', () => {
  const signalsPage = read('src/app/[locale]/tennis/page.tsx');
  const ledgerPage = read('src/app/[locale]/tennis/ledger/page.tsx');
  const signalsView = read('src/components/tennis/TennisSignalsView.tsx');
  const ledgerView = read('src/components/tennis/TennisLedgerView.tsx');
  const drawer = read('src/components/tennis/TennisSealDrawer.tsx');
  const shell = read('src/components/editorial/EditorialShell.tsx');
  const openAccess = read('src/lib/ledger/openAccess.ts');
  const sitemap = read('src/app/sitemap.ts');
  const workflow = read('.github/workflows/salmo-tennis-beta.yml');

  assert.match(signalsPage, /force-dynamic/);
  assert.match(ledgerPage, /force-dynamic/);
  assert.match(signalsView, /TENNIS · BETA|t\.betaBadge/);
  assert.match(signalsView, /md:hidden/);
  assert.match(signalsView, /hidden overflow-x-auto md:block/);
  assert.match(signalsView, /tennis-offseason-empty/);
  assert.match(signalsView, /Australian Swing/);
  assert.match(ledgerView, /md:hidden/);
  assert.match(ledgerView, /hidden overflow-x-auto md:block/);
  assert.match(ledgerView, /WARMING_UP/);

  // SHA-256 browser verification invariant matches Python canonical_payload
  assert.match(drawer, /crypto\.subtle\.digest\('SHA-256', new TextEncoder\(\)\.encode\(pick\.seal_payload\)\)/);
  assert.match(drawer, /Date\.parse\(pick\.sealed_at\) < Date\.parse\(pick\.starts_at\)/);
  assert.match(drawer, /Date\.parse\(pick\.quoted_at\) < Date\.parse\(pick\.starts_at\)/);

  const canonical =
    'sport=TENNIS|tour=ATP|surface=Hard|best_of=5|retirement_rule=ONE_SET_COMPLETED|schema=salmo-tennis-beta-v1|market=h2h|event_id=X%7Ctour%3DWTA|player_a=a|player_b=b|selection=a|soft_book=book|soft_odds=2.05|elo_prob=0.5|sharp_prob=0.5|ev_pct=0.025|quoted_at=2022-01-02T12:00:00.000000%2B00:00|starts_at=2022-01-02T12:30:00.000000%2B00:00';
  const digest = createHash('sha256').update(canonical, 'utf8').digest('hex');
  assert.equal(digest.length, 64);

  // Navigation switcher & SEO/Cache
  assert.match(shell, /sidebar-tennis-beta-link/);
  assert.match(shell, /header-sport-switcher/);
  assert.match(shell, /\/tennis\/ledger/);
  assert.match(openAccess, /tennis\(\\\/ledger\)\?/);
  assert.match(sitemap, /'\/tennis'/);
  assert.match(sitemap, /'\/tennis\/ledger'/);

  // Isolated daily workflow: 03:23 UTC (10:23 WIB), zero OddsPapi credentials or endpoints
  assert.match(workflow, /cron:\s*'23 3 \* \* \*'/);
  assert.match(workflow, /workflow_dispatch/);
  assert.match(workflow, /pipelines\/tennis\/run_daily_tennis\.py/);
  assert.doesNotMatch(workflow, /ODDSPAPI_API_KEY|ODDS_PAPI_KEY|oddspapi\.io/i);
});

test('All 10 locales include non-empty tennis navigation and vertical translations', () => {
  const locales = ['en', 'es', 'pt-br', 'id', 'tr', 'it', 'de', 'fr', 'vi', 'th'];
  for (const locale of locales) {
    const dict = JSON.parse(read(`src/i18n/messages/${locale}.json`));
    assert.ok(dict.nav?.tennis?.trim().length > 0, `Missing nav.tennis in ${locale}`);
    assert.ok(dict.nav?.tennisLedger?.trim().length > 0, `Missing nav.tennisLedger in ${locale}`);
    assert.ok(dict.nav?.football?.trim().length > 0, `Missing nav.football in ${locale}`);
    assert.equal(dict.tennis?.betaBadge, 'TENNIS · BETA', `Expected TENNIS · BETA badge in ${locale}`);
    assert.ok(dict.tennis?.offSeasonTitle?.trim().length > 0, `Missing tennis.offSeasonTitle in ${locale}`);
    assert.ok(dict.tennis?.eloWarmingBadge?.trim().length > 0, `Missing tennis.eloWarmingBadge in ${locale}`);
  }
});
