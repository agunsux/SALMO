// src/lib/archive/supabaseArchiveClient.ts
// SALMO / HandicapLab — Server-Side Read-Only Repository for `archive` Schema
//
// Architectural Decision (PostgREST Isolation):
//   We connect via direct parameterized `pg.Pool` using `SUPABASE_DB_URL` (Supabase Session
//   Pooler port 5432) rather than `@supabase/supabase-js` `.schema('archive')`.
//   This keeps the `archive` schema 100% hidden from PostgREST (no need to add `archive` to
//   Supabase "Exposed schemas"), guarantees zero public REST attack surface, avoids ORM bloat,
//   and enforces strict SQL + runtime LeakageGuard invariants.

import { Pool } from 'pg';
import {
  AHSettlementResult,
  ArchiveAHSide,
  ArchiveAHOutcome,
  ArchiveLeague,
  ArchiveOutcome1X2,
  ArchiveQueryable,
  CanonicalHistoricalMatch,
  LeagueQueryOptions,
  SharpBenchmarkSource,
  TeamHistoryQueryOptions,
  TeamPointInTimeMatch,
  WalkForwardSplit,
  WalkForwardSplitOptions,
} from './types';

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

export class LeakageGuardError extends Error {
  constructor(message: string) {
    super(`[LeakageGuard] ${message}`);
    this.name = 'LeakageGuardError';
  }
}

let archivePoolInstance: Pool | null = null;

function isLocalHostname(hostname: string): boolean {
  const h = hostname.toLowerCase();
  return h === '127.0.0.1' || h === 'localhost' || h === '::1';
}

/**
 * Returns a singleton read-only PostgreSQL pool bound to `SUPABASE_DB_URL`
 * (falling back to `LOCAL_POSTGRES_URL` only in local/test runtimes).
 */
export function getArchivePool(): Pool {
  if (archivePoolInstance) {
    return archivePoolInstance;
  }

  const connectionString =
    process.env.SUPABASE_DB_URL?.trim() ||
    (process.env.NODE_ENV === 'test' ? process.env.LOCAL_POSTGRES_URL?.trim() : undefined);

  if (!connectionString) {
    throw new Error(
      '[ArchiveClient] SUPABASE_DB_URL is not configured. Set SUPABASE_DB_URL to your Supabase Session Pooler URI (port 5432).'
    );
  }

  let sslConfig: false | { rejectUnauthorized: boolean } = { rejectUnauthorized: false };
  let normalizedConnectionString = connectionString;
  try {
    const parsed = new URL(connectionString);
    if (isLocalHostname(parsed.hostname)) {
      sslConfig = false;
    } else {
      const mode = parsed.searchParams.get('sslmode')?.toLowerCase();
      if (mode === 'disable') {
        sslConfig = false;
      } else if (mode === 'verify-full') {
        sslConfig = { rejectUnauthorized: true };
      } else {
        // Strip sslmode=require/prefer so pg-connection-string does not override ssl.rejectUnauthorized
        // when connecting to Supabase Session Pooler.
        parsed.searchParams.delete('sslmode');
        normalizedConnectionString = parsed.toString();
        sslConfig = { rejectUnauthorized: false };
      }
    }
  } catch {
    throw new Error('[ArchiveClient] SUPABASE_DB_URL is not a valid PostgreSQL URI.');
  }

  archivePoolInstance = new Pool({
    connectionString: normalizedConnectionString,
    ssl: sslConfig,
    max: 10,
    idleTimeoutMillis: 30_000,
    connectionTimeoutMillis: 10_000,
  });

  return archivePoolInstance;
}

export async function closeArchivePool(): Promise<void> {
  if (archivePoolInstance) {
    await archivePoolInstance.end();
    archivePoolInstance = null;
  }
}

export function assertValidIsoDate(dateStr: string | undefined | null, fieldName: string): string {
  if (!dateStr || typeof dateStr !== 'string' || !ISO_DATE_RE.test(dateStr.trim())) {
    throw new LeakageGuardError(
      `Invalid or missing ${fieldName}: expected ISO date 'YYYY-MM-DD', received ${JSON.stringify(dateStr)}.`
    );
  }
  const normalized = dateStr.trim();
  const parsed = Date.parse(`${normalized}T00:00:00.000Z`);
  if (Number.isNaN(parsed)) {
    throw new LeakageGuardError(`Unparseable ${fieldName}: '${normalized}'.`);
  }
  return normalized;
}

function toNullableNumber(val: unknown): number | null {
  if (val === null || val === undefined || val === '') return null;
  const n = Number(val);
  return Number.isFinite(n) ? n : null;
}

function toIsoDateString(val: unknown): string {
  if (val instanceof Date) {
    // node-postgres parses PG DATE columns at local midnight; use calendar components to avoid UTC day shift
    const y = val.getFullYear();
    const m = String(val.getMonth() + 1).padStart(2, '0');
    const d = String(val.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }
  const str = String(val ?? '').trim();
  return str.length >= 10 ? str.slice(0, 10) : str;
}

function toNullableIsoTimestamp(val: unknown): string | null {
  if (val === null || val === undefined) return null;
  if (val instanceof Date) return val.toISOString();
  const str = String(val).trim();
  return str || null;
}

function mapCanonicalRow(row: Record<string, unknown>): CanonicalHistoricalMatch {
  return {
    matchUid: String(row.match_uid),
    leagueCode: String(row.league_code),
    seasonCode: String(row.season_code),
    matchDate: toIsoDateString(row.match_date_iso ?? row.match_date),
    kickoffUtc: toNullableIsoTimestamp(row.kickoff_utc),
    homeTeamId: String(row.home_team_id),
    awayTeamId: String(row.away_team_id),
    homeTeamName: String(row.home_team_name),
    awayTeamName: String(row.away_team_name),
    homeGoals: Number(row.home_goals),
    awayGoals: Number(row.away_goals),
    htHomeGoals: toNullableNumber(row.ht_home_goals),
    htAwayGoals: toNullableNumber(row.ht_away_goals),
    outcome1x2: String(row.outcome_1x2) as ArchiveOutcome1X2,
    bttsYes: Boolean(row.btts_yes),
    over25: Boolean(row.over_25),
    goalDiff: Number(row.goal_diff),
    xg: {
      homeXg: toNullableNumber(row.home_xg),
      awayXg: toNullableNumber(row.away_xg),
      homeNpxg: toNullableNumber(row.home_npxg),
      awayNpxg: toNullableNumber(row.away_npxg),
      homeShots: toNullableNumber(row.home_shots),
      awayShots: toNullableNumber(row.away_shots),
      homeSot: toNullableNumber(row.home_sot),
      awaySot: toNullableNumber(row.away_sot),
      homePpda: toNullableNumber(row.home_ppda),
      awayPpda: toNullableNumber(row.away_ppda),
      homeDeep: toNullableNumber(row.home_deep),
      awayDeep: toNullableNumber(row.away_deep),
    },
    pinnacleOdds: {
      open1x2: {
        home: toNullableNumber(row.pin_open_h),
        draw: toNullableNumber(row.pin_open_d),
        away: toNullableNumber(row.pin_open_a),
      },
      close1x2: {
        home: toNullableNumber(row.pin_close_h),
        draw: toNullableNumber(row.pin_close_d),
        away: toNullableNumber(row.pin_close_a),
      },
      openOu25: {
        over: toNullableNumber(row.pin_open_over25),
        under: toNullableNumber(row.pin_open_under25),
      },
      closeOu25: {
        over: toNullableNumber(row.pin_close_over25),
        under: toNullableNumber(row.pin_close_under25),
      },
      openAh: {
        line: toNullableNumber(row.ah_line_open),
        home: toNullableNumber(row.pin_open_ah_home),
        away: toNullableNumber(row.pin_open_ah_away),
      },
      closeAh: {
        line: toNullableNumber(row.ah_line_close),
        home: toNullableNumber(row.pin_close_ah_home),
        away: toNullableNumber(row.pin_close_ah_away),
      },
      overroundClose: {
        oneXTwo: toNullableNumber(row.pin_overround_1x2_close),
        ou25: toNullableNumber(row.pin_overround_ou25_close),
        ah: toNullableNumber(row.pin_overround_ah_close),
      },
    },
    deviggedProbabilities: {
      open1x2: {
        home: toNullableNumber(row.pin_open_prob_h),
        draw: toNullableNumber(row.pin_open_prob_d),
        away: toNullableNumber(row.pin_open_prob_a),
      },
      close1x2: {
        home: toNullableNumber(row.pin_close_prob_h),
        draw: toNullableNumber(row.pin_close_prob_d),
        away: toNullableNumber(row.pin_close_prob_a),
      },
      openOu25: {
        over: toNullableNumber(row.pin_open_prob_over25),
        under: toNullableNumber(row.pin_open_prob_under25),
      },
      closeOu25: {
        over: toNullableNumber(row.pin_close_prob_over25),
        under: toNullableNumber(row.pin_close_prob_under25),
      },
      openAh: {
        home: toNullableNumber(row.pin_open_prob_ah_home),
        away: toNullableNumber(row.pin_open_prob_ah_away),
      },
      closeAh: {
        home: toNullableNumber(row.pin_close_prob_ah_home),
        away: toNullableNumber(row.pin_close_prob_ah_away),
      },
    },
    softOdds: {
      b365Open1x2: {
        home: toNullableNumber(row.b365_h),
        draw: toNullableNumber(row.b365_d),
        away: toNullableNumber(row.b365_a),
      },
      b365Close1x2: {
        home: toNullableNumber(row.b365_ch),
        draw: toNullableNumber(row.b365_cd),
        away: toNullableNumber(row.b365_ca),
      },
      b365Ou25: {
        over: toNullableNumber(row.b365_over_25),
        under: toNullableNumber(row.b365_under_25),
      },
      b365Ah: {
        home: toNullableNumber(row.b365_ahh),
        away: toNullableNumber(row.b365_aha),
      },
      max1x2: {
        home: toNullableNumber(row.max_h),
        draw: toNullableNumber(row.max_d),
        away: toNullableNumber(row.max_a),
      },
      avg1x2: {
        home: toNullableNumber(row.avg_h),
        draw: toNullableNumber(row.avg_d),
        away: toNullableNumber(row.avg_a),
      },
      maxOu25: {
        over: toNullableNumber(row.max_over_25),
        under: toNullableNumber(row.max_under_25),
      },
      maxAh: {
        home: toNullableNumber(row.max_ahh),
        away: toNullableNumber(row.max_aha),
      },
    },
    sharpProbabilities: {
      open1x2Source: (row.sharp_open_source_1x2 as SharpBenchmarkSource) ?? null,
      open1x2: {
        home: toNullableNumber(row.sharp_open_prob_h),
        draw: toNullableNumber(row.sharp_open_prob_d),
        away: toNullableNumber(row.sharp_open_prob_a),
      },
      close1x2Source: (row.sharp_close_source_1x2 as SharpBenchmarkSource) ?? null,
      close1x2: {
        home: toNullableNumber(row.sharp_close_prob_h),
        draw: toNullableNumber(row.sharp_close_prob_d),
        away: toNullableNumber(row.sharp_close_prob_a),
      },
      openOu25Source: (row.sharp_open_source_ou25 as SharpBenchmarkSource) ?? null,
      openOu25: {
        over: toNullableNumber(row.sharp_open_prob_over25),
        under: toNullableNumber(row.sharp_open_prob_under25),
      },
      closeOu25Source: (row.sharp_close_source_ou25 as SharpBenchmarkSource) ?? null,
      closeOu25: {
        over: toNullableNumber(row.sharp_close_prob_over25),
        under: toNullableNumber(row.sharp_close_prob_under25),
      },
      openAhSource: (row.sharp_open_source_ah as SharpBenchmarkSource) ?? null,
      openAhLine: toNullableNumber(row.sharp_open_ah_line),
      openAh: {
        home: toNullableNumber(row.sharp_open_prob_ah_home),
        away: toNullableNumber(row.sharp_open_prob_ah_away),
      },
      closeAhSource: (row.sharp_close_source_ah as SharpBenchmarkSource) ?? null,
      closeAhLine: toNullableNumber(row.sharp_close_ah_line),
      closeAh: {
        home: toNullableNumber(row.sharp_close_prob_ah_home),
        away: toNullableNumber(row.sharp_close_prob_ah_away),
      },
    },
    hasPinnacleClose: Boolean(row.has_pinnacle_close),
    hasSharpClose: Boolean(row.has_sharp_close),
    hasXg: Boolean(row.has_xg),
    understatMatchId: toNullableNumber(row.understat_match_id),
    updatedAt: toNullableIsoTimestamp(row.updated_at) || '',
  };
}

/**
 * Pure Asian Handicap quarter-line settlement helper.
 * Supports full (0, +/-1), half (+/-0.5, +/-1.5), and quarter (+/-0.25, +/-0.75) lines.
 * `line` is interpreted as the selected `side`'s handicap line.
 */
export function settleAsianHandicap(
  homeGoals: number,
  awayGoals: number,
  line: number,
  side: ArchiveAHSide
): AHSettlementResult {
  if (homeGoals < 0 || awayGoals < 0 || !Number.isInteger(homeGoals) || !Number.isInteger(awayGoals)) {
    throw new Error(`Invalid goal counts: home=${homeGoals}, away=${awayGoals}`);
  }
  const scaled = line * 4;
  if (Math.abs(scaled - Math.round(scaled)) > 1e-6) {
    throw new Error(`AH line must be a multiple of 0.25, received ${line}`);
  }

  const diff = side === 'home' ? homeGoals - awayGoals : awayGoals - homeGoals;
  const quarterUnits = Math.abs(Math.round(scaled));

  if (quarterUnits % 2 === 1) {
    const adj1 = diff + (line - 0.25);
    const adj2 = diff + (line + 0.25);
    const r1 = adj1 > 1e-9 ? 1 : adj1 < -1e-9 ? -1 : 0;
    const r2 = adj2 > 1e-9 ? 1 : adj2 < -1e-9 ? -1 : 0;
    const score = r1 + r2;

    if (score === 2) return { outcome: 'WIN', pnlMultiplier: 1.0 };
    if (score === 1) return { outcome: 'HALF_WIN', pnlMultiplier: 0.5 };
    if (score === 0) return { outcome: 'PUSH', pnlMultiplier: 0.0 };
    if (score === -1) return { outcome: 'HALF_LOSS', pnlMultiplier: -0.5 };
    return { outcome: 'LOSS', pnlMultiplier: -1.0 };
  }

  const adj = diff + line;
  if (adj > 1e-9) return { outcome: 'WIN', pnlMultiplier: 1.0 };
  if (adj < -1e-9) return { outcome: 'LOSS', pnlMultiplier: -1.0 };
  return { outcome: 'PUSH', pnlMultiplier: 0.0 };
}

/**
 * Exact unit PnL for a settled Asian Handicap wager at given decimal odds.
 */
export function calculateAhProfit(
  outcome: ArchiveAHOutcome,
  decimalOdds: number,
  stake = 1.0
): number {
  if (!Number.isFinite(decimalOdds) || decimalOdds <= 1.0) {
    throw new Error(`Invalid decimal odds: ${decimalOdds}`);
  }
  switch (outcome) {
    case 'WIN':
      return Number(((decimalOdds - 1) * stake).toFixed(6));
    case 'HALF_WIN':
      return Number((((decimalOdds - 1) / 2) * stake).toFixed(6));
    case 'PUSH':
      return 0;
    case 'HALF_LOSS':
      return Number((-0.5 * stake).toFixed(6));
    case 'LOSS':
      return Number((-1.0 * stake).toFixed(6));
  }
}

/**
 * Read-only, LeakageGuard-enforced repository over `archive.matches_canonical`.
 * Designed for consumption by ReplayEngine, FeatureStore, and BenchmarkEngine.
 */
export class SupabaseArchiveRepository {
  private readonly db: ArchiveQueryable;

  constructor(db?: ArchiveQueryable) {
    this.db = db ?? getArchivePool();
  }

  /**
   * Lists configured leagues from `archive.leagues`.
   */
  public async getLeagues(activeOnly = true): Promise<ArchiveLeague[]> {
    const where = activeOnly ? 'WHERE is_active = TRUE' : '';
    const { rows } = await this.db.query(
      `
      SELECT league_code, league_name, country, tier, understat_slug, api_football_league_id, is_active
      FROM archive.leagues
      ${where}
      ORDER BY tier ASC, league_code ASC;
      `
    );

    return rows.map((r) => ({
      leagueCode: String(r.league_code),
      leagueName: String(r.league_name),
      country: String(r.country),
      tier: Number(r.tier) as 1 | 2,
      understatSlug: r.understat_slug ? String(r.understat_slug) : null,
      apiFootballLeagueId: toNullableNumber(r.api_football_league_id),
      isActive: Boolean(r.is_active),
    }));
  }

  /**
   * Fetch canonical historical matches for a league in strict chronological order.
   */
  public async getHistoricalMatchesByLeague(
    leagueCode: string,
    options: LeagueQueryOptions = {}
  ): Promise<CanonicalHistoricalMatch[]> {
    const code = leagueCode.trim().toUpperCase();
    if (!code) {
      throw new Error('[ArchiveRepository] leagueCode is required.');
    }

    const conditions: string[] = ['league_code = $1'];
    const params: unknown[] = [code];
    let idx = 2;

    if (options.seasons && options.seasons.length > 0) {
      conditions.push(`season_code = ANY($${idx}::text[])`);
      params.push(options.seasons);
      idx++;
    }

    if (options.fromDate) {
      const from = assertValidIsoDate(options.fromDate, 'fromDate');
      conditions.push(`match_date >= $${idx}::date`);
      params.push(from);
      idx++;
    }

    if (options.toDate) {
      const to = assertValidIsoDate(options.toDate, 'toDate');
      conditions.push(`match_date <= $${idx}::date`);
      params.push(to);
      idx++;
    }

    let exclusiveBefore: string | null = null;
    if (options.beforeDate) {
      exclusiveBefore = assertValidIsoDate(options.beforeDate, 'beforeDate');
      conditions.push(`match_date < $${idx}::date`);
      params.push(exclusiveBefore);
      idx++;
    }

    if (options.requirePinnacleClose) {
      conditions.push('has_pinnacle_close = TRUE');
    }

    if (options.requireSharpClose) {
      conditions.push('has_sharp_close = TRUE');
    }

    if (options.requireXg) {
      conditions.push('has_xg = TRUE');
    }

    let limitClause = '';
    if (options.limit !== undefined) {
      if (!Number.isInteger(options.limit) || options.limit <= 0) {
        throw new Error(`[ArchiveRepository] limit must be a positive integer, got ${options.limit}`);
      }
      limitClause = `LIMIT $${idx}`;
      params.push(options.limit);
      idx++;
    }

    const sql = `
      SELECT *, TO_CHAR(match_date, 'YYYY-MM-DD') AS match_date_iso
      FROM archive.matches_canonical
      WHERE ${conditions.join(' AND ')}
      ORDER BY match_date ASC, kickoff_utc ASC NULLS LAST, match_uid ASC
      ${limitClause};
    `;

    const { rows } = await this.db.query(sql, params);
    const matches = rows.map(mapCanonicalRow);

    // Defensive runtime LeakageGuard check
    if (exclusiveBefore) {
      for (const m of matches) {
        if (m.matchDate >= exclusiveBefore) {
          throw new LeakageGuardError(
            `Query violation: match ${m.matchUid} (${m.matchDate}) leaked past beforeDate=${exclusiveBefore}.`
          );
        }
      }
    }

    return matches;
  }

  /**
   * Returns a strictly causal walk-forward split:
   * - `train`: all matches with `match_date < splitDate`
   * - `validation`: all matches with `match_date >= splitDate` (and `< validationBeforeDate` if specified)
   */
  public async getWalkForwardSplit(
    leagueCode: string,
    splitDate: string,
    options: WalkForwardSplitOptions = {}
  ): Promise<WalkForwardSplit> {
    const validSplit = assertValidIsoDate(splitDate, 'splitDate');

    const [train, validation] = await Promise.all([
      this.getHistoricalMatchesByLeague(leagueCode, {
        seasons: options.seasons,
        fromDate: options.trainFromDate,
        beforeDate: validSplit,
        requirePinnacleClose: options.requirePinnacleClose,
        requireSharpClose: options.requireSharpClose,
        requireXg: options.requireXg,
      }),
      this.getHistoricalMatchesByLeague(leagueCode, {
        seasons: options.seasons,
        fromDate: validSplit,
        beforeDate: options.validationBeforeDate,
        requirePinnacleClose: options.requirePinnacleClose,
        requireSharpClose: options.requireSharpClose,
        requireXg: options.requireXg,
      }),
    ]);

    // Defensive LeakageGuard boundary invariant
    for (const m of train) {
      if (m.matchDate >= validSplit) {
        throw new LeakageGuardError(
          `Walk-forward train leakage: ${m.matchUid} (${m.matchDate}) >= splitDate (${validSplit}).`
        );
      }
    }
    for (const m of validation) {
      if (m.matchDate < validSplit) {
        throw new LeakageGuardError(
          `Walk-forward validation ordering violation: ${m.matchUid} (${m.matchDate}) < splitDate (${validSplit}).`
        );
      }
    }

    return {
      leagueCode: leagueCode.trim().toUpperCase(),
      splitDate: validSplit,
      train,
      validation,
    };
  }

  /**
   * Returns a team's strictly point-in-time historical match log BEFORE `beforeDate`.
   * Enforces `match_date < $beforeDate` both in parameterized SQL and runtime assertion.
   */
  public async getTeamPointInTimeHistory(
    teamId: string,
    options: TeamHistoryQueryOptions
  ): Promise<TeamPointInTimeMatch[]> {
    const cleanTeamId = teamId.trim();
    if (!cleanTeamId) {
      throw new Error('[ArchiveRepository] teamId is required.');
    }
    const beforeDate = assertValidIsoDate(options?.beforeDate, 'beforeDate');
    const venue = options.venue ?? 'all';

    const params: unknown[] = [cleanTeamId, beforeDate];
    let idx = 3;

    let teamPredicate: string;
    if (venue === 'home') {
      teamPredicate = 'home_team_id = $1';
    } else if (venue === 'away') {
      teamPredicate = 'away_team_id = $1';
    } else {
      teamPredicate = '(home_team_id = $1 OR away_team_id = $1)';
    }

    const conditions: string[] = [teamPredicate, 'match_date < $2::date'];

    if (options.leagueCode) {
      conditions.push(`league_code = $${idx}`);
      params.push(options.leagueCode.trim().toUpperCase());
      idx++;
    }

    let limitClause = '';
    if (options.limit !== undefined) {
      if (!Number.isInteger(options.limit) || options.limit <= 0) {
        throw new Error(`[ArchiveRepository] limit must be a positive integer, got ${options.limit}`);
      }
      limitClause = `LIMIT $${idx}`;
      params.push(options.limit);
      idx++;
    }

    // Fetch most recent N matches prior to beforeDate, then return in strict chronological order
    const sql = `
      SELECT *, TO_CHAR(match_date, 'YYYY-MM-DD') AS match_date_iso
      FROM archive.matches_canonical
      WHERE ${conditions.join(' AND ')}
      ORDER BY match_date DESC, kickoff_utc DESC NULLS LAST, match_uid DESC
      ${limitClause};
    `;

    const { rows } = await this.db.query(sql, params);
    const orderedRows = [...rows].reverse();

    const history: TeamPointInTimeMatch[] = [];
    for (const raw of orderedRows) {
      const m = mapCanonicalRow(raw);

      // Zero Look-Ahead runtime enforcement
      if (m.matchDate >= beforeDate) {
        throw new LeakageGuardError(
          `Team PIT history leakage: match ${m.matchUid} (${m.matchDate}) >= beforeDate (${beforeDate}).`
        );
      }

      const isHome = m.homeTeamId === cleanTeamId;
      const goalsFor = isHome ? m.homeGoals : m.awayGoals;
      const goalsAgainst = isHome ? m.awayGoals : m.homeGoals;
      const points: 0 | 1 | 3 = goalsFor > goalsAgainst ? 3 : goalsFor === goalsAgainst ? 1 : 0;

      history.push({
        matchUid: m.matchUid,
        leagueCode: m.leagueCode,
        seasonCode: m.seasonCode,
        matchDate: m.matchDate,
        kickoffUtc: m.kickoffUtc,
        teamId: cleanTeamId,
        teamName: isHome ? m.homeTeamName : m.awayTeamName,
        opponentId: isHome ? m.awayTeamId : m.homeTeamId,
        opponentName: isHome ? m.awayTeamName : m.homeTeamName,
        isHome,
        goalsFor,
        goalsAgainst,
        xgFor: isHome ? m.xg.homeXg : m.xg.awayXg,
        xgAgainst: isHome ? m.xg.awayXg : m.xg.homeXg,
        npxgFor: isHome ? m.xg.homeNpxg : m.xg.awayNpxg,
        npxgAgainst: isHome ? m.xg.awayNpxg : m.xg.homeNpxg,
        shotsFor: isHome ? m.xg.homeShots : m.xg.awayShots,
        shotsAgainst: isHome ? m.xg.awayShots : m.xg.homeShots,
        sotFor: isHome ? m.xg.homeSot : m.xg.awaySot,
        sotAgainst: isHome ? m.xg.awaySot : m.xg.homeSot,
        ppda: isHome ? m.xg.homePpda : m.xg.awayPpda,
        points,
      });
    }

    return history;
  }
}

// Convenience functional exports delegating to the singleton repository
export async function getHistoricalMatchesByLeague(
  leagueCode: string,
  options: LeagueQueryOptions = {},
  db?: ArchiveQueryable
): Promise<CanonicalHistoricalMatch[]> {
  return new SupabaseArchiveRepository(db).getHistoricalMatchesByLeague(leagueCode, options);
}

export async function getWalkForwardSplit(
  leagueCode: string,
  splitDate: string,
  options: WalkForwardSplitOptions = {},
  db?: ArchiveQueryable
): Promise<WalkForwardSplit> {
  return new SupabaseArchiveRepository(db).getWalkForwardSplit(leagueCode, splitDate, options);
}

export async function getTeamPointInTimeHistory(
  teamId: string,
  options: TeamHistoryQueryOptions,
  db?: ArchiveQueryable
): Promise<TeamPointInTimeMatch[]> {
  return new SupabaseArchiveRepository(db).getTeamPointInTimeHistory(teamId, options);
}
