import { createHash } from 'node:crypto';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const hour = 3_600_000;
const norm = (name) => String(name ?? '').normalize('NFKD').replace(/\p{Mark}/gu, '')
  .toLowerCase().replace(/[^\p{Letter}\p{Number}]+/gu, ' ').trim();
const key = (league, team) => JSON.stringify([league, norm(team)]);
// Provider display variants confirmed against the archive's canonical club IDs.
// An alias never establishes membership: the club must occur in this season's roster.
const extraAliases = [
  { league_code: 'E1', team_id: 'eng_wrexham', name: 'Wrexham AFC' },
  { league_code: 'D1', team_id: 'ger_paderborn', name: 'SC Paderborn' },
  { league_code: 'G1', team_id: 'gre_panetolikos', name: 'Panetolikos Agrinio' },
];

export function auditPending(rows, roster, asOf) {
  const now = Date.parse(asOf);
  if (!Number.isFinite(now)) throw new Error('Invalid audit timestamp');
  const names = new Map();
  const leagues = new Set();
  const members = new Set(roster.map(({ league_code, team_id }) => key(league_code, team_id)));
  for (const { league_code, team_id, name } of [...roster,
    ...extraAliases.filter(({ league_code, team_id }) => members.has(key(league_code, team_id)))]) {
    leagues.add(league_code);
    const k = key(league_code, name);
    if (!names.has(k)) names.set(k, new Set());
    names.get(k).add(team_id);
  }
  const ids = (league, name) => [...(names.get(key(league, name)) ?? [])];
  function team(league, name) {
    const found = ids(league, name);
    return found.length === 1 ? 'MATCH' : found.length > 1 ? 'AMBIGUOUS' : !leagues.has(league) ? 'NO_ROSTER'
      : [...leagues].some((other) => ids(other, name).length) ? 'OTHER_DIVISION' : 'UNRECOGNIZED';
  }
  const result = rows.map(({ seal_payload, model_metadata: m, ...p }) => {
    const kickoff = Date.parse(p.kickoff_utc);
    const provider = p.fixture_key?.split(':', 1)[0];
    return {
      ...p, policy_tier: m?.policy_tier ?? null, scan_mode: m?.scan_mode ?? null,
      data_provider: m?.data_provider ?? provider, provider_key: provider,
      model_fair_odds: Number(p.model_prob) > 0 ? 1 / Number(p.model_prob) : null,
      sha256_ok: typeof seal_payload === 'string' && createHash('sha256').update(seal_payload, 'utf8').digest('hex') === p.seal_hash,
      home_roster: team(p.league_code, p.home_team), away_roster: team(p.league_code, p.away_team),
      kickoff_check: !Number.isFinite(kickoff) ? 'INVALID' : kickoff <= now ? 'PAST' : kickoff > now + 14 * 24 * hour ? 'BEYOND_14_DAYS' : 'UPCOMING',
      best_quote_over_24h: p.best_quote_at == null ? null : now - Date.parse(p.best_quote_at) > 24 * hour,
      cross_provider_duplicates: [],
    };
  });
  const baskets = new Map();
  for (const p of result) {
    const canonical = (name) => {
      const found = ids(p.league_code, name);
      return found.length === 1 ? `id:${found[0]}` : `name:${norm(name)}`;
    };
    const k = JSON.stringify([p.league_code, canonical(p.home_team), canonical(p.away_team), p.market, p.selection, p.line == null ? null : Number(p.line)]);
    if (!baskets.has(k)) baskets.set(k, []);
    const seen = baskets.get(k);
    for (const other of seen) {
      if ([p.provider_key, other.provider_key].sort().join('/') === 'oddspapi/the_odds_api'
        && Math.abs(Date.parse(p.kickoff_utc) - Date.parse(other.kickoff_utc)) <= 4 * hour) {
        p.cross_provider_duplicates.push(other.pick_id);
        other.cross_provider_duplicates.push(p.pick_id);
      }
    }
    seen.push(p);
  }
  return result;
}

async function main() {
  const { default: pg } = await import('pg');
  const connectionString = process.env.SUPABASE_DB_URL;
  if (!connectionString) throw new Error('Set SUPABASE_DB_URL in the environment before running the audit');
  const season = process.argv[2] ?? '2627';
  const client = new pg.Client({ connectionString, connectionTimeoutMillis: 10_000 });
  await client.connect();
  try {
    await client.query('BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY');
    await client.query("SET LOCAL statement_timeout = '30s'");
    const { rows: [meta] } = await client.query(`select now() as as_of, count(*)::int as total,
      count(*) filter(where settlement_status='PENDING')::int as pending,
      count(*) filter(where status='PENDING')::int as literal_status_pending,
      count(*) filter(where seal_hash=encode(sha256(convert_to(seal_payload,'UTF8')),'hex'))::int as valid_seals
      from public.salmo_picks_ledger`);
    const { rows } = await client.query(`select p.*, offers.best_quote_at, offers.pinnacle_quote_at, offers.pinnacle_odds
      from public.salmo_picks_ledger p left join lateral (
        select max(quoted_at) filter (where is_best_price) as best_quote_at,
          max(quoted_at) filter (where bookmaker_key='pinnacle') as pinnacle_quote_at,
          max(decimal_odds) filter (where bookmaker_key='pinnacle') as pinnacle_odds
        from public.pick_bookmaker_offers o where o.pick_id=p.pick_id
      ) offers on true where p.settlement_status='PENDING' order by kickoff_utc,pick_id`);
    const { rows: roster } = await client.query(`with clubs as (
        select league_code,home_team_id team_id,home_team_name name from archive.matches_canonical where season_code=$1
        union select league_code,away_team_id,away_team_name from archive.matches_canonical where season_code=$1
      ) select * from clubs union
        select c.league_code,c.team_id,a.source_team_name from clubs c join archive.team_aliases a on a.canonical_team_id=c.team_id
      union select c.league_code,c.team_id,a.canonical_name from clubs c join archive.team_aliases a on a.canonical_team_id=c.team_id`, [season]);
    if (rows.length !== meta.pending) throw new Error('Incomplete PENDING population');
    const picks = auditPending(rows, roster, meta.as_of);
    console.log(JSON.stringify({ ...meta, season, picks }, null, 2));
    if (picks.some((p) => !p.sha256_ok || p.home_roster !== 'MATCH' || p.away_roster !== 'MATCH'
      || p.kickoff_check !== 'UPCOMING' || p.cross_provider_duplicates.length)) process.exitCode = 2;
  } finally {
    await client.end();
  }
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    console.error(`Read-only pending audit failed (${error.code ?? error.name}).`);
    process.exitCode = 1;
  });
}