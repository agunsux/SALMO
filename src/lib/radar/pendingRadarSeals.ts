import 'server-only';
import { createClient } from '@supabase/supabase-js';
import { unstable_cache } from 'next/cache';
import { PUBLIC_FAIR_PRICE_LEAGUES } from '@/lib/markets/fairPrice';
import type { OutcomeIdentity, PendingSeal } from './sealMatching';

type Row = OutcomeIdentity & PendingSeal;

export const getPendingRadarSeals = unstable_cache(async (): Promise<Row[]> => {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !key) return [];
  const db = createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
  const from = new Date(Date.now() - 6 * 3_600_000).toISOString();
  const rows: Row[] = [];
  for (let offset = 0; ; offset += 1000) {
    const { data, error } = await db.from('salmo_picks_ledger')
      .select('pick_id,league_code,home_team,away_team,kickoff_utc,market,selection,line,sealed_at,ev_pct,odds:best_odds')
      .eq('is_published', true).eq('settlement_status', 'PENDING').eq('status', 'ACTIVE')
      .in('league_code', [...PUBLIC_FAIR_PRICE_LEAGUES]).in('market', ['ML', 'AH'])
      .gte('kickoff_utc', from).order('pick_id').range(offset, offset + 999);
    if (error || !data) throw new Error('Radar seal lookup failed');
    rows.push(...data as Row[]);
    if (data.length < 1000) return rows;
  }
}, ['radar-active-pending-seals-v1'], { revalidate: 120 });
