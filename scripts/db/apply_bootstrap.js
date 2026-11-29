const { Client } = require('pg');
const fs = require('fs');

const envContent = fs.readFileSync('.env.staging', 'utf8');
let url = '';
for (const line of envContent.split('\n')) {
  if (line.trim().startsWith('LOCAL_POSTGRES_URL=')) {
    const raw = line.trim().slice('LOCAL_POSTGRES_URL='.length).trim();
    url = (raw.startsWith('"') && raw.endsWith('"')) ? raw.slice(1, -1) : raw;
  }
}

async function run() {
  const client = new Client({ connectionString: url });
  await client.connect();
  const sql = fs.readFileSync('data/migrations/20261105_fresh_database_bootstrap.sql', 'utf8');
  try {
    await client.query(sql);
    console.log('BOOTSTRAP SUCCEEDED');
  } catch (err) {
    console.error('BOOTSTRAP ERROR:', err.message, err.detail);
  } finally {
    await client.end();
  }
}

run();
