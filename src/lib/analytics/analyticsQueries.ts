import { createClient } from '@supabase/supabase-js';
import { Pool } from 'pg';
import {
  aggregateAnalyticsEvents,
  computeMemberRetentionMetrics,
  countryCodeToName,
  normalizeCountryCode,
  rangeStartUtc,
  SOURCE_GROUPS,
  type AnalyticsCampaignRow,
  type AnalyticsDashboardSummary,
  type AnalyticsRange,
  type RawAnalyticsEventRow,
  type SourceGroup,
} from './analyticsCore';
import { listAllMemberProfiles } from '@/lib/onboarding/memberProfileService';
import { aggregateMemberGtmIntelligence } from '@/lib/onboarding/gtmAnalytics';
import { parseAdminEmails } from '@/lib/auth/adminIdentity';

let analyticsPool: Pool | null = null;

function getAnalyticsPool(): Pool | null {
  const rawUrl = process.env.SUPABASE_DB_URL?.trim();
  if (!rawUrl) return null;
  if (analyticsPool) return analyticsPool;

  try {
    const parsed = new URL(rawUrl);
    parsed.searchParams.delete('sslmode');
    analyticsPool = new Pool({
      connectionString: parsed.toString(),
      ssl: { rejectUnauthorized: false },
      max: 2,
      idleTimeoutMillis: 15_000,
      connectionTimeoutMillis: 5_000,
    });
    return analyticsPool;
  } catch {
    return null;
  }
}

function formatUtcDay(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function formatShortLabel(isoDate: string): string {
  const [, month, day] = isoDate.split('-');
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const idx = Number(month) - 1;
  return `${months[idx] ?? month} ${Number(day)}`;
}

async function queryViaPg(
  range: AnalyticsRange,
  nowMs: number,
  adminEmails: string[]
): Promise<AnalyticsDashboardSummary> {
  const pool = getAnalyticsPool();
  if (!pool) {
    throw new Error('PG pool unavailable');
  }

  const sinceIso = rangeStartUtc(range, nowMs).toISOString();
  const daysCount = range === '24h' ? 2 : range === '7d' ? 7 : 30;
  const smokeFilter = `COALESCE(utm_source, '') NOT ILIKE '%rollout_smoke%' AND COALESCE(source_detail, '') NOT ILIKE '%rollout_smoke%'`;

  const [
    kpiRes,
    dailyRes,
    countryRes,
    sourceRes,
    detailRes,
    pageRes,
    authSignupsRes,
    funnelRes,
    campaignRes,
  ] = await Promise.all([
      pool.query(
        `SELECT
           COUNT(*) FILTER (WHERE event_type = 'pageview')::int AS total_pageviews,
           COUNT(DISTINCT visitor_hash) FILTER (WHERE event_type = 'pageview')::int AS unique_visitors,
           COUNT(*) FILTER (WHERE event_type = 'signup')::int AS event_signups
         FROM public.salmo_analytics_events
         WHERE created_at >= $1::timestamptz
           AND ${smokeFilter}`,
        [sinceIso]
      ),
      pool.query(
        `SELECT
           to_char(event_date, 'YYYY-MM-DD') AS day_str,
           COUNT(*) FILTER (WHERE event_type = 'pageview')::int AS pageviews,
           COUNT(DISTINCT visitor_hash) FILTER (WHERE event_type = 'pageview')::int AS unique_visitors,
           COUNT(*) FILTER (WHERE event_type = 'signup')::int AS signups
         FROM public.salmo_analytics_events
         WHERE created_at >= $1::timestamptz
           AND ${smokeFilter}
         GROUP BY 1
         ORDER BY 1 ASC`,
        [sinceIso]
      ),
      pool.query(
        `SELECT country_code, COUNT(*)::int AS cnt
         FROM public.salmo_analytics_events
         WHERE event_type = 'pageview'
           AND created_at >= $1::timestamptz
           AND ${smokeFilter}
         GROUP BY country_code
         ORDER BY cnt DESC, country_code ASC
         LIMIT 15`,
        [sinceIso]
      ),
      pool.query(
        `SELECT source_group, COUNT(*)::int AS cnt
         FROM public.salmo_analytics_events
         WHERE event_type = 'pageview'
           AND created_at >= $1::timestamptz
           AND ${smokeFilter}
         GROUP BY source_group
         ORDER BY cnt DESC, source_group ASC`,
        [sinceIso]
      ),
      pool.query(
        `SELECT source_group, source_detail, COUNT(*)::int AS cnt
         FROM public.salmo_analytics_events
         WHERE event_type = 'pageview'
           AND source_detail IS NOT NULL
           AND created_at >= $1::timestamptz
           AND ${smokeFilter}
         GROUP BY source_group, source_detail
         ORDER BY source_group ASC, cnt DESC`,
        [sinceIso]
      ),
      pool.query(
        `SELECT path, COUNT(*)::int AS cnt
         FROM public.salmo_analytics_events
         WHERE event_type = 'pageview'
           AND created_at >= $1::timestamptz
           AND ${smokeFilter}
         GROUP BY path
         ORDER BY cnt DESC, path ASC
         LIMIT 15`,
        [sinceIso]
      ),
      pool
        .query(
          `SELECT to_char((created_at AT TIME ZONE 'UTC')::date, 'YYYY-MM-DD') AS day_str,
                  COUNT(*)::int AS cnt
           FROM auth.users
           WHERE email_confirmed_at IS NOT NULL
             AND created_at >= $1::timestamptz
             AND NOT (LOWER(COALESCE(email, '')) = ANY($2::text[]))
             AND LOWER(COALESCE(raw_app_meta_data->>'role', '')) NOT IN ('admin', 'superadmin')
           GROUP BY 1
           ORDER BY 1 ASC`,
          [sinceIso, adminEmails]
        )
        .catch(() => ({ rows: [] as Array<{ day_str: string; cnt: number }> })),
      pool
        .query(
          `SELECT
             COUNT(DISTINCT visitor_hash) FILTER (WHERE event_type = 'pageview' AND path ~ '/login(?:$|\\?)')::int AS login_page_visitors,
             COUNT(*) FILTER (WHERE event_type = 'magic_link')::int AS magic_link_requests,
             COUNT(DISTINCT visitor_hash) FILTER (WHERE event_type = 'signup')::int AS signup_visitors,
             COUNT(DISTINCT visitor_hash) FILTER (
               WHERE event_type = 'signup'
                 AND visitor_hash IN (
                   SELECT DISTINCT visitor_hash
                   FROM public.salmo_analytics_events
                   WHERE event_type = 'pageview'
                     AND path LIKE '%/ledger%'
                     AND created_at >= $1::timestamptz
                     AND ${smokeFilter}
                 )
             )::int AS ledger_before_signup_visitors
           FROM public.salmo_analytics_events
           WHERE created_at >= $1::timestamptz
             AND ${smokeFilter}`,
          [sinceIso]
        )
        .catch(() => ({
          rows: [] as Array<{
            login_page_visitors: number;
            magic_link_requests: number;
            signup_visitors: number;
            ledger_before_signup_visitors: number;
          }>,
        })),
      pool
        .query(
          `SELECT utm_campaign, source_group, COUNT(*)::int AS cnt
           FROM public.salmo_analytics_events
           WHERE event_type = 'pageview'
             AND utm_campaign IS NOT NULL
             AND BTRIM(utm_campaign) <> ''
             AND created_at >= $1::timestamptz
             AND ${smokeFilter}
           GROUP BY utm_campaign, source_group
           ORDER BY cnt DESC, utm_campaign ASC
           LIMIT 10`,
          [sinceIso]
        )
        .catch(() => ({
          rows: [] as Array<{ utm_campaign: string; source_group: string; cnt: number }>,
        })),
    ]);

  const kpiRow = kpiRes.rows[0] ?? { total_pageviews: 0, unique_visitors: 0, event_signups: 0 };
  const totalPageviews = Number(kpiRow.total_pageviews) || 0;
  const uniqueVisitors = Number(kpiRow.unique_visitors) || 0;
  const eventSignups = Number(kpiRow.event_signups) || 0;

  const authSignupByDay = new Map<string, number>();
  let authSignupsTotal = 0;
  for (const r of authSignupsRes.rows) {
    const cnt = Number(r.cnt) || 0;
    authSignupByDay.set(String(r.day_str), cnt);
    authSignupsTotal += cnt;
  }

  const freeSignups = Math.max(eventSignups, authSignupsTotal);
  const conversionRatePct =
    uniqueVisitors > 0 ? Number(((freeSignups / uniqueVisitors) * 100).toFixed(2)) : 0;

  const dailyMap = new Map<
    string,
    { pageviews: number; uniqueVisitors: number; eventSignups: number; authSignups: number }
  >();
  for (let i = daysCount - 1; i >= 0; i--) {
    const dayStr = formatUtcDay(new Date(nowMs - i * 86_400_000));
    dailyMap.set(dayStr, { pageviews: 0, uniqueVisitors: 0, eventSignups: 0, authSignups: 0 });
  }
  for (const r of dailyRes.rows) {
    const key = String(r.day_str);
    const existing = dailyMap.get(key) ?? {
      pageviews: 0,
      uniqueVisitors: 0,
      eventSignups: 0,
      authSignups: 0,
    };
    existing.pageviews = Number(r.pageviews) || 0;
    existing.uniqueVisitors = Number(r.unique_visitors) || 0;
    existing.eventSignups = Number(r.signups) || 0;
    dailyMap.set(key, existing);
  }
  for (const [dayStr, cnt] of authSignupByDay.entries()) {
    const existing = dailyMap.get(dayStr) ?? {
      pageviews: 0,
      uniqueVisitors: 0,
      eventSignups: 0,
      authSignups: 0,
    };
    existing.authSignups = cnt;
    dailyMap.set(dayStr, existing);
  }

  const dailyTrend = Array.from(dailyMap.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, b]) => ({
      date,
      label: formatShortLabel(date),
      pageviews: b.pageviews,
      uniqueVisitors: b.uniqueVisitors,
      signups: Math.max(b.eventSignups, b.authSignups),
    }));

  const countries = countryRes.rows.map((r) => {
    const code = normalizeCountryCode({ cfIpCountry: String(r.country_code || 'XX') });
    const count = Number(r.cnt) || 0;
    return {
      code,
      name: countryCodeToName(code),
      count,
      pct: totalPageviews > 0 ? Number(((count / totalPageviews) * 100).toFixed(1)) : 0,
    };
  });

  const detailByGroup = new Map<string, Array<{ detail: string; count: number }>>();
  for (const r of detailRes.rows) {
    const grp = String(r.source_group || 'Other');
    const arr = detailByGroup.get(grp) ?? [];
    if (arr.length < 5 && r.source_detail) {
      arr.push({ detail: String(r.source_detail), count: Number(r.cnt) || 0 });
      detailByGroup.set(grp, arr);
    }
  }

  const sources = sourceRes.rows.map((r) => {
    const rawGroup = String(r.source_group || 'Other');
    const group: SourceGroup = (SOURCE_GROUPS as readonly string[]).includes(rawGroup)
      ? (rawGroup as SourceGroup)
      : 'Other';
    const count = Number(r.cnt) || 0;
    return {
      group,
      count,
      pct: totalPageviews > 0 ? Number(((count / totalPageviews) * 100).toFixed(1)) : 0,
      topDetails: detailByGroup.get(group) ?? [],
    };
  });

  const topPages = pageRes.rows.map((r) => {
    const count = Number(r.cnt) || 0;
    return {
      path: String(r.path || '/'),
      count,
      pct: totalPageviews > 0 ? Number(((count / totalPageviews) * 100).toFixed(1)) : 0,
    };
  });

  const campaigns: AnalyticsCampaignRow[] = (campaignRes.rows ?? []).map((r) => {
    const rawGroup = String(r.source_group || 'Other');
    const sourceGroup: SourceGroup = (SOURCE_GROUPS as readonly string[]).includes(rawGroup)
      ? (rawGroup as SourceGroup)
      : 'Other';
    const count = Number(r.cnt) || 0;
    return {
      campaign: String(r.utm_campaign || ''),
      sourceGroup,
      count,
      pct: totalPageviews > 0 ? Number(((count / totalPageviews) * 100).toFixed(1)) : 0,
    };
  });

  const funnelRow = funnelRes.rows?.[0] ?? {
    login_page_visitors: 0,
    magic_link_requests: 0,
    signup_visitors: 0,
    ledger_before_signup_visitors: 0,
  };
  const signupVisitors = Number(funnelRow.signup_visitors) || 0;
  const ledgerBeforeSignupVisitors = Number(funnelRow.ledger_before_signup_visitors) || 0;
  const ledgerBeforeSignupPct =
    signupVisitors > 0 ? Number(((ledgerBeforeSignupVisitors / signupVisitors) * 100).toFixed(1)) : 0;

  return {
    range,
    generatedAtUtc: new Date(nowMs).toISOString(),
    kpis: {
      totalPageviews,
      uniqueVisitors,
      freeSignups,
      conversionRatePct,
    },
    dailyTrend,
    countries,
    sources,
    topPages,
    campaigns,
    funnel: {
      visitors: uniqueVisitors,
      loginPageVisitors: Number(funnelRow.login_page_visitors) || 0,
      magicLinkRequests: Number(funnelRow.magic_link_requests) || 0,
      freeSignups,
      onboardingCompleted: 0,
      ledgerBeforeSignupPct,
    },
  };
}

async function queryViaSupabaseRest(range: AnalyticsRange, nowMs: number): Promise<AnalyticsDashboardSummary> {
  const url = (process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL)?.trim();
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY?.trim();
  if (!url || !serviceKey) {
    return aggregateAnalyticsEvents({ events: [], range, nowMs });
  }

  const db = createClient(url, serviceKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const sinceIso = rangeStartUtc(range, nowMs).toISOString();

  const { data } = await db
    .from('salmo_analytics_events')
    .select('created_at,event_date,event_type,visitor_hash,path,country_code,source_group,source_detail,utm_source,utm_campaign')
    .gte('created_at', sinceIso)
    .order('created_at', { ascending: false })
    .limit(10000);

  return aggregateAnalyticsEvents({
    events: (data ?? []) as RawAnalyticsEventRow[],
    range,
    nowMs,
  });
}

export async function getAdminAnalyticsSummary(range: AnalyticsRange): Promise<AnalyticsDashboardSummary> {
  const nowMs = Date.now();
  const adminEmails = parseAdminEmails(process.env.ADMIN_EMAILS);
  const adminEmailSet = new Set(adminEmails);

  const [traffic, profiles] = await Promise.all([
    (async () => {
      try {
        if (process.env.SUPABASE_DB_URL?.trim()) {
          return await queryViaPg(range, nowMs, adminEmails);
        }
      } catch (err) {
        console.error('[analytics] pg aggregation failed, falling back to REST:', err instanceof Error ? err.message : 'unknown');
      }
      return queryViaSupabaseRest(range, nowMs);
    })(),
    listAllMemberProfiles().catch((err) => {
      console.error('[analytics] member profiles query failed:', err instanceof Error ? err.message : 'unknown');
      return [];
    }),
  ]);

  const nonAdminProfiles = profiles.filter(
    (p) => !adminEmailSet.has((p.email || '').trim().toLowerCase())
  );
  const retentionStats = computeMemberRetentionMetrics(nonAdminProfiles, nowMs);

  return {
    ...traffic,
    funnel: {
      visitors: traffic.funnel?.visitors ?? traffic.kpis.uniqueVisitors,
      loginPageVisitors: traffic.funnel?.loginPageVisitors ?? 0,
      magicLinkRequests: traffic.funnel?.magicLinkRequests ?? 0,
      freeSignups: traffic.kpis.freeSignups,
      onboardingCompleted: retentionStats.onboardingCompleted,
      ledgerBeforeSignupPct: traffic.funnel?.ledgerBeforeSignupPct ?? 0,
    },
    retention: {
      nonAdminMembers: retentionStats.nonAdminMembers,
      returningMembers: retentionStats.returningMembers,
      returningRatePct: retentionStats.returningRatePct,
      active7dMembers: retentionStats.active7dMembers,
      avgLoginsPerMember: retentionStats.avgLoginsPerMember,
    },
    gtm: aggregateMemberGtmIntelligence(nonAdminProfiles),
  };
}
