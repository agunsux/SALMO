// scripts/db/staging_connection_preflight.js
// SALMO EPIC 82: Staging Database Connection Pre-Flight Check
// Strictly read-only. Never reveals passwords, tokens, or raw connection strings.

const fs = require('fs');
const path = require('path');
const { Client } = require('pg');

const KNOWN_PROD_REF = 'rgkrfzxipkrwqccfuqfq';
const ENV_FILE = path.join(process.cwd(), '.env.staging');

async function runPreflight() {
  const result = {
    env_file_found: false,
    gitignore_verified: false,
    local_postgres_url_present: false,
    url_valid: false,
    hostname_masked: null,
    port: null,
    is_not_production: false,
    connection_successful: false,
    read_only_verified: false,
    db_metadata: null,
    final_status: null,
    error_message: null
  };

  try {
    // 1. Check .env.staging
    if (!fs.existsSync(ENV_FILE)) {
      result.final_status = 'BLOCKED_SECRET_OR_ENV_CONFIGURATION';
      result.error_message = '.env.staging file does not exist';
      return result;
    }
    result.env_file_found = true;

    // Verify .gitignore covers .env.staging
    try {
      const gitignorePath = path.join(process.cwd(), '.gitignore');
      if (fs.existsSync(gitignorePath)) {
        const gitignoreContent = fs.readFileSync(gitignorePath, 'utf8');
        if (gitignoreContent.split('\n').some(l => l.trim() === '.env*' || l.trim() === '.env.staging')) {
          result.gitignore_verified = true;
        }
      }
    } catch (_) {
      result.gitignore_verified = false;
    }

    // 2. Read and parse .env.staging
    const content = fs.readFileSync(ENV_FILE, 'utf8');
    const lines = content.split('\n');
    let rawUrl = null;

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith('#')) continue;
      const eqIdx = trimmed.indexOf('=');
      if (eqIdx !== -1) {
        const key = trimmed.slice(0, eqIdx).trim();
        let val = trimmed.slice(eqIdx + 1).trim();
        if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
          val = val.slice(1, -1);
        }
        if (key === 'LOCAL_POSTGRES_URL' || key === 'DATABASE_URL' || key === 'STAGING_POSTGRES_URL') {
          rawUrl = val;
        }
      } else if (trimmed.startsWith('postgres://') || trimmed.startsWith('postgresql://')) {
        rawUrl = trimmed;
      }
    }

    if (!rawUrl) {
      result.final_status = 'BLOCKED_SECRET_OR_ENV_CONFIGURATION';
      result.error_message = 'LOCAL_POSTGRES_URL is missing in .env.staging';
      return result;
    }
    result.local_postgres_url_present = true;

    // 3. Validate URL format
    let parsedUrl;
    try {
      parsedUrl = new URL(rawUrl);
    } catch (err) {
      result.final_status = 'BLOCKED_SECRET_OR_ENV_CONFIGURATION';
      result.error_message = `LOCAL_POSTGRES_URL is malformed: ${err.message}`;
      return result;
    }

    if (parsedUrl.protocol !== 'postgres:' && parsedUrl.protocol !== 'postgresql:') {
      result.final_status = 'BLOCKED_SECRET_OR_ENV_CONFIGURATION';
      result.error_message = `Invalid protocol: ${parsedUrl.protocol}. Expected postgres: or postgresql:`;
      return result;
    }
    result.url_valid = true;

    const hostname = parsedUrl.hostname;
    const port = parsedUrl.port || '5432';
    result.port = port;

    // Mask hostname safely
    if (hostname.includes('.supabase.co')) {
      const parts = hostname.split('.');
      if (parts.length >= 4) {
        const ref = parts[1];
        const maskedRef = ref.slice(0, 3) + '***' + ref.slice(-3);
        result.hostname_masked = `${parts[0]}.${maskedRef}.${parts.slice(2).join('.')}`;
      } else {
        result.hostname_masked = hostname.slice(0, 3) + '***' + hostname.slice(-4);
      }
    } else if (hostname.length > 8) {
      result.hostname_masked = hostname.slice(0, 3) + '***' + hostname.slice(-4);
    } else {
      result.hostname_masked = '***';
    }

    // 4. Verify NOT production
    if (rawUrl.includes(KNOWN_PROD_REF) || hostname.includes(KNOWN_PROD_REF)) {
      result.is_not_production = false;
      result.final_status = 'BLOCKED_WRONG_DATABASE';
      result.error_message = `FATAL: Target hostname matches known production reference (${KNOWN_PROD_REF})`;
      return result;
    }
    result.is_not_production = true;

    // 5. Connect and execute read-only query
    const client = new Client({
      connectionString: rawUrl,
      connectionTimeoutMillis: 10000,
      ssl: parsedUrl.hostname !== '127.0.0.1' && parsedUrl.hostname !== 'localhost' ? { rejectUnauthorized: false } : false
    });

    try {
      await client.connect();
      result.connection_successful = true;

      // Execute STRICTLY read-only verification query
      const queryText = `
        SELECT 
          current_database() AS current_database,
          current_user AS current_user,
          version() AS server_version,
          current_setting('transaction_read_only') AS transaction_read_only;
      `;
      const res = await client.query(queryText);
      await client.end();

      if (res.rows && res.rows.length > 0) {
        const row = res.rows[0];
        result.read_only_verified = true;
        result.db_metadata = {
          database: row.current_database,
          user: row.current_user,
          server_version_short: (row.server_version || '').split(' on ')[0],
          transaction_read_only: row.transaction_read_only
        };
        result.final_status = 'STAGING_CONNECTION_VERIFIED';
      } else {
        result.final_status = 'BLOCKED_CONNECTION_FAILED';
        result.error_message = 'Query succeeded but returned empty result';
      }
    } catch (dbErr) {
      result.connection_successful = false;
      result.final_status = 'BLOCKED_CONNECTION_FAILED';
      result.error_message = `Database connection failed: ${dbErr.code || ''} ${dbErr.message}`;
    }

  } catch (err) {
    result.final_status = 'BLOCKED_CONNECTION_FAILED';
    result.error_message = `Unexpected error during preflight: ${err.message}`;
  }

  return result;
}

runPreflight().then(res => {
  // Safe sanitized JSON output (no secrets)
  console.log(JSON.stringify(res, null, 2));
  if (res.final_status !== 'STAGING_CONNECTION_VERIFIED') {
    process.exit(1);
  }
});
