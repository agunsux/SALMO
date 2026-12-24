import 'server-only';
import { createClient } from '@supabase/supabase-js';
import { unstable_cache } from 'next/cache';
import { PUBLIC_FAIR_PRICE_LEAGUES } from '@/lib/markets/fairPrice';


export interface FairPriceSnapshot {
  fixture_key: string; slug: string; league_code: string; home_team: string; away_team: string;
  kickoff_utc: string; market: 'ML' | 'AH'; selection: string; line: number | null; line_key: string;
  sharp_fair_odds: number; fair_prob: number; min_playable_odds: number; strong_value_odds: number;
  model_fair_odds: number | null; model_prob: number | null;
  model_prob_source: 'archive_dc_elo' | 'sharp_grid_fallback' | 'unavailable';
  soft_median_spread_pct: number | null; status: 'MONITORING' | 'SIGNAL_ACTIVE';
  linked_pick_id: string | null; updated_at: string;
}

export interface FairPriceFixture {
  fixture_key: string; slug: string; league_code: string; home_team: string; away_team: string;
  kickoff_utc: string; updated_at: string; markets: FairPriceSnapshot[];
}

function createPublicClient() {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_ANON_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !key) return null;
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
}

const SNAPSHOT_COLUMNS = 'fixture_key,slug,league_code,home_team,away_team,kickoff_utc,market,selection,line,line_key,sharp_fair_odds,fair_prob,min_playable_odds,strong_value_odds,model_fair_odds,model_prob,model_prob_source,soft_median_spread_pct,status,linked_pick_id,updated_at,source_provider';

async function readUpcoming(): Promise<FairPriceSnapshot[]> {
  try {
    const db = createPublicClient();
    if (!db) return [];
    const rows: FairPriceSnapshot[] = [];
    const now = new Date().toISOString();
    for (let offset = 0; ; offset += 1000) {
    const { data, error } = await db.from('salmo_fair_price_snapshots').select(SNAPSHOT_COLUMNS)
      .eq('source_provider', 'the-odds-api')
      .in('league_code', [...PUBLIC_FAIR_PRICE_LEAGUES])
      .in('market', ['ML', 'AH'])
      .gt('kickoff_utc', now)
      .order('kickoff_utc', { ascending: true }).order('fixture_key').order('market').order('selection').order('line_key')
      .range(offset, offset + 999);
    if (error || !data) return [];
    rows.push(...data as unknown as FairPriceSnapshot[]);
    if (data.length < 1000) break;
    }
    return rows;
  } catch { return []; }
}

const cachedUpcoming = unstable_cache(readUpcoming, ['salmo-phase11b-public-fair-price-the-odds-api-v1'], { revalidate: 120 });

export async function getUpcomingFairPriceFixtures(): Promise<FairPriceFixture[]> {
  const grouped = new Map<string, FairPriceFixture>();
  for (const row of await cachedUpcoming()) {
    if (Date.parse(row.kickoff_utc) <= Date.now()) continue;
    const existing = grouped.get(row.fixture_key);
    if (existing) {
      existing.markets.push(row);
      if (row.updated_at > existing.updated_at) existing.updated_at = row.updated_at;
    } else grouped.set(row.fixture_key, { fixture_key: row.fixture_key, slug: row.slug, league_code: row.league_code,
      home_team: row.home_team, away_team: row.away_team, kickoff_utc: row.kickoff_utc, updated_at: row.updated_at, markets: [row] });
  }
  return [...grouped.values()];
}

export async function getFairPriceFixtureBySlug(slug: string): Promise<FairPriceFixture | null> {
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug) || slug.length > 180) return null;
  return (await getUpcomingFairPriceFixtures()).find(fixture => fixture.slug === slug) ?? null;
}

export async function getUpcomingFairPriceCount(): Promise<number> {
  return (await getUpcomingFairPriceFixtures()).length;
}

export async function getActiveFairPriceSlugsForSitemap(): Promise<Array<{ slug: string; lastModified: Date }>> {
  return (await getUpcomingFairPriceFixtures()).map(({ slug, updated_at }) => ({ slug, lastModified: new Date(updated_at) }));
}

export interface ShadowEvTelemetrySummary {
  available: boolean;
  uniqueUnitsByBucket: Record<string, number>;
  settledCount: number;
  target: 200;
}

/** Admin-only caller boundary: service-role telemetry is never made available to public routes. */
export async function getShadowEvTelemetrySummary(): Promise<ShadowEvTelemetrySummary> {
  const empty: ShadowEvTelemetrySummary = { available: false, uniqueUnitsByBucket: {}, settledCount: 0, target: 200 };
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) return empty;
  try {
    const db = createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
    const data: Array<{ ev_bucket: string; league_code: string; kickoff_utc: string; home_team: string; away_team: string }> = [];
    for (let offset = 0; ; offset += 1000) {
      const page = await db.from('salmo_shadow_ev_candidates')
        .select('ev_bucket,league_code,kickoff_utc,home_team,away_team,salmo_shadow_ev_settlements!inner(outcome)')
        .neq('salmo_shadow_ev_settlements.outcome', 'VOID')
        .order('candidate_id').range(offset, offset + 999);
      if (page.error || !page.data) return empty;
      data.push(...page.data);
      if (page.data.length < 1000) break;
    }
    const units = new Map<string, Set<string>>();
    const allFixtures = new Set<string>();
    for (const row of data) {
      const keys = units.get(row.ev_bucket) ?? new Set<string>();
      const identity = JSON.stringify([row.league_code, new Date(row.kickoff_utc).toISOString(), row.home_team.toLowerCase(), row.away_team.toLowerCase()]);
      keys.add(identity);
      allFixtures.add(identity);
      units.set(row.ev_bucket, keys);
    }
    return { available: true, uniqueUnitsByBucket: Object.fromEntries([...units].map(([bucket, keys]) => [bucket, keys.size])), settledCount: allFixtures.size, target: 200 };
  } catch { return empty; }
}