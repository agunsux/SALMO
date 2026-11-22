// scripts/db/validate_staging_db.js
// Safe validator enforcing Global Safety Guardrail #2
const fs = require('fs');
const { execSync } = require('child_process');
const { Client } = require('pg');

async function checkStaging() {
  console.log('--- STAGING DB VALIDATION CHECK ---');

  // 1. Check .gitignore
  let isIgnored = false;
  try {
    const checkIgnore = execSync('git check-ignore .env.staging', { encoding: 'utf8' }).trim();
    isIgnored = (checkIgnore === '.env.staging');
  } catch (e) {
    isIgnored = false;
  }
  console.log('1. .env.staging ignored by .gitignore:', isIgnored);

  // 2. Load .env.staging
  if (!fs.existsSync('.env.staging')) {
    console.log('2. FAIL: .env.staging does not exist');
    return { status: 'BLOCKED_STAGING_VALIDATION', reason: '.env.staging does not exist' };
  }

  const content = fs.readFileSync('.env.staging', 'utf8');
  let localPgUrl = null;
  for (const line of content.split('\n')) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith('#')) continue;
    const eqIdx = trimmed.indexOf('=');
    if (eqIdx !== -1) {
      const key = trimmed.slice(0, eqIdx).trim();
      let val = trimmed.slice(eqIdx + 1).trim();
      if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
        val = val.slice(1, -1);
      }
      if (key === 'LOCAL_POSTGRES_URL') {
        localPgUrl = val;
      }
    } else if (trimmed.startsWith('postgres://') || trimmed.startsWith('postgresql://')) {
      localPgUrl = trimmed;
    }
  }

  // 3. Assert non-empty
  const isNonEmpty = Boolean(localPgUrl && localPgUrl.length > 0);
  console.log('2. LOCAL_POSTGRES_URL non-empty:', isNonEmpty);
  if (!isNonEmpty) {
    return { status: 'BLOCKED_STAGING_VALIDATION', reason: 'LOCAL_POSTGRES_URL is empty or missing' };
  }

  // 4. Assert NOT contain rgkrfzxipkrwqccfuqfq
  const containsProdRef = localPgUrl.includes('rgkrfzxipkrwqccfuqfq');
  console.log('3. Targets production ref rgkrfzxipkrwqccfuqfq:', containsProdRef);
  if (containsProdRef) {
    return { status: 'BLOCKED_STAGING_VALIDATION', reason: 'LOCAL_POSTGRES_URL points to production rgkrfzxipkrwqccfuqfq' };
  }

  // 5. Verify connectivity with read-only SELECT 1; ping
  let parsedUrl;
  try {
    parsedUrl = new URL(localPgUrl);
  } catch (e) {
    return { status: 'BLOCKED_STAGING_VALIDATION', reason: `Malformed URL: ${e.message}` };
  }

  console.log('4. Connecting for SELECT 1; ping...');
  const client = new Client({
    connectionString: localPgUrl,
    connectionTimeoutMillis: 5000,
    ssl: parsedUrl.hostname !== '127.0.0.1' && parsedUrl.hostname !== 'localhost' ? { rejectUnauthorized: false } : false
  });

  try {
    await client.connect();
    const res = await client.query('SELECT 1 AS ping;');
    await client.end();
    console.log('5. SELECT 1 ping result:', res.rows[0]);
    return { status: 'STAGING_VALIDATION_PASSED', host: parsedUrl.hostname, port: parsedUrl.port };
  } catch (dbErr) {
    console.log('5. DB Ping Error:', dbErr.message);
    return { status: 'BLOCKED_STAGING_VALIDATION', reason: `DB Ping failed: ${dbErr.message}` };
  }
}

checkStaging().then(result => {
  console.log('FINAL VALIDATION RESULT:', JSON.stringify(result, null, 2));
  if (result.status !== 'STAGING_VALIDATION_PASSED') {
    process.exit(1);
  }
});
