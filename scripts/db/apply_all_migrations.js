// scripts/db/apply_all_migrations.js
const fs = require('fs');
const path = require('path');
const { Client } = require('pg');

async function main() {
  const envContent = fs.readFileSync('.env.staging', 'utf8');
  let url = null;
  for (const line of envContent.split('\n')) {
    if (line.startsWith('LOCAL_POSTGRES_URL=')) {
      url = line.slice('LOCAL_POSTGRES_URL='.length).trim().replace(/^"|"$/g, '');
    }
  }
  if (!url) throw new Error('No LOCAL_POSTGRES_URL found');

  const client = new Client({ connectionString: url });
  await client.connect();

  const migrations = [
    '20261105_fresh_database_bootstrap.sql',
    '20261013_atomic_oddspapi_quota_reservation.sql'
  ];

  for (const mig of migrations) {
    const sqlPath = path.join(__dirname, '../../data/migrations', mig);
    if (!fs.existsSync(sqlPath)) continue;
    console.log(`Applying ${mig}...`);
    const sql = fs.readFileSync(sqlPath, 'utf8');
    await client.query(sql);
    console.log(`Successfully applied ${mig}!`);
  }

  const res = await client.query(`
    SELECT table_name 
    FROM information_schema.tables 
    WHERE table_schema = 'public' 
    ORDER BY table_name;
  `);
  console.log('Public tables in salmo_staging_test:', res.rows.map(r => r.table_name));

  await client.end();
}

main().catch(err => {
  console.error('Migration failed:', err);
  process.exit(1);
});
