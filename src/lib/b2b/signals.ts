import { scoreFields } from '@/lib/ledger/finalScore';
import { createHash } from 'node:crypto';
import { unstable_cache } from 'next/cache';
import { createClient } from '@supabase/supabase-js';
import { formatMarketLabel } from '@/lib/markets/marketLabels';

export const SETTLED = ['WIN', 'HALF_WIN', 'PUSH', 'HALF_LOSS', 'LOSS', 'VOID'];
export const VALIDATION_MIN = 150;
export const VALIDATION_FULL = 200;
export const BRIER_TARGET = 0.153;

export function b2bDb(service = true) {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = (service ? process.env.SUPABASE_SERVICE_ROLE_KEY :
    process.env.SUPABASE_ANON_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || process.env.SUPABASE_SERVICE_ROLE_KEY);
  if (!url || !key) throw new Error('Supabase is not configured');
  return createClient(url, key, { auth: { persistSession: false, autoRefreshToken: false } });
}

const number = (value: unknown) => value == null || value === '' || !Number.isFinite(Number(value)) ? null : Number(value);
const inverse = (value: unknown) => { const n = number(value); return n !== null && n > 0 ? 1 / n : null; };
export const sha256 = (value: string) => createHash('sha256').update(value, 'utf8').digest('hex');

interface Evidence {
  final_home_goals: number | null; final_away_goals: number | null;
  pick_id: string; is_published: boolean; confidence_tier: string; status: string | null;
  settlement_status: string; settled_at: string | null; model_version: string | null;
  league_code: string; home_team: string; away_team: string; market: string; line: number | null;
  selection: string; model_prob: number | null; sharp_fair_odds: number | null;
  closing_sharp_prob: number | null; ev_pct: number | null; clv_pct: number | null;
  pnl_units: number | null; sealed_at: string; seal_hash: string; seal_payload: string;
}

function isPublicSettled(row: Evidence) {
  return row.is_published === true && ['HIGH_CONFIDENCE', 'STANDARD_VALUE'].includes(row.confidence_tier)
    && (row.status === 'ACTIVE' || row.status === null) && !!row.settled_at && SETTLED.includes(row.settlement_status);
}

export function buildProof(rows: Evidence[]) {
  const cohort = rows.filter(isPublicSettled);
  const average = (values: (number | null)[]) => {
    const known = values.filter((n): n is number => n !== null);
    return known.length ? known.reduce((a, b) => a + b, 0) / known.length : null;
  };
  const graded = cohort.flatMap((row) => {
    const p = number(row.model_prob);
    return p !== null && ['WIN', 'LOSS'].includes(row.settlement_status)
      ? [(p - (row.settlement_status === 'WIN' ? 1 : 0)) ** 2] : [];
  });
  const latest = cohort.slice(0, 3);
  const versions = Array.from(new Set(latest.map((p) => p.model_version)));
  const settled = cohort.length;
  return {
    metrics: {
      settled, meanClv: average(cohort.map((p) => number(p.clv_pct))), brier: average(graded), brierN: graded.length,
      netUnits: settled ? cohort.reduce((sum, p) => sum + (number(p.pnl_units) ?? 0), 0) : null,
      validSeals: cohort.filter((p) => typeof p.seal_payload === 'string' && sha256(p.seal_payload) === p.seal_hash).length,
    },
    sample: {
      schema_version: 'v1', model_version: versions.length === 1 ? versions[0] : versions.length ? 'mixed' : null,
      data_status: 'public_settled_sample',
      validation_gate_status: settled >= VALIDATION_FULL ? 'full_sample_reached' : settled >= VALIDATION_MIN ? 'minimum_sample_reached' : 'collecting_evidence',
      records: latest.map((p) => ({
        pick_id: p.pick_id, league_code: p.league_code, match: `${p.home_team} vs ${p.away_team}`,
        ...scoreFields(p, true),
        market_code: p.market, market_label: formatMarketLabel(p.market),
        selection: p.selection, line: number(p.line), model_fair_odds: inverse(p.model_prob),
        sharp_open_odds: number(p.sharp_fair_odds), sharp_close_odds: inverse(p.closing_sharp_prob),
        edge_pct: number(p.ev_pct), clv_pct: number(p.clv_pct), result: p.settlement_status,
        pnl_units: number(p.pnl_units), sealed_at: p.sealed_at, sha256_hash: p.seal_hash,
      })),
    },
  };
}

export const getB2BProof = unstable_cache(async () => {
  const db = b2bDb(false);
  const rows: Evidence[] = [];
  for (let offset = 0; ; offset += 500) {
    const { data, error } = await db.from('salmo_picks_ledger')
      .select('pick_id,is_published,confidence_tier,status,settlement_status,settled_at,model_version,final_home_goals,final_away_goals,league_code,home_team,away_team,market,line,selection,model_prob,sharp_fair_odds,closing_sharp_prob,ev_pct,clv_pct,pnl_units,sealed_at,seal_hash,seal_payload')
      .eq('is_published', true).in('confidence_tier', ['HIGH_CONFIDENCE', 'STANDARD_VALUE'])
      .or('status.is.null,status.eq.ACTIVE').in('settlement_status', SETTLED).not('settled_at', 'is', null)
      .order('settled_at', { ascending: false }).order('pick_id', { ascending: false }).range(offset, offset + 499);
    if (error) throw error;
    rows.push(...data);
    if (data.length < 500) break;
  }
  return buildProof(rows);
}, ['b2b-proof-v1'], { revalidate: 60 });