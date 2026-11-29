// scripts/test/run_epic100_staging.js
// Runs the epic100* test suite strictly against LOCAL_POSTGRES_URL from .env.staging
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

const envContent = fs.readFileSync('.env.staging', 'utf8');
const env = { ...process.env };

for (const line of envContent.split('\n')) {
  const trimmed = line.trim();
  if (trimmed.startsWith('LOCAL_POSTGRES_URL=')) {
    const raw = trimmed.slice('LOCAL_POSTGRES_URL='.length).trim();
    const url = (raw.startsWith('"') && raw.endsWith('"')) ? raw.slice(1, -1) : raw;
    env.LOCAL_POSTGRES_URL = url;
    try {
      const parsed = new URL(url);
      env.PGPASSWORD = parsed.password;
      env.PGUSER = parsed.username;
      env.PGHOST = parsed.hostname;
      env.PGPORT = parsed.port || '5432';
      env.PGDATABASE = parsed.pathname.replace(/^\//, '');
    } catch (_) {}
  }
}

const testFiles = [
  'tests/epic100d_postgres_contract.test.js',
  'tests/epic100e_concurrency_validation.test.js',
  'tests/epic100e_ucl_end_to_end_acceptance.test.js',
  'tests/epic100f_multi_decision_concurrency.test.js',
  'tests/epic100f_settlement_mathematics_reference.test.js',
  'tests/epic100g1_environment_guard.test.js',
  'tests/epic100g3_application_contract.test.js',
  'tests/epic100g3_bootstrap_adversarial.test.js',
  'tests/epic100g_staging_security_validation.test.js',
  'tests/p0_atomic_oddspapi_quota_reservation.test.js',
  'tests/epic82_phase2_sharp_t60_scanner_and_ledger.test.js'
];

console.log('======================================================================');
console.log('EPIC100 SUITE EXECUTION ON LOCAL POSTGRESQL STAGING');
console.log('Target DB:', env.PGDATABASE, 'Host:', env.PGHOST + ':' + env.PGPORT);
console.log('======================================================================\n');

let totalPassed = 0;
let totalFailed = 0;
let totalSkipped = 0;
const results = [];

for (const file of testFiles) {
  if (!fs.existsSync(file)) {
    console.warn(`File not found: ${file}`);
    continue;
  }

  console.log(`\n>>> Running ${file}...`);
  const start = Date.now();
  const res = spawnSync('node', ['--test', file], {
    env,
    encoding: 'utf8'
  });
  const duration = Date.now() - start;

  const stdout = res.stdout || '';
  const stderr = res.stderr || '';

  // Parse pass/fail/skip from stdout
  const passMatch = stdout.match(/ℹ pass (\d+)/);
  const failMatch = stdout.match(/ℹ fail (\d+)/);
  const skipMatch = stdout.match(/ℹ skipped (\d+)/);

  const passed = passMatch ? parseInt(passMatch[1], 10) : 0;
  const failed = failMatch ? parseInt(failMatch[1], 10) : 0;
  const skipped = skipMatch ? parseInt(skipMatch[1], 10) : 0;

  totalPassed += passed;
  totalFailed += failed;
  totalSkipped += skipped;

  results.push({
    file,
    exitCode: res.status,
    durationMs: duration,
    passed,
    failed,
    skipped
  });

  if (res.status === 0) {
    console.log(`✔ ${file} (pass: ${passed}, fail: ${failed}, skipped: ${skipped}) [${duration}ms]`);
  } else {
    console.error(`✖ ${file} FAILED with exit code ${res.status} [${duration}ms]`);
    console.error(stdout);
    if (stderr) console.error('STDERR:', stderr);
  }
}

console.log('\n======================================================================');
console.log('EPIC100 SUITE SUMMARY');
console.log(`TOTAL PASS:    ${totalPassed}`);
console.log(`TOTAL FAIL:    ${totalFailed}`);
console.log(`TOTAL SKIPPED: ${totalSkipped}`);
console.log('======================================================================');

fs.writeFileSync(
  'epic100_suite_result.json',
  JSON.stringify({ totalPassed, totalFailed, totalSkipped, results }, null, 2),
  'utf8'
);

if (totalFailed > 0) {
  process.exit(1);
}
