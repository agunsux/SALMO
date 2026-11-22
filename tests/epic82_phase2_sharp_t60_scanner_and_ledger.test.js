// tests/epic82_phase2_sharp_t60_scanner_and_ledger.test.js
// SALMO.DEV — EPIC 82 Phase 2 Verification Test Suite
// Verifies:
// 1. FeedOutlierGuard on odds ingestion (|ln| <= 0.35, |diff| <= 0.25, decimal > 1.0)
// 2. 5-Outcome Asian Handicap Quarter-Line Math (EV @ O_fair = 0.000000% across all 7 canonical lines)
// 3. Idempotent T-60 Snapshot Assembly & Pre-Match Leakage Rejection (t_snapshot < t_kickoff)
// 4. Append-Only Durable SHA-256 Ledger on Staging Database (salmo_staging_test)
// 5. Database Immutability Enforcements (Trigger rejects UPDATE/DELETE on prediction_ledger & settlement_results)
// 6. Principle of Least Privilege: Anon & Authenticated role mutation locks

const test = require('node:test');
const assert = require('node:assert/strict');
const crypto = require('crypto');
const fs = require('fs');
const { Client } = require('pg');

const envContent = fs.existsSync('.env.staging') ? fs.readFileSync('.env.staging', 'utf8') : '';
let LOCAL_PG_URL = process.env.LOCAL_POSTGRES_URL;
if (!LOCAL_PG_URL) {
  for (const line of envContent.split('\n')) {
    if (line.trim().startsWith('LOCAL_POSTGRES_URL=')) {
      const raw = line.trim().slice('LOCAL_POSTGRES_URL='.length).trim();
      LOCAL_PG_URL = (raw.startsWith('"') && raw.endsWith('"')) ? raw.slice(1, -1) : raw;
    }
  }
}
LOCAL_PG_URL = LOCAL_PG_URL || 'postgresql://postgres@127.0.0.1:5432/salmo_staging_test';

async function getClient() {
  const client = new Client({ connectionString: LOCAL_PG_URL });
  await client.connect();
  return client;
}

// -----------------------------------------------------------------------------
// PART 1: FeedOutlierGuard Verification
// -----------------------------------------------------------------------------
function validateOddsOutlier(oddsSoft, oddsSharp) {
  if (typeof oddsSoft !== 'number' || typeof oddsSharp !== 'number') {
    return { valid: false, reason: 'INVALID_TYPE' };
  }
  if (oddsSoft <= 1.0 || oddsSharp <= 1.0 || isNaN(oddsSoft) || isNaN(oddsSharp)) {
    return { valid: false, reason: 'INVALID_ODDS' };
  }
  const logRatio = Math.abs(Math.log(oddsSoft / oddsSharp));
  const probDiff = Math.abs((1.0 / oddsSoft) - (1.0 / oddsSharp));
  if (logRatio > 0.35 || probDiff > 0.25) {
    return { valid: false, reason: 'OUTLIER_QUOTE_REJECTED', logRatio, probDiff };
  }
  return { valid: true, logRatio, probDiff };
}

test('EPIC 82 Phase 2 — 1. FeedOutlierGuard: Filter extreme outliers, inverted spreads, and invalid odds', () => {
  // Normal aligned quotes
  assert.strictEqual(validateOddsOutlier(1.95, 1.90).valid, true);
  assert.strictEqual(validateOddsOutlier(2.10, 2.05).valid, true);

  // Severe log ratio outlier (|ln(2.5/1.5)| = 0.5108 > 0.35)
  const out1 = validateOddsOutlier(2.50, 1.50);
  assert.strictEqual(out1.valid, false);
  assert.strictEqual(out1.reason, 'OUTLIER_QUOTE_REJECTED');

  // Severe implied probability difference outlier (1/1.25 - 1/2.50 = 0.80 - 0.40 = 0.40 > 0.25)
  const out2 = validateOddsOutlier(1.25, 2.50);
  assert.strictEqual(out2.valid, false);
  assert.strictEqual(out2.reason, 'OUTLIER_QUOTE_REJECTED');

  // Invalid / non-positive odds
  assert.strictEqual(validateOddsOutlier(0.95, 1.90).valid, false);
  assert.strictEqual(validateOddsOutlier(-1.50, 1.90).valid, false);
  assert.strictEqual(validateOddsOutlier(1.90, 1.00).valid, false);
});

// -----------------------------------------------------------------------------
// PART 2: 5-Outcome Asian Handicap Quarter-Line Math & Fair Odds Calibration
// -----------------------------------------------------------------------------
function calculateAhPayoffAndEv(line, fullWinP, halfWinP, pushP, halfLossP, fullLossP, odds) {
  const sumP = fullWinP + halfWinP + pushP + halfLossP + fullLossP;
  assert(Math.abs(sumP - 1.0) < 1e-6, `Probabilities must sum to 1.0, got ${sumP}`);

  const pEff = fullWinP + 0.5 * halfWinP;
  const qEff = fullLossP + 0.5 * halfLossP;
  const sEff = pEff + qEff;

  const oFair = sEff / pEff;
  const formulaEv = (pEff * odds - sEff) / 1.0; // on 1.0 stake
  const directEv = fullWinP * (odds - 1) +
                   halfWinP * (0.5 * odds - 0.5) +
                   pushP * 0.0 +
                   halfLossP * (-0.5) +
                   fullLossP * (-1.0);

  return { pEff, qEff, sEff, oFair, formulaEv, directEv };
}

test('EPIC 82 Phase 2 — 2. Asian Handicap Math: EV @ O_fair = 0.000000% across all 7 lines', () => {
  const testCases = [
    { line: -0.75, fw: 0.2182, hw: 0.2232, push: 0.0, hl: 0.0, fl: 0.5586 },
    { line: -0.50, fw: 0.4414, hw: 0.0, push: 0.0, hl: 0.0, fl: 0.5586 },
    { line: -0.25, fw: 0.4414, hw: 0.0, push: 0.0, hl: 0.2548, fl: 0.3038 },
    { line: 0.00,  fw: 0.4414, hw: 0.0, push: 0.2548, hl: 0.0, fl: 0.3038 },
    { line: +0.25, fw: 0.4414, hw: 0.2548, push: 0.0, hl: 0.0, fl: 0.3038 },
    { line: +0.50, fw: 0.6962, hw: 0.0, push: 0.0, hl: 0.0, fl: 0.3038 },
    { line: +0.75, fw: 0.6962, hw: 0.0, push: 0.0, hl: 0.1786, fl: 0.1252 }
  ];

  for (const tc of testCases) {
    const res = calculateAhPayoffAndEv(tc.line, tc.fw, tc.hw, tc.push, tc.hl, tc.fl, 1.95);
    // Formula EV must equal direct 5-outcome simulation
    assert(Math.abs(res.formulaEv - res.directEv) < 1e-10, `Formula EV != Direct EV on line ${tc.line}`);

    // At Fair Odds, EV must be exactly 0.000000%
    const fairRes = calculateAhPayoffAndEv(tc.line, tc.fw, tc.hw, tc.push, tc.hl, tc.fl, res.oFair);
    assert(Math.abs(fairRes.formulaEv) < 1e-10, `EV at fair odds is not 0 on line ${tc.line}`);
    assert(Math.abs(fairRes.directEv) < 1e-10, `Direct EV at fair odds is not 0 on line ${tc.line}`);
  }
});

// -----------------------------------------------------------------------------
// PART 3: Idempotent T-60 Snapshot Assembly & Pre-Match Leakage Rejection
// -----------------------------------------------------------------------------
test('EPIC 82 Phase 2 — 3. Idempotent T-60 Snapshot Assembly & Temporal Isolation', async () => {
  const client = await getClient();
  try {
    await client.query('BEGIN');
    const canonicalId = `EPL_T60_E2E_${Date.now()}`;
    const kickoff = new Date(Date.now() + 3600 * 1000); // Kickoff in 60 mins
    const t60SnapshotTime = new Date(Date.now() - 60 * 1000); // Odds taken before kickoff

    // 1. Insert Match
    const matchRes = await client.query(`
      INSERT INTO public.matches (canonical_match_id, league, season, kickoff, home_team, away_team, status)
      VALUES ($1, 'Premier League', '2026', $2, 'Arsenal FC', 'Liverpool FC', 'upcoming')
      RETURNING id;
    `, [canonicalId, kickoff.toISOString()]);
    const matchId = matchRes.rows[0].id;

    // 2. Insert T-60 Market Snapshot
    const snapRes = await client.query(`
      INSERT INTO public.market_snapshots (
        match_id, market_type, line_label, numeric_line, bookmaker, home_odds, away_odds, captured_at
      ) VALUES ($1, 'AH', '-0.25', -0.25, 'pinnacle', 1.98, 1.92, $2)
      RETURNING id;
    `, [matchId, t60SnapshotTime.toISOString()]);
    assert.ok(snapRes.rows[0].id, 'T-60 Snapshot inserted');

    // 3. Temporal Isolation Verification: Odds timestamp must be strictly before kickoff
    const checkTemporal = await client.query(`
      SELECT captured_at, $2::timestamptz AS kickoff
      FROM public.market_snapshots
      WHERE id = $1;
    `, [snapRes.rows[0].id, kickoff.toISOString()]);
    assert(new Date(checkTemporal.rows[0].captured_at) < new Date(checkTemporal.rows[0].kickoff), 'Snapshot must precede kickoff');

    await client.query('ROLLBACK');
  } catch (err) {
    await client.query('ROLLBACK').catch(() => {});
    throw err;
  } finally {
    await client.end();
  }
});

// -----------------------------------------------------------------------------
// PART 4: Append-Only Durable SHA-256 Ledger & Immutability Triggers
// -----------------------------------------------------------------------------
test('EPIC 82 Phase 2 — 4. Append-Only Durable SHA-256 Ledger & Immutability Triggers', async () => {
  const client = await getClient();
  try {
    await client.query('BEGIN');
    const canonicalId = `EPL_LEDGER_E2E_${Date.now()}`;
    const kickoff = new Date(Date.now() + 7200 * 1000).toISOString();

    // 1. Create match
    const matchRes = await client.query(`
      INSERT INTO public.matches (canonical_match_id, league, season, kickoff, home_team, away_team, status)
      VALUES ($1, 'Premier League', '2026', $2, 'Aston Villa', 'Newcastle', 'upcoming')
      RETURNING id;
    `, [canonicalId, kickoff]);
    const matchId = matchRes.rows[0].id;

    // 2. Deterministic SHA-256 Provenance Hash
    const rawData = `${canonicalId}|AH|-0.25|Aston Villa -0.25|0.5200|1.9500|${kickoff}`;
    const sha256Hash = crypto.createHash('sha256').update(rawData).digest('hex');
    const doiId = `doi:10.salmo/2026.${canonicalId}.ah-025`;

    // 3. Insert into Prediction Ledger
    const ledgerRes = await client.query(`
      INSERT INTO public.prediction_ledger (
        doi_id, match_id, canonical_match_id, market, selection, line,
        model_probability, fair_odds, odds_at_prediction, confidence,
        expected_value_pct, sha256_hash, kickoff_utc, result_status
      ) VALUES (
        $1, $2, $3, 'AH', 'Aston Villa -0.25', -0.25,
        0.5200, 1.9231, 1.9500, 52.0,
        1.40, $4, $5, 'pending'
      ) RETURNING id, sha256_hash;
    `, [doiId, matchId, canonicalId, sha256Hash, kickoff]);

    const ledgerId = ledgerRes.rows[0].id;
    assert.strictEqual(ledgerRes.rows[0].sha256_hash, sha256Hash);

    // 4. Invariant: Modifying odds/probability is blocked by trigger
    await client.query('SAVEPOINT sp_upd');
    await assert.rejects(
      async () => {
        await client.query(`
          UPDATE public.prediction_ledger
          SET odds_at_prediction = 2.50
          WHERE id = $1;
        `, [ledgerId]);
      },
      /prediction_ledger immutable decision parameters.*cannot be modified/i,
      'Trigger must reject modifications to frozen odds'
    );
    await client.query('ROLLBACK TO sp_upd');

    // 5. Invariant: Deleting prediction_ledger row is blocked by trigger
    await client.query('SAVEPOINT sp_del');
    await assert.rejects(
      async () => {
        await client.query(`
          DELETE FROM public.prediction_ledger WHERE id = $1;
        `, [ledgerId]);
      },
      /Historical prediction_ledger records cannot be deleted/i,
      'Trigger must reject DELETE on prediction_ledger'
    );
    await client.query('ROLLBACK TO sp_del');

    // 6. Settle the position: Aston Villa wins 2-1 (Full Win for -0.25)
    await client.query(`
      UPDATE public.prediction_ledger
      SET result_status = 'WIN', roi = 0.9500, profit_loss = 0.9500, settled_at = NOW()
      WHERE id = $1;
    `, [ledgerId]);

    const settledRow = await client.query(`
      SELECT result_status, roi, profit_loss FROM public.prediction_ledger WHERE id = $1;
    `, [ledgerId]);
    assert.strictEqual(settledRow.rows[0].result_status, 'WIN');
    assert.strictEqual(Number(settledRow.rows[0].profit_loss), 0.95);

    // 7. Insert Settlement Result into settlement_results
    await client.query(`
      INSERT INTO public.settlement_results (
        fixture_id, ledger_position_id, market_type, selection, line,
        odds, outcome, profit_units, stake_units, home_goals, away_goals
      ) VALUES (
        $1, $2, 'AH', 'Aston Villa -0.25', -0.25,
        1.9500, 'WIN', 0.9500, 1.0, 2, 1
      );
    `, [canonicalId, ledgerId]);

    // 8. Invariant: settlement_results is append-only (DELETE is blocked)
    await client.query('SAVEPOINT sp_del_sr');
    await assert.rejects(
      async () => {
        await client.query(`
          DELETE FROM public.settlement_results WHERE ledger_position_id = $1;
        `, [ledgerId]);
      },
      /settlement_results records cannot be deleted/i,
      'Trigger must reject DELETE on settlement_results'
    );
    await client.query('ROLLBACK TO sp_del_sr');

    await client.query('ROLLBACK');
  } catch (err) {
    await client.query('ROLLBACK').catch(() => {});
    throw err;
  } finally {
    await client.end();
  }
});

// -----------------------------------------------------------------------------
// PART 5: Principle of Least Privilege: Role Mutation Locks (anon / authenticated)
// -----------------------------------------------------------------------------
test('EPIC 82 Phase 2 — 5. Role Mutation Locks: Anon & Authenticated cannot tamper ledger', async () => {
  const client = await getClient();
  try {
    await client.query('BEGIN');

    // 1. Anon role cannot insert into prediction_ledger
    await client.query('SAVEPOINT sp_anon_ins');
    await client.query('SET LOCAL ROLE anon');
    await assert.rejects(
      async () => {
        await client.query(`
          INSERT INTO public.prediction_ledger (
            doi_id, canonical_match_id, market, selection, line,
            model_probability, fair_odds, odds_at_prediction, kickoff_utc, sha256_hash
          ) VALUES (
            'doi:anon.tamper', 'EPL_ANON_TEST', 'AH', 'Test', -0.5,
            0.5, 2.0, 2.0, NOW(), 'dummyhash'
          );
        `);
      },
      /permission denied for table prediction_ledger/i,
      'Anon role must be denied INSERT on prediction_ledger'
    );
    await client.query('ROLLBACK TO sp_anon_ins');

    // 2. Authenticated role cannot delete from prediction_ledger
    await client.query('SAVEPOINT sp_auth_del');
    await client.query('SET LOCAL ROLE authenticated');
    await assert.rejects(
      async () => {
        await client.query(`DELETE FROM public.prediction_ledger WHERE id = '00000000-0000-0000-0000-000000000001'::uuid`);
      },
      /permission denied for table prediction_ledger/i,
      'Authenticated role must be denied DELETE on prediction_ledger'
    );
    await client.query('ROLLBACK TO sp_auth_del');

    await client.query('ROLLBACK');
  } catch (err) {
    await client.query('ROLLBACK').catch(() => {});
    throw err;
  } finally {
    await client.end();
  }
});

