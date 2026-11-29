// scripts/db/setup_ci_test_db.js
// SALMO.DEV — CI & Local Test Database Provisioner
// Initializes isolated test database (salmo_test) on PostgreSQL 16.
// Applies fresh database bootstrap, configures RLS test roles, and validates readiness.
//
// STRICT SAFETY INVARIANTS:
// 1. Explicitly restricted to allow-listed test databases ('salmo_test', 'salmo_ci_test').
// 2. Host strictly enforced to loopback (127.0.0.1 / localhost).
// 3. Complete rejection of production hosts, poolers, and Supabase URLs.
// 4. Prohibited from running in production environment.

const fs = require('fs');
const path = require('path');
const { Client } = require('pg');

const ALLOWED_TEST_DATABASES = Object.freeze(['salmo_test', 'salmo_ci_test']);
const ALLOWED_LOCAL_HOSTS = Object.freeze(['127.0.0.1', 'localhost']);
const KNOWN_PROD_REF = 'rgkrfzxipkrwqccfuqfq';
const KNOWN_PROD_HOST = 'rgkrfzxipkrwqccfuqfq.supabase.co';

function validateSafetyPreconditions(host, port, dbName) {
  // 1. Enforce local loopback host
  if (!ALLOWED_LOCAL_HOSTS.includes(host.toLowerCase())) {
    throw new Error(
      `[CI DB Setup] FATAL SECURITY VIOLATION: Provisioner is strictly restricted to local loopback hosts (${ALLOWED_LOCAL_HOSTS.join(
        ', '
      )}). Attempted host: ${host}`
    );
  }

  // 2. Enforce strict database name allow-list
  if (!ALLOWED_TEST_DATABASES.includes(dbName.toLowerCase())) {
    throw new Error(
      `[CI DB Setup] FATAL SECURITY VIOLATION: Disallowed database name "${dbName}". Must be one of: ${ALLOWED_TEST_DATABASES.join(
        ', '
      )}.`
    );
  }

  // 3. Prohibit production environment runs
  if (process.env.NODE_ENV === 'production' && process.env.ALLOW_CI_DB_SETUP !== 'true') {
    throw new Error(
      '[CI DB Setup] FATAL SECURITY VIOLATION: Test provisioner execution is strictly blocked in production environment.'
    );
  }

  // 4. Production credential collision inspection
  const envStrings = [
    process.env.DATABASE_URL,
    process.env.STAGING_DATABASE_URL,
    process.env.SUPABASE_URL,
    process.env.NEXT_PUBLIC_SUPABASE_URL,
  ]
    .filter(Boolean)
    .join(' ');

  if (envStrings.includes(KNOWN_PROD_REF) || envStrings.includes(KNOWN_PROD_HOST)) {
    throw new Error(
      '[CI DB Setup] FATAL SECURITY VIOLATION: Production project reference or host detected in environment. Refusing to run test provisioner.'
    );
  }
}

async function setupTestDatabase() {
  const host = process.env.PGHOST || '127.0.0.1';
  const port = parseInt(process.env.PGPORT || '5432', 10);
  const user = process.env.PGUSER || 'postgres';
  const password = process.env.PGPASSWORD || 'postgrespassword';
  const testDbName = process.env.TEST_DB_NAME || 'salmo_test';

  // Run all safety invariant assertions
  validateSafetyPreconditions(host, port, testDbName);

  const rootConfig = {
    host,
    port,
    user,
    password,
    database: 'postgres',
  };

  console.log(`[CI DB Setup] Verified safety invariants. Target DB: ${testDbName} on ${host}:${port}.`);
  console.log(`[CI DB Setup] Connecting to PostgreSQL root instance at ${host}:${port} as ${user}...`);

  let rootClient;
  let retries = 5;
  while (retries > 0) {
    try {
      rootClient = new Client(rootConfig);
      await rootClient.connect();
      break;
    } catch (err) {
      retries--;
      if (retries === 0) throw err;
      console.log(`[CI DB Setup] Waiting for PostgreSQL readiness... (${retries} retries left)`);
      await new Promise((r) => setTimeout(r, 2000));
    }
  }

  try {
    const versionRes = await rootClient.query('SELECT version();');
    console.log(`[CI DB Setup] Connected to engine: ${versionRes.rows[0].version}`);

    // Drop and re-create allow-listed test database
    console.log(`[CI DB Setup] Recreating validated test database: ${testDbName}...`);
    await rootClient.query(`DROP DATABASE IF EXISTS ${testDbName} WITH (FORCE);`);
    await rootClient.query(`CREATE DATABASE ${testDbName};`);
    console.log(`[CI DB Setup] Database ${testDbName} created successfully.`);
  } finally {
    await rootClient.end();
  }

  // Connect to the newly created test database
  const testClient = new Client({
    host,
    port,
    user,
    password,
    database: testDbName,
  });
  await testClient.connect();

  try {
    // Apply unified deterministic bootstrap
    const bootstrapPath = path.resolve(__dirname, '../../data/migrations/20261105_fresh_database_bootstrap.sql');
    console.log(`[CI DB Setup] Applying bootstrap migration: ${bootstrapPath}...`);
    const bootstrapSql = fs.readFileSync(bootstrapPath, 'utf8');
    await testClient.query(bootstrapSql);
    console.log('[CI DB Setup] Bootstrap migration applied successfully.');

    // Provision test roles for epic100g security validation
    console.log('[CI DB Setup] Configuring test roles (anon, authenticated)...');
    await testClient.query(`
      DO $$
      BEGIN
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
          CREATE ROLE anon NOLOGIN;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
          CREATE ROLE authenticated NOLOGIN;
        END IF;
      END $$;

      GRANT USAGE ON SCHEMA public TO anon, authenticated;
      GRANT SELECT ON public.daily_picks TO anon, authenticated;
      GRANT SELECT ON public.matches TO anon, authenticated;
      GRANT SELECT ON public.prediction_ledger TO authenticated;

      REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public FROM anon;
      REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public FROM authenticated;
    `);
    console.log('[CI DB Setup] Test roles provisioned and granted restricted permissions.');

    // Validate table existence
    const tableRes = await testClient.query(`
      SELECT table_name FROM information_schema.tables 
      WHERE table_schema = 'public' 
      ORDER BY table_name;
    `);
    const tableNames = tableRes.rows.map((r) => r.table_name);
    console.log(`[CI DB Setup] Verified public tables in ${testDbName}:`, tableNames.join(', '));

    const requiredTables = [
      'matches',
      'market_snapshots',
      'decisions',
      'evidence',
      'data_provenance',
      'prediction_ledger',
      'daily_picks',
      'settlement_results',
      '_salmo_migrations',
    ];
    for (const t of requiredTables) {
      if (!tableNames.includes(t)) {
        throw new Error(`CRITICAL: Table public.${t} missing from ${testDbName}!`);
      }
    }

    console.log('[CI DB Setup] ALL CHECKS PASSED. Test database is ready.');
  } finally {
    await testClient.end();
  }
}

if (require.main === module) {
  setupTestDatabase().catch((err) => {
    console.error('[CI DB Setup] FATAL ERROR:', err);
    process.exit(1);
  });
}

module.exports = { setupTestDatabase, validateSafetyPreconditions };
