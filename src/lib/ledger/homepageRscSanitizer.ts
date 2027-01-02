import type { LedgerPick } from './ledgerQueries';
import type { LockedPick, OpenPick } from './softGate';

/**
 * Explicit raw third-party bookmaker fields that MUST NEVER cross the
 * Server -> Client RSC Flight serialization boundary on public `/[locale]` homepages.
 */
export const FORBIDDEN_HOMEPAGE_BOOKMAKER_KEYS = [
  'best_bookmaker',
  'best_odds',
  'sharp_open_odds',
  'sharp_close_odds',
  'bookmaker_offers',
  'sealed_odds',
  'offers',
  'seal_payload',
  'clv_evidence',
] as const;

const FORBIDDEN_KEY_SET: ReadonlySet<string> = new Set(FORBIDDEN_HOMEPAGE_BOOKMAKER_KEYS);
const SHADOW_LEAGUE_CODES: ReadonlySet<string> = new Set(['SC0', 'G1']);

/**
 * Safe allowlisted DTO serialized from `src/app/[locale]/page.tsx` to `EditorialPicksView`.
 * Excludes all raw third-party bookmaker names, raw retail quotes, nested offers,
 * and canonical `seal_payload` strings (full proof stays on `/[locale]/match/[pickId]`).
 */
export interface HomepageSanitizedPick {
  pick_id: string;
  league_code: string;
  league_name: string;
  league_group: string;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  market: string;
  line: number | null;
  selection: string;
  confidence_tier: string;
  strategy_tag: string;
  sharp_fair_prob: number;
  sharp_fair_odds: number;
  sharp_source: string;
  ev_pct: number;
  stake_units: number;
  seal_hash: string;
  sealed_at: string;
  settlement_status: string;
  isLocked: false;
}

/**
 * Safe allowlisted DTO for soft-gated preview placeholders on `/[locale]`.
 * Unlike `softGate`'s `LockedPick`, this omits even `null`/empty placeholders
 * for raw bookmaker keys so they never appear in `__next_f` Flight chunks.
 */
export interface HomepageSanitizedLockedPick {
  pick_id: string;
  league_code: string;
  league_name: string;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  market: string;
  confidence_tier: string;
  ev_pct: number;
  seal_hash: string;
  isLocked: true;
}

function isShadowLeague(leagueCode: string | null | undefined): boolean {
  return SHADOW_LEAGUE_CODES.has(String(leagueCode ?? '').trim().toUpperCase());
}

/**
 * Projects a single open `LedgerPick` onto the explicit zero-raw-odds homepage allowlist.
 * Returns `null` if the row belongs to a private shadow league (`SC0`, `G1`).
 */
export function sanitizeHomepageOpenPick(
  pick: LedgerPick | OpenPick
): HomepageSanitizedPick | null {
  if (isShadowLeague(pick.league_code)) return null;
  return {
    pick_id: pick.pick_id,
    league_code: pick.league_code,
    league_name: pick.league_name,
    league_group: pick.league_group,
    home_team: pick.home_team,
    away_team: pick.away_team,
    kickoff_utc: pick.kickoff_utc,
    market: pick.market,
    line: pick.line,
    selection: pick.selection,
    confidence_tier: pick.confidence_tier,
    strategy_tag: pick.strategy_tag,
    sharp_fair_prob: pick.sharp_fair_prob,
    sharp_fair_odds: pick.sharp_fair_odds,
    sharp_source: pick.sharp_source,
    ev_pct: pick.ev_pct,
    stake_units: pick.stake_units,
    seal_hash: pick.seal_hash,
    sealed_at: pick.sealed_at,
    settlement_status: pick.settlement_status,
    isLocked: false,
  };
}

/**
 * Projects a single soft-gated `LockedPick` onto the explicit zero-raw-odds homepage allowlist.
 * Returns `null` if the row belongs to a private shadow league (`SC0`, `G1`).
 */
export function sanitizeHomepageLockedPick(
  pick: LockedPick
): HomepageSanitizedLockedPick | null {
  if (isShadowLeague(pick.league_code)) return null;
  return {
    pick_id: pick.pick_id,
    league_code: pick.league_code,
    league_name: pick.league_name,
    home_team: pick.home_team,
    away_team: pick.away_team,
    kickoff_utc: pick.kickoff_utc,
    market: pick.market,
    confidence_tier: pick.confidence_tier,
    ev_pct: pick.ev_pct,
    seal_hash: (pick.seal_hash ?? '').slice(0, 12),
    isLocked: true,
  };
}

export function sanitizeHomepageOpenPicks(
  picks: ReadonlyArray<LedgerPick | OpenPick>
): HomepageSanitizedPick[] {
  const out: HomepageSanitizedPick[] = [];
  for (const pick of picks) {
    const safe = sanitizeHomepageOpenPick(pick);
    if (safe) out.push(safe);
  }
  return out;
}

export function sanitizeHomepageLockedPicks(
  picks: ReadonlyArray<LockedPick>
): HomepageSanitizedLockedPick[] {
  const out: HomepageSanitizedLockedPick[] = [];
  for (const pick of picks) {
    const safe = sanitizeHomepageLockedPick(pick);
    if (safe) out.push(safe);
  }
  return out;
}

/**
 * Recursively inspects any object/array structure and returns dot-paths
 * matching any key in `FORBIDDEN_HOMEPAGE_BOOKMAKER_KEYS`.
 */
export function findForbiddenBookmakerKeys(
  value: unknown,
  prefix = '',
  seen = new WeakSet<object>()
): string[] {
  if (!value || typeof value !== 'object') return [];
  if (seen.has(value)) return [];
  seen.add(value);

  const hits: string[] = [];
  if (Array.isArray(value)) {
    value.forEach((item, idx) => {
      hits.push(...findForbiddenBookmakerKeys(item, `${prefix}[${idx}]`, seen));
    });
    return hits;
  }

  for (const [key, nested] of Object.entries(value as Record<string, unknown>)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (FORBIDDEN_KEY_SET.has(key)) {
      hits.push(path);
    }
    hits.push(...findForbiddenBookmakerKeys(nested, path, seen));
  }
  return hits;
}
