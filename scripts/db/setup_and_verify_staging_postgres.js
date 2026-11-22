// scripts/db/setup_and_verify_staging_postgres.js
// Provisions local PostgreSQL 16 staging cluster, salmo_staging_test db, and performs preflight verification.
// Zero secrets exposed in stdout or reports.

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { execSync, spawnSync } = require('child_process');
const { Client } = require('pg');

const PG_DIR = 'C:\\Users\\RYZEN\\pgsql';
const DATA_DIR = path.join(PG_DIR, 'data');
const BIN_DIR = path.join(PG_DIR, 'bin');
const INITDB_BIN = path.join(BIN_DIR, 'initdb.exe');
const PG_CTL_BIN = path.join(BIN_DIR, 'pg_ctl.exe');
const CREATEDB_BIN = path.join(BIN_DIR, 'createdb.exe');
const PSQL_BIN = path.join(BIN_DIR, 'psql.exe');
const ENV_FILE = path.join(process.cwd(), '.env.staging');
const KNOWN_PROD_REF = 'rgkrfzxipkrwqccfuqfq';

async function main() {
  const report = {
    pg_installed: false,
    pg_version: null,
    cluster_initialized: false,
    service_running: false,
    listen_addresses: null,
    port: 5432,
    db_created: false,
    env_staging_written: false,
    gitignore_verified: false,
    is_not_production: false,
    preflight_queries: null,
    final_verdict: null,
    error: null
  };

  try {
    // 1. Verify binaries
    if (!fs.existsSync(INITDB_BIN) || !fs.existsSync(PG_CTL_BIN)) {
      throw new Error(`PostgreSQL binaries not found in ${BIN_DIR}`);
    }
    report.pg_installed = true;
    const versionOut = execSync(`"${path.join(BIN_DIR, 'postgres.exe')}" --version`, { encoding: 'utf8' }).trim();
    report.pg_version = versionOut;

    // 2. Generate strong random local password
    const strongPassword = crypto.randomBytes(16).toString('hex');

    // 3. Initialize cluster if data dir doesn't exist
    if (!fs.existsSync(DATA_DIR) || !fs.existsSync(path.join(DATA_DIR, 'PG_VERSION'))) {
      const pwFile = path.join(PG_DIR, 'pw.tmp');
      fs.writeFileSync(pwFile, strongPassword, 'utf8');
      try {
        execSync(`"${INITDB_BIN}" -D "${DATA_DIR}" -U postgres -E UTF8 --locale=C -A scram-sha-256 --pwfile="${pwFile}"`, {
          stdio: 'pipe'
        });
      } finally {
        if (fs.existsSync(pwFile)) fs.unlinkSync(pwFile);
      }
      report.cluster_initialized = true;
    } else {
      report.cluster_initialized = true;
    }

    // 4. Configure postgresql.conf for localhost only
    const confPath = path.join(DATA_DIR, 'postgresql.conf');
    if (fs.existsSync(confPath)) {
      let conf = fs.readFileSync(confPath, 'utf8');
      conf = conf.replace(/#?listen_addresses\s*=\s*'.*?'/g, "listen_addresses = '127.0.0.1'");
      conf = conf.replace(/#?port\s*=\s*\d+/g, "port = 5432");
      fs.writeFileSync(confPath, conf, 'utf8');
      report.listen_addresses = '127.0.0.1';
    }

    // 5. Start PostgreSQL daemon if not already running
    let isRunning = false;
    try {
      const statusOut = execSync(`"${PG_CTL_BIN}" -D "${DATA_DIR}" status`, { encoding: 'utf8' });
      if (statusOut.includes('server is running')) isRunning = true;
    } catch (_) {
      isRunning = false;
    }

    if (!isRunning) {
      const logFile = path.join(PG_DIR, 'postgres_server.log');
      execSync(`"${PG_CTL_BIN}" -D "${DATA_DIR}" -l "${logFile}" start`, { stdio: 'pipe' });
      // Wait for server to come up
      let attempts = 0;
      while (attempts < 10) {
        attempts++;
        try {
          const check = execSync(`"${PG_CTL_BIN}" -D "${DATA_DIR}" status`, { encoding: 'utf8' });
          if (check.includes('server is running')) {
            isRunning = true;
            break;
          }
        } catch (_) {}
        await new Promise(r => setTimeout(r, 1000));
      }
    }
    report.service_running = isRunning;
    if (!isRunning) {
      throw new Error('Failed to start PostgreSQL daemon via pg_ctl');
    }

    // 6. Check if database salmo_staging_test exists, create if not
    const checkDbCmd = `"${PSQL_BIN}" -U postgres -h 127.0.0.1 -p 5432 -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='salmo_staging_test';"`;
    let dbExists = false;
    try {
      const res = execSync(checkDbCmd, {
        env: { ...process.env, PGPASSWORD: strongPassword },
        encoding: 'utf8'
      }).trim();
      if (res === '1') dbExists = true;
    } catch (_) {}

    if (!dbExists) {
      execSync(`"${CREATEDB_BIN}" -U postgres -h 127.0.0.1 -p 5432 salmo_staging_test`, {
        env: { ...process.env, PGPASSWORD: strongPassword },
        stdio: 'pipe'
      });
      report.db_created = true;
    } else {
      report.db_created = true;
    }

    // 7. Configure .env.staging (ASCII without BOM)
    const connStr = `postgresql://postgres:${strongPassword}@127.0.0.1:5432/salmo_staging_test`;
    fs.writeFileSync(ENV_FILE, `LOCAL_POSTGRES_URL="${connStr}"\n`, 'ascii');
    report.env_staging_written = true;

    // 8. Verify .gitignore
    const checkIgnore = execSync('git check-ignore .env.staging', { encoding: 'utf8' }).trim();
    report.gitignore_verified = (checkIgnore === '.env.staging');

    // 9. Verify NOT production
    if (connStr.includes(KNOWN_PROD_REF)) {
      report.final_verdict = 'BLOCKED_WRONG_DATABASE';
      return report;
    }
    report.is_not_production = true;

    // 10. Connection Preflight - Read-only queries
    const client = new Client({
      connectionString: connStr,
      connectionTimeoutMillis: 5000
    });

    await client.connect();

    const q1 = await client.query('SELECT 1 AS ping;');
    const q2 = await client.query('SELECT current_database() AS db;');
    const q3 = await client.query('SELECT current_user AS usr;');
    const q4 = await client.query('SELECT version() AS ver;');
    const q5 = await client.query('SHOW transaction_read_only;');

    await client.end();

    const dbName = q2.rows[0].db;
    const userName = q3.rows[0].usr;
    const versionStr = q4.rows[0].ver.split(' on ')[0];
    const roSetting = q5.rows[0].transaction_read_only;

    report.preflight_queries = {
      ping: q1.rows[0].ping === 1 ? 'PASS (1)' : 'FAIL',
      current_database: dbName,
      current_user: userName,
      version: versionStr,
      transaction_read_only: roSetting
    };

    if (dbName === 'salmo_staging_test' && userName === 'postgres') {
      report.final_verdict = 'STAGING_CONNECTION_VERIFIED';
    } else {
      report.final_verdict = 'BLOCKED_WRONG_DATABASE';
    }

  } catch (err) {
    report.error = err.message;
    if (report.final_verdict === null) {
      report.final_verdict = 'BLOCKED_CONNECTION_FAILED';
    }
  }

  return report;
}

main().then(res => {
  // Output sanitized telemetry (zero secrets)
  console.log(JSON.stringify(res, null, 2));
  if (res.final_verdict !== 'STAGING_CONNECTION_VERIFIED') {
    process.exit(1);
  }
});
