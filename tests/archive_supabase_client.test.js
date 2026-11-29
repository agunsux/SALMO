// tests/archive_supabase_client.test.js
// SALMO / HandicapLab — TypeScript Read-Only Archive Repository & LeakageGuard Tests

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const ts = require('typescript');

require.extensions['.ts'] = function (module, filename) {
  const content = fs.readFileSync(filename, 'utf8');
  const compiled = ts.transpileModule(content, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
    },
  });
  module._compile(compiled.outputText, filename);
};

const {
  SupabaseArchiveRepository,
  LeakageGuardError,
  getArchivePool,
  closeArchivePool,
  settleAsianHandicap,
  calculateAhProfit,
} = require('../src/lib/archive/supabaseArchiveClient.ts');

function makeDbRow(overrides = {}) {
  return {
    match_uid: 'uid_' + Math.random().toString(16).slice(2, 10),
    league_code: 'E0',
    season_code: '2526',
    match_date: '2025-10-01',
    kickoff_utc: '2025-10-01T15:00:00.000Z',
    home_team_id: 'eng_arsenal',
    away_team_id: 'eng_chelsea',
    home_team_name: 'Arsenal',
    away_team_name: 'Chelsea',
    home_goals: 2,
    away_goals: 1,
    ht_home_goals: 1,
    ht_away_goals: 0,
    outcome_1x2: 'H',
    btts_yes: true,
    over_25: true,
    goal_diff: 1,
    home_xg: '1.85',
    away_xg: '0.92',
    home_npxg: '1.85',
    away_npxg: '0.92',
    home_shots: 16,
    away_shots: 8,
    home_sot: 6,
    away_sot: 3,
    home_ppda: '8.400',
    away_ppda: '11.200',
    home_deep: 9,
    away_deep: 4,
    pin_open_h: '1.80',
    pin_open_d: '3.75',
    pin_open_a: '4.60',
    pin_close_h: '1.75',
    pin_close_d: '3.85',
    pin_close_a: '4.90',
    pin_open_over25: '1.85',
    pin_open_under25: '2.05',
    pin_close_over25: '1.82',
    pin_close_under25: '2.09',
    ah_line_open: '-0.75',
    pin_open_ah_home: '2.02',
    pin_open_ah_away: '1.90',
    ah_line_close: '-0.75',
    pin_close_ah_home: '1.98',
    pin_close_ah_away: '1.94',
    pin_open_prob_h: '0.542000',
    pin_open_prob_d: '0.256000',
    pin_open_prob_a: '0.202000',
    pin_close_prob_h: '0.558000',
    pin_close_prob_d: '0.250000',
    pin_close_prob_a: '0.192000',
    pin_open_prob_over25: '0.528000',
    pin_open_prob_under25: '0.472000',
    pin_close_prob_over25: '0.536000',
    pin_close_prob_under25: '0.464000',
    pin_open_prob_ah_home: '0.484000',
    pin_open_prob_ah_away: '0.516000',
    pin_close_prob_ah_home: '0.495000',
    pin_close_prob_ah_away: '0.505000',
    pin_overround_1x2_close: '1.03524',
    pin_overround_ou25_close: '1.02792',
    pin_overround_ah_close: '1.02051',
    has_pinnacle_close: true,
    has_xg: true,
    understat_match_id: 22101,
    updated_at: '2025-10-02T00:00:00.000Z',
    ...overrides,
  };
}

test('Archive TS — 1. getTeamPointInTimeHistory enforces strict SQL match_date < $beforeDate', async () => {
  const captured = [];
  const stubDb = {
    async query(sql, params) {
      captured.push({ sql, params });
      return {
        rows: [
          // Returned DESC by SQL; repository reverses to chronological ASC
          makeDbRow({ match_uid: 'm2', match_date: '2025-10-15', home_team_id: 'eng_liverpool', away_team_id: 'eng_arsenal', home_goals: 1, away_goals: 1 }),
          makeDbRow({ match_uid: 'm1', match_date: '2025-10-01', home_team_id: 'eng_arsenal', away_team_id: 'eng_chelsea', home_goals: 2, away_goals: 1 }),
        ],
      };
    },
  };

  const repo = new SupabaseArchiveRepository(stubDb);
  const hist = await repo.getTeamPointInTimeHistory('eng_arsenal', {
    beforeDate: '2025-10-20',
    limit: 5,
  });

  assert.strictEqual(captured.length, 1);
  assert.match(captured[0].sql, /match_date\s*<\s*\$2::date/i);
  assert.deepStrictEqual(captured[0].params, ['eng_arsenal', '2025-10-20', 5]);
  assert.strictEqual(hist.length, 2);
  assert.strictEqual(hist[0].matchDate, '2025-10-01');
  assert.strictEqual(hist[0].isHome, true);
  assert.strictEqual(hist[0].points, 3);
  assert.strictEqual(hist[1].matchDate, '2025-10-15');
  assert.strictEqual(hist[1].isHome, false);
  assert.strictEqual(hist[1].points, 1);
});

test('Archive TS — 2. LeakageGuard rejects missing/invalid beforeDate and catches leaked rows', async () => {
  const rogueDb = {
    async query() {
      // Simulate a misbehaving DB returning a match ON or AFTER beforeDate
      return {
        rows: [makeDbRow({ match_uid: 'leaked_row', match_date: '2025-10-20' })],
      };
    },
  };
  const repo = new SupabaseArchiveRepository(rogueDb);

  await assert.rejects(
    async () => repo.getTeamPointInTimeHistory('eng_arsenal', { beforeDate: '' }),
    LeakageGuardError
  );

  await assert.rejects(
    async () => repo.getTeamPointInTimeHistory('eng_arsenal', { beforeDate: '2025/10/20' }),
    LeakageGuardError
  );

  await assert.rejects(
    async () => repo.getTeamPointInTimeHistory('eng_arsenal', { beforeDate: '2025-10-20' }),
    LeakageGuardError
  );
});

test('Archive TS — 3. getWalkForwardSplit enforces causal train (< split) vs validation (>= split)', async () => {
  const stubDb = {
    async query(sql, params) {
      if (sql.includes('match_date <')) {
        return {
          rows: [
            makeDbRow({ match_uid: 'train_1', match_date: '2025-09-01' }),
            makeDbRow({ match_uid: 'train_2', match_date: '2025-12-31' }),
          ],
        };
      }
      return {
        rows: [
          makeDbRow({ match_uid: 'val_1', match_date: '2026-01-01' }),
          makeDbRow({ match_uid: 'val_2', match_date: '2026-02-15' }),
        ],
      };
    },
  };

  const repo = new SupabaseArchiveRepository(stubDb);
  const split = await repo.getWalkForwardSplit('E0', '2026-01-01', { requirePinnacleClose: true });

  assert.strictEqual(split.train.length, 2);
  assert.strictEqual(split.validation.length, 2);
  assert.ok(split.train.every((m) => m.matchDate < '2026-01-01'));
  assert.ok(split.validation.every((m) => m.matchDate >= '2026-01-01'));
});

test('Archive TS — 4. settleAsianHandicap supports quarter, half, and full lines identically to Python/SQL', () => {
  assert.deepStrictEqual(settleAsianHandicap(1, 1, -0.25, 'home'), { outcome: 'HALF_LOSS', pnlMultiplier: -0.5 });
  assert.deepStrictEqual(settleAsianHandicap(1, 1, +0.25, 'away'), { outcome: 'HALF_WIN', pnlMultiplier: 0.5 });
  assert.deepStrictEqual(settleAsianHandicap(2, 1, -0.75, 'home'), { outcome: 'HALF_WIN', pnlMultiplier: 0.5 });
  assert.deepStrictEqual(settleAsianHandicap(2, 1, +0.75, 'away'), { outcome: 'HALF_LOSS', pnlMultiplier: -0.5 });
  assert.deepStrictEqual(settleAsianHandicap(1, 1, 0.0, 'home'), { outcome: 'PUSH', pnlMultiplier: 0.0 });
  assert.deepStrictEqual(settleAsianHandicap(2, 0, -0.75, 'home'), { outcome: 'WIN', pnlMultiplier: 1.0 });
  assert.strictEqual(calculateAhProfit('HALF_WIN', 1.96), 0.48);
  assert.strictEqual(calculateAhProfit('HALF_LOSS', 1.96), -0.5);
});

const HAS_ARCHIVE_DB = Boolean(process.env.SUPABASE_DB_URL);

test('Archive PG E2E — 5. RLS enabled on all 9 archive tables, anon/authenticated denied, service_role allowed', { skip: !HAS_ARCHIVE_DB }, async () => {
  const pool = getArchivePool();
  const client = await pool.connect();
  try {
    const rlsRes = await client.query(`
      SELECT c.relname, c.relrowsecurity
      FROM pg_class c
      JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE n.nspname = 'archive' AND c.relkind = 'r'
      ORDER BY c.relname;
    `);
    assert.strictEqual(rlsRes.rows.length, 9, 'Expected 9 tables in archive schema (including backtest_runs)');
    for (const row of rlsRes.rows) {
      assert.strictEqual(row.relrowsecurity, true, `RLS must be enabled on archive.${row.relname}`);
    }

    for (const role of ['anon', 'authenticated']) {
      for (const tbl of ['archive.matches_canonical', 'archive.backtest_runs']) {
        await client.query('BEGIN');
        try {
          await client.query(`SET LOCAL ROLE ${role}`);
          await assert.rejects(
            () => client.query(`SELECT COUNT(*) FROM ${tbl}`),
            /permission denied/i,
            `${role} must be denied SELECT on ${tbl}`
          );
        } finally {
          await client.query('ROLLBACK');
        }
      }
    }

    await client.query('BEGIN');
    await client.query('SET LOCAL ROLE service_role');
    const srMc = await client.query('SELECT COUNT(*)::int AS cnt FROM archive.matches_canonical');
    assert.ok(srMc.rows[0].cnt >= 380, 'service_role must read canonical matches');
    const srView = await client.query('SELECT COUNT(*)::int AS cnt FROM archive.v_matches_pinnacle_devigged');
    assert.ok(srView.rows[0].cnt > 0, 'service_role must read devigged view');
    const srSharpView = await client.query('SELECT COUNT(*)::int AS cnt FROM archive.v_matches_sharp_devigged');
    assert.ok(srSharpView.rows[0].cnt >= srView.rows[0].cnt, 'service_role must read unified sharp devigged view');
    await client.query('ROLLBACK');
  } finally {
    client.release();
  }
});

test('Archive PG E2E — 6. SQL settle_asian_handicap, PIT view causality, and TS repository against live PG16', { skip: !HAS_ARCHIVE_DB }, async () => {
  const pool = getArchivePool();
  try {
    // 1. SQL settle_asian_handicap quarter lines
    const ah1 = await pool.query("SELECT * FROM archive.settle_asian_handicap(1, 1, -0.25, 'home')");
    assert.strictEqual(ah1.rows[0].outcome, 'HALF_LOSS');
    assert.strictEqual(Number(ah1.rows[0].pnl_multiplier), -0.5);

    const ah2 = await pool.query("SELECT * FROM archive.settle_asian_handicap(2, 1, -0.75, 'home')");
    assert.strictEqual(ah2.rows[0].outcome, 'HALF_WIN');
    assert.strictEqual(Number(ah2.rows[0].pnl_multiplier), 0.5);

    // 2. Strictly causal rolling windows in archive.v_team_match_history_pit (earliest match has 0 prior games)
    const pitRes = await pool.query(`
      SELECT season_code, match_date, goals_for, prior_matches_played, pit_rolling5_gf
      FROM archive.v_team_match_history_pit
      WHERE team_id = 'eng_arsenal'
      ORDER BY match_date ASC, kickoff_utc ASC NULLS LAST, match_uid ASC
      LIMIT 6;
    `);
    assert.strictEqual(pitRes.rows.length, 6);
    assert.strictEqual(Number(pitRes.rows[0].prior_matches_played), 0);
    assert.strictEqual(pitRes.rows[0].pit_rolling5_gf, null, 'First match must have NULL rolling5 (zero look-ahead)');
    const expectedAvg5 = pitRes.rows.slice(0, 5).reduce((sum, r) => sum + Number(r.goals_for), 0) / 5;
    assert.ok(
      Math.abs(Number(pitRes.rows[5].pit_rolling5_gf) - expectedAvg5) < 1e-3,
      `MD6 rolling5 (${pitRes.rows[5].pit_rolling5_gf}) must equal exact mean of MD1..MD5 (${expectedAvg5})`
    );

    // 3. End-to-end TypeScript SupabaseArchiveRepository against live PG16
    const repo = new SupabaseArchiveRepository(pool);
    const leagues = await repo.getLeagues();
    assert.strictEqual(leagues.length, 16);

    const e0Pin = await repo.getHistoricalMatchesByLeague('E0', {
      seasons: ['2526'],
      requirePinnacleClose: true,
    });
    assert.strictEqual(e0Pin.length, 210);
    assert.ok(e0Pin.every((m) => m.hasPinnacleClose));

    const e0Sharp = await repo.getHistoricalMatchesByLeague('E0', {
      seasons: ['2526'],
      requireSharpClose: true,
    });
    assert.strictEqual(e0Sharp.length, 380);
    assert.ok(e0Sharp.every((m) => m.hasSharpClose));

    const split = await repo.getWalkForwardSplit('E0', '2026-01-01', { seasons: ['2526'] });
    assert.strictEqual(split.train.length + split.validation.length, 380);
    assert.ok(split.train.every((m) => m.matchDate < '2026-01-01'));
    assert.ok(split.validation.every((m) => m.matchDate >= '2026-01-01'));

    const arsenalPit = await repo.getTeamPointInTimeHistory('eng_arsenal', {
      beforeDate: '2026-01-01',
      limit: 5,
    });
    assert.strictEqual(arsenalPit.length, 5);
    assert.ok(arsenalPit.every((m) => m.matchDate < '2026-01-01'));
  } finally {
    await closeArchivePool();
  }
});

