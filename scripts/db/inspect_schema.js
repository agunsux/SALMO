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

  const res = await client.query(`
    SELECT conname, contype, conrelid::regclass 
    FROM pg_constraint 
    WHERE conrelid::regclass::text IN ('decisions', 'market_snapshots', 'prediction_ledger')
    ORDER BY conrelid::regclass::text, conname;
  `);
  console.log('CONSTRAINTS:');
  console.table(res.rows);

  const trg = await client.query(`
    SELECT tgname, relname, proname 
    FROM pg_trigger 
    JOIN pg_class ON pg_trigger.tgrelid = pg_class.oid 
    JOIN pg_proc ON pg_trigger.tgfoid = pg_proc.oid
    WHERE relname IN ('decisions', 'market_snapshots', 'prediction_ledger')
    ORDER BY relname, tgname;
  `);
  console.log('TRIGGERS:');
  console.table(trg.rows);

  const cols = await client.query(`
    SELECT table_name, column_name, data_type 
    FROM information_schema.columns 
    WHERE table_name IN ('decisions', 'market_snapshots', 'prediction_ledger')
    ORDER BY table_name, ordinal_position;
  `);
  console.log('COLUMNS:');
  console.table(cols.rows);

  await client.end();
}

run().catch(console.error);
