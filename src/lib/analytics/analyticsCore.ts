import crypto from 'node:crypto';
import type { GtmMemberIntelligenceSummary } from '@/lib/onboarding/gtmAnalytics';

export const SOURCE_GROUPS = [
  'Reddit',
  'Telegram',
  'Discord',
  'X / Twitter',
  'Google Search',
  'AI / LLM',
  'Direct',
  'Other',
] as const;

export type SourceGroup = (typeof SOURCE_GROUPS)[number];
export type AnalyticsRange = '24h' | '7d' | '30d';

export interface RawAnalyticsEventRow {
  created_at: string;
  event_date: string;
  event_type: 'pageview' | 'signup' | 'magic_link';
  visitor_hash: string;
  path: string;
  country_code: string;
  source_group: string;
  source_detail: string | null;
  utm_source?: string | null;
  utm_medium?: string | null;
  utm_campaign?: string | null;
}

export interface AnalyticsCampaignRow {
  campaign: string;
  sourceGroup: SourceGroup;
  count: number;
  pct: number;
}

export interface AnalyticsFunnelSummary {
  visitors: number;
  loginPageVisitors: number;
  magicLinkRequests: number;
  freeSignups: number;
  onboardingCompleted: number;
  ledgerBeforeSignupPct: number;
}

export interface MemberRetentionSummary {
  nonAdminMembers: number;
  returningMembers: number;
  returningRatePct: number;
  active7dMembers: number;
  avgLoginsPerMember: number;
}

export interface AnalyticsDashboardSummary {
  range: AnalyticsRange;
  generatedAtUtc: string;
  kpis: {
    totalPageviews: number;
    uniqueVisitors: number;
    freeSignups: number;
    conversionRatePct: number;
  };
  dailyTrend: Array<{
    date: string;
    label: string;
    pageviews: number;
    uniqueVisitors: number;
    signups: number;
  }>;
  countries: Array<{
    code: string;
    name: string;
    count: number;
    pct: number;
  }>;
  sources: Array<{
    group: SourceGroup;
    count: number;
    pct: number;
    topDetails: Array<{ detail: string; count: number }>;
  }>;
  topPages: Array<{
    path: string;
    count: number;
    pct: number;
  }>;
  campaigns?: AnalyticsCampaignRow[];
  funnel?: AnalyticsFunnelSummary;
  retention?: MemberRetentionSummary;
  gtm?: GtmMemberIntelligenceSummary;
}

const BOT_UA_RE =
  /(bot|crawler|spider|slurp|bingpreview|mediapartners-google|adsbot|apis-google|duckduckbot|baiduspider|yandex|ahrefs|semrush|mj12bot|dotbot|petalbot|bytespider|gptbot|claudebot|anthropic-ai|perplexitybot|ccbot|facebookexternalhit|facebot|twitterbot|linkedinbot|discordbot|telegrambot|whatsapp|slackbot|applebot|headlesschrome|phantomjs|puppeteer|playwright|selenium|lighthouse|pingdom|uptimerobot|statuscake|datadog|newrelic|curl\/|wget\/|python-requests|python-urllib|httpx|aiohttp|go-http-client|java\/|axios\/|node-fetch|undici)/i;

const INVALID_COUNTRY_CODES = new Set(['XX', 'T1', 'A1', 'A2', 'ZZ']);

const IGNORED_PATH_PREFIXES = ['/api/', '/_next/', '/admin', '/auth/'];

const COUNTRY_FALLBACK_NAMES: Record<string, string> = {
  XX: 'Unknown',
  US: 'United States',
  GB: 'United Kingdom',
  ID: 'Indonesia',
  DE: 'Germany',
  IT: 'Italy',
  ES: 'Spain',
  FR: 'France',
  BR: 'Brazil',
  TR: 'Turkey',
  NL: 'Netherlands',
  PT: 'Portugal',
  BE: 'Belgium',
  CA: 'Canada',
  AU: 'Australia',
  SG: 'Singapore',
  MY: 'Malaysia',
  VN: 'Vietnam',
  TH: 'Thailand',
  PH: 'Philippines',
  IN: 'India',
  PL: 'Poland',
  SE: 'Sweden',
  NO: 'Norway',
  DK: 'Denmark',
  IE: 'Ireland',
  CH: 'Switzerland',
  AT: 'Austria',
  MX: 'Mexico',
  AR: 'Argentina',
  CO: 'Colombia',
  NG: 'Nigeria',
  ZA: 'South Africa',
  JP: 'Japan',
  KR: 'South Korea',
};

let regionDisplayNames: Intl.DisplayNames | null = null;

export function countryCodeToName(code: string | null | undefined): string {
  const clean = (code || 'XX').trim().toUpperCase();
  if (!/^[A-Z]{2}$/.test(clean) || INVALID_COUNTRY_CODES.has(clean)) {
    return 'Unknown';
  }
  if (COUNTRY_FALLBACK_NAMES[clean]) {
    return COUNTRY_FALLBACK_NAMES[clean];
  }
  try {
    if (!regionDisplayNames && typeof Intl !== 'undefined' && typeof Intl.DisplayNames === 'function') {
      regionDisplayNames = new Intl.DisplayNames(['en'], { type: 'region' });
    }
    return regionDisplayNames?.of(clean) || clean;
  } catch {
    return clean;
  }
}

export function isBotUserAgent(ua: string | null | undefined): boolean {
  if (!ua) return true;
  const trimmed = ua.trim();
  if (trimmed.length < 10) return true;
  return BOT_UA_RE.test(trimmed);
}

export function normalizeCountryCode(input: {
  cfIpCountry?: string | null;
  vercelIpCountry?: string | null;
}): string {
  for (const raw of [input.cfIpCountry, input.vercelIpCountry]) {
    if (!raw) continue;
    const code = raw.trim().toUpperCase();
    if (/^[A-Z]{2}$/.test(code) && !INVALID_COUNTRY_CODES.has(code)) {
      return code;
    }
  }
  return 'XX';
}

export function isInternalOrSmokeTraffic(input: {
  utmSource?: string | null;
  utmCampaign?: string | null;
  sourceDetail?: string | null;
  bodySourceDetail?: string | null;
}): boolean {
  const candidates = [
    input.utmSource,
    input.utmCampaign,
    input.sourceDetail,
    input.bodySourceDetail,
  ];
  return candidates.some(
    (value) => typeof value === 'string' && value.toLowerCase().includes('rollout_smoke')
  );
}

export function normalizeAnalyticsPath(rawPath: string | null | undefined): string | null {
  if (typeof rawPath !== 'string') return null;
  const trimmed = rawPath.trim();
  if (!trimmed || !trimmed.startsWith('/')) return null;

  const withoutQuery = trimmed.split(/[?#]/, 1)[0] || '/';
  const collapsed = withoutQuery.replace(/\/{2,}/g, '/');
  const clean = collapsed.length > 1 ? collapsed.replace(/\/+$/, '') : '/';

  if (clean.length > 255) return null;
  if (/\.(png|jpg|jpeg|gif|webp|svg|ico|css|js|map|woff2?|ttf|txt|xml|json)$/i.test(clean)) {
    return null;
  }
  const lower = clean.toLowerCase();
  if (IGNORED_PATH_PREFIXES.some((prefix) => lower === prefix || lower.startsWith(prefix))) {
    return null;
  }
  return clean;
}

function sanitizeShortToken(raw: unknown, maxLen = 80): string | null {
  if (typeof raw !== 'string') return null;
  const clean = raw.trim().replace(/[\r\n\t]+/g, ' ').slice(0, maxLen);
  return clean.length > 0 ? clean : null;
}

function extractSubreddit(text: string | null | undefined): string | null {
  if (!text) return null;
  const match = text.match(/(?:^|[/\s?&=_-])r\/([a-zA-Z0-9_]{2,30})(?:$|[/\s?&_-])/i);
  if (match?.[1]) {
    return `r/${match[1].toLowerCase()}`;
  }
  const underscoreMatch = text.match(/^r_([a-zA-Z0-9_]{2,30})$/i);
  if (underscoreMatch?.[1]) {
    return `r/${underscoreMatch[1].toLowerCase()}`;
  }
  return null;
}

export interface TrafficClassification {
  sourceGroup: SourceGroup;
  sourceDetail: string | null;
  utmSource: string | null;
  utmMedium: string | null;
  utmCampaign: string | null;
}

export function classifyTrafficSource(input: {
  referrer?: string | null;
  utmSource?: string | null;
  utmMedium?: string | null;
  utmCampaign?: string | null;
  utmContent?: string | null;
  siteHostname?: string | null;
}): TrafficClassification {
  const utmSource = sanitizeShortToken(input.utmSource, 80);
  const utmMedium = sanitizeShortToken(input.utmMedium, 80);
  const utmCampaign = sanitizeShortToken(input.utmCampaign, 100);
  const utmContent = sanitizeShortToken(input.utmContent, 100);
  const rawRef = sanitizeShortToken(input.referrer, 512);
  const siteHost = (input.siteHostname || 'salmo.dev').trim().toLowerCase().replace(/^www\./, '');

  let refHost = '';
  let refPath = '';
  let refRawLower = '';

  if (rawRef) {
    refRawLower = rawRef.toLowerCase();
    try {
      const parsed = new URL(rawRef);
      refHost = parsed.hostname.toLowerCase().replace(/^www\./, '');
      refPath = parsed.pathname || '';
    } catch {
      // Handle Android app referrers or bare host strings gracefully
      refHost = refRawLower.replace(/^https?:\/\//, '').split('/')[0].replace(/^www\./, '');
    }
  }

  const utmSrcLower = (utmSource || '').toLowerCase();
  const isSelfReferral =
    Boolean(refHost) &&
    (refHost === siteHost ||
      refHost.endsWith(`.${siteHost}`) ||
      refHost === 'localhost' ||
      refHost === '127.0.0.1');

  // 1. Reddit (+ subreddit detection from referrer path or UTM params)
  const isRedditRef =
    refHost === 'reddit.com' ||
    refHost.endsWith('.reddit.com') ||
    refHost === 'redd.it' ||
    refRawLower.includes('com.reddit.frontpage');
  const isRedditUtm = utmSrcLower === 'reddit' || utmSrcLower.startsWith('reddit') || utmSrcLower.startsWith('r/');

  if (isRedditUtm || isRedditRef) {
    const subreddit =
      extractSubreddit(refPath) ||
      extractSubreddit(utmSource) ||
      extractSubreddit(utmCampaign) ||
      extractSubreddit(utmContent) ||
      extractSubreddit(utmMedium);
    return {
      sourceGroup: 'Reddit',
      sourceDetail: subreddit || utmCampaign || null,
      utmSource,
      utmMedium,
      utmCampaign,
    };
  }

  // 2. Telegram
  const isTelegramRef =
    refHost === 't.me' ||
    refHost === 'telegram.me' ||
    refHost === 'telegram.org' ||
    refHost.endsWith('.telegram.org') ||
    refRawLower.includes('org.telegram');
  const isTelegramUtm = utmSrcLower === 'telegram' || utmSrcLower === 'tg' || utmSrcLower.startsWith('telegram');
  if (isTelegramUtm || isTelegramRef) {
    const channelMatch = refPath.match(/^\/([a-zA-Z0-9_]{3,40})/);
    const detail = channelMatch?.[1] ? `@${channelMatch[1]}` : utmCampaign || null;
    return {
      sourceGroup: 'Telegram',
      sourceDetail: detail,
      utmSource,
      utmMedium,
      utmCampaign,
    };
  }

  // 3. Discord
  const isDiscordRef =
    refHost === 'discord.com' ||
    refHost.endsWith('.discord.com') ||
    refHost === 'discord.gg' ||
    refHost === 'discordapp.com';
  const isDiscordUtm = utmSrcLower === 'discord' || utmSrcLower.startsWith('discord');
  if (isDiscordUtm || isDiscordRef) {
    return {
      sourceGroup: 'Discord',
      sourceDetail: utmCampaign || null,
      utmSource,
      utmMedium,
      utmCampaign,
    };
  }

  // 4. X / Twitter
  const isTwitterRef =
    refHost === 't.co' ||
    refHost === 'x.com' ||
    refHost === 'twitter.com' ||
    refHost.endsWith('.twitter.com') ||
    refHost.endsWith('.x.com');
  const isTwitterUtm =
    utmSrcLower === 'x' ||
    utmSrcLower === 'twitter' ||
    utmSrcLower === 'x.com' ||
    utmSrcLower.startsWith('twitter');
  if (isTwitterUtm || isTwitterRef) {
    return {
      sourceGroup: 'X / Twitter',
      sourceDetail: utmCampaign || null,
      utmSource,
      utmMedium,
      utmCampaign,
    };
  }

  // 5. Google Search
  const isGoogleRef =
    /^google\.[a-z.]{2,6}$/.test(refHost) ||
    /\.google\.[a-z.]{2,6}$/.test(refHost) ||
    refRawLower.includes('googlequicksearchbox');
  const isGoogleUtm = utmSrcLower === 'google' || utmSrcLower === 'google_search';
  if (isGoogleUtm || isGoogleRef) {
    return {
      sourceGroup: 'Google Search',
      sourceDetail: utmCampaign || null,
      utmSource,
      utmMedium,
      utmCampaign,
    };
  }

  // 5b. AI / LLM Referrers & UTM Attribution
  const AI_LLM_HOSTS = [
    'chatgpt.com',
    'chat.openai.com',
    'openai.com',
    'perplexity.ai',
    'claude.ai',
    'gemini.google.com',
    'copilot.microsoft.com',
    'grok.com',
    'x.ai',
    'poe.com',
    'deepseek.com',
  ];
  const isAiRef = AI_LLM_HOSTS.some((h) => refHost === h || refHost.endsWith(`.${h}`));
  const isAiUtm =
    utmSrcLower === 'chatgpt' ||
    utmSrcLower === 'openai' ||
    utmSrcLower === 'perplexity' ||
    utmSrcLower === 'claude' ||
    utmSrcLower === 'gemini' ||
    utmSrcLower === 'ai' ||
    utmSrcLower === 'llm' ||
    utmSrcLower === 'ai_llm' ||
    utmSrcLower === 'copilot' ||
    utmSrcLower === 'grok' ||
    utmSrcLower === 'deepseek' ||
    utmSrcLower.startsWith('chatgpt') ||
    utmSrcLower.startsWith('perplexity') ||
    utmSrcLower.startsWith('claude') ||
    utmSrcLower.startsWith('gemini');
  if (isAiUtm || isAiRef) {
    return {
      sourceGroup: 'AI / LLM',
      sourceDetail: utmCampaign || utmSource || (!isSelfReferral ? refHost : null) || null,
      utmSource,
      utmMedium,
      utmCampaign,
    };
  }

  // 6. Direct (no external referrer and no UTM source)
  if ((!refHost || isSelfReferral) && !utmSource) {
    return {
      sourceGroup: 'Direct',
      sourceDetail: null,
      utmSource: null,
      utmMedium,
      utmCampaign,
    };
  }

  // 7. Other external source
  return {
    sourceGroup: 'Other',
    sourceDetail: utmSource || (!isSelfReferral ? refHost : null) || null,
    utmSource,
    utmMedium,
    utmCampaign,
  };
}

export function computeDailyVisitorHash(input: {
  ip: string;
  userAgent: string;
  utcDate: string;
  salt: string;
}): string {
  const payload = `${input.salt}|${input.utcDate}|${input.ip.trim()}|${input.userAgent.trim()}`;
  return crypto.createHash('sha256').update(payload, 'utf8').digest('hex').slice(0, 32);
}

export function resolveAnalyticsSalt(env: Record<string, string | undefined> = process.env): string {
  const explicit = env.ANALYTICS_HASH_SALT?.trim();
  if (explicit && explicit.length >= 16) return explicit;
  // Deterministic non-secret fallback derived from server key so hashing never crashes if salt is unconfigured
  const seed = env.SUPABASE_SERVICE_ROLE_KEY?.trim() || env.AUTH_SECRET?.trim() || 'salmo-analytics-ephemeral-fallback';
  return crypto.createHash('sha256').update(`salmo-visitor-salt:${seed}`, 'utf8').digest('hex');
}

export function parseAnalyticsRange(raw: string | null | undefined): AnalyticsRange {
  const clean = (raw || '').trim().toLowerCase();
  if (clean === '24h' || clean === '7d' || clean === '30d') return clean;
  return '7d';
}

function getUtcTodayMidnightMs(nowMs = Date.now()): number {
  const nowDate = new Date(nowMs);
  return Date.UTC(nowDate.getUTCFullYear(), nowDate.getUTCMonth(), nowDate.getUTCDate());
}

export function rangeStartUtc(range: AnalyticsRange, nowMs = Date.now()): Date {
  if (range === '24h') {
    return new Date(nowMs - 24 * 3600_000);
  }
  const todayUtcMidnight = getUtcTodayMidnightMs(nowMs);
  const offsetDays = range === '7d' ? 6 : 29;
  return new Date(todayUtcMidnight - offsetDays * 86_400_000);
}

function formatUtcDay(d: Date): string {
  return d.toISOString().slice(0, 10);
}

export function buildUtcDateBuckets(range: AnalyticsRange, nowMs = Date.now()): string[] {
  const todayUtcMidnight = getUtcTodayMidnightMs(nowMs);
  const daysCount = range === '24h' ? 2 : range === '7d' ? 7 : 30;
  const buckets: string[] = [];
  for (let i = daysCount - 1; i >= 0; i--) {
    buckets.push(formatUtcDay(new Date(todayUtcMidnight - i * 86_400_000)));
  }
  return buckets;
}

export function buildTopCountriesWithOther(
  entries: Iterable<[string, number]>,
  totalPageviews: number,
  maxVisible = 15
): Array<{ code: string; name: string; count: number; pct: number }> {
  const normalizedCounts = new Map<string, number>();
  for (const [rawCode, rawCount] of entries) {
    const count = Number(rawCount) || 0;
    if (count <= 0) continue;
    const code = normalizeCountryCode({ cfIpCountry: rawCode });
    normalizedCounts.set(code, (normalizedCounts.get(code) ?? 0) + count);
  }

  const sorted = Array.from(normalizedCounts.entries()).sort(
    (a, b) => b[1] - a[1] || a[0].localeCompare(b[0])
  );

  const toPct = (count: number): number =>
    totalPageviews > 0 ? Number(((count / totalPageviews) * 100).toFixed(1)) : 0;

  if (sorted.length <= maxVisible) {
    return sorted.map(([code, count]) => ({
      code,
      name: countryCodeToName(code),
      count,
      pct: toPct(count),
    }));
  }

  const topRows = sorted.slice(0, maxVisible).map(([code, count]) => ({
    code,
    name: countryCodeToName(code),
    count,
    pct: toPct(count),
  }));

  const otherCount = sorted.slice(maxVisible).reduce((sum, [, cnt]) => sum + cnt, 0);
  const topPctSum = topRows.reduce((sum, row) => sum + row.pct, 0);
  const otherPct = totalPageviews > 0 ? Math.max(0, Number((100 - topPctSum).toFixed(1))) : 0;

  return [
    ...topRows,
    {
      code: 'OTHER',
      name: 'Other',
      count: otherCount,
      pct: otherPct,
    },
  ];
}

function formatShortLabel(isoDate: string): string {
  const [, month, day] = isoDate.split('-');
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const idx = Number(month) - 1;
  return `${months[idx] ?? month} ${Number(day)}`;
}

export function computeMemberRetentionMetrics(
  profiles: ReadonlyArray<{
    login_count: number;
    last_login_at: string;
    onboarding_completed_at: string | null;
  }>,
  nowMs = Date.now()
): MemberRetentionSummary & { onboardingCompleted: number } {
  const nonAdminMembers = profiles.length;
  const activeCutoffMs = nowMs - 7 * 86_400_000;
  let returningMembers = 0;
  let active7dMembers = 0;
  let onboardingCompleted = 0;
  let totalLogins = 0;

  for (const p of profiles) {
    const logins = Math.max(0, Number(p.login_count) || 0);
    totalLogins += logins;
    if (logins >= 2) returningMembers += 1;
    const lastTs = Date.parse(p.last_login_at || '');
    if (Number.isFinite(lastTs) && lastTs >= activeCutoffMs) {
      active7dMembers += 1;
    }
    if (p.onboarding_completed_at) {
      onboardingCompleted += 1;
    }
  }

  return {
    nonAdminMembers,
    returningMembers,
    returningRatePct:
      nonAdminMembers > 0 ? Number(((returningMembers / nonAdminMembers) * 100).toFixed(1)) : 0,
    active7dMembers,
    avgLoginsPerMember:
      nonAdminMembers > 0 ? Number((totalLogins / nonAdminMembers).toFixed(2)) : 0,
    onboardingCompleted,
  };
}

export function aggregateAnalyticsEvents(input: {
  events: RawAnalyticsEventRow[];
  authSignupTimestampsUtc?: string[];
  range: AnalyticsRange;
  nowMs?: number;
}): AnalyticsDashboardSummary {
  const nowMs = input.nowMs ?? Date.now();
  const start = rangeStartUtc(input.range, nowMs);
  const startMs = start.getTime();

  const dailyMap = new Map<
    string,
    { pageviews: number; visitors: Set<string>; eventSignups: number; authSignups: number }
  >();

  for (const dayStr of buildUtcDateBuckets(input.range, nowMs)) {
    dailyMap.set(dayStr, { pageviews: 0, visitors: new Set<string>(), eventSignups: 0, authSignups: 0 });
  }

  let totalPageviews = 0;
  let eventSignupsTotal = 0;
  let magicLinkRequests = 0;
  const uniqueVisitorSet = new Set<string>();
  const loginVisitorSet = new Set<string>();
  const ledgerVisitorSet = new Set<string>();
  const signupVisitorSet = new Set<string>();
  const countryCounts = new Map<string, number>();
  const sourceCounts = new Map<SourceGroup, number>();
  const sourceDetails = new Map<SourceGroup, Map<string, number>>();
  const pageCounts = new Map<string, number>();
  const campaignCounts = new Map<string, { campaign: string; sourceGroup: SourceGroup; count: number }>();

  for (const row of input.events) {
    if (
      isInternalOrSmokeTraffic({
        utmSource: row.utm_source,
        utmCampaign: row.utm_campaign,
        sourceDetail: row.source_detail,
      })
    ) {
      continue;
    }
    const ts = Date.parse(row.created_at);
    if (Number.isFinite(ts) && ts < startMs) continue;

    if (row.event_type === 'magic_link') {
      magicLinkRequests += 1;
      continue;
    }

    const dayKey = (row.event_date || row.created_at.slice(0, 10)).slice(0, 10);
    const dayBucket = dailyMap.get(dayKey);

    if (row.event_type === 'signup') {
      eventSignupsTotal += 1;
      if (dayBucket) {
        dayBucket.eventSignups += 1;
      }
      if (row.visitor_hash) signupVisitorSet.add(row.visitor_hash);
      continue;
    }

    totalPageviews += 1;
    uniqueVisitorSet.add(row.visitor_hash);
    if (/\/login(?:$|\?)/.test(row.path)) {
      loginVisitorSet.add(row.visitor_hash);
    }
    if (row.path.includes('/ledger')) {
      ledgerVisitorSet.add(row.visitor_hash);
    }
    if (dayBucket) {
      dayBucket.pageviews += 1;
      dayBucket.visitors.add(row.visitor_hash);
    }

    const country = normalizeCountryCode({ cfIpCountry: row.country_code });
    countryCounts.set(country, (countryCounts.get(country) ?? 0) + 1);

    const group: SourceGroup = (SOURCE_GROUPS as readonly string[]).includes(row.source_group)
      ? (row.source_group as SourceGroup)
      : 'Other';
    sourceCounts.set(group, (sourceCounts.get(group) ?? 0) + 1);

    if (row.source_detail) {
      let detailMap = sourceDetails.get(group);
      if (!detailMap) {
        detailMap = new Map<string, number>();
        sourceDetails.set(group, detailMap);
      }
      detailMap.set(row.source_detail, (detailMap.get(row.source_detail) ?? 0) + 1);
    }

    const cleanCampaign = (row.utm_campaign || '').trim();
    if (cleanCampaign) {
      const cKey = `${cleanCampaign}||${group}`;
      const existing = campaignCounts.get(cKey) ?? {
        campaign: cleanCampaign,
        sourceGroup: group,
        count: 0,
      };
      existing.count += 1;
      campaignCounts.set(cKey, existing);
    }

    pageCounts.set(row.path, (pageCounts.get(row.path) ?? 0) + 1);
  }

  let authSignupsTotal = 0;
  for (const tsStr of input.authSignupTimestampsUtc ?? []) {
    const ts = Date.parse(tsStr);
    if (!Number.isFinite(ts) || ts < startMs) continue;
    authSignupsTotal += 1;
    const dayKey = formatUtcDay(new Date(ts));
    const dayBucket = dailyMap.get(dayKey);
    if (dayBucket) {
      dayBucket.authSignups += 1;
    }
  }

  const freeSignups = Math.max(eventSignupsTotal, authSignupsTotal);
  const uniqueVisitors = uniqueVisitorSet.size;
  const conversionRatePct =
    uniqueVisitors > 0 ? Number(((freeSignups / uniqueVisitors) * 100).toFixed(2)) : 0;

  const dailyTrend = Array.from(dailyMap.entries())
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([date, bucket]) => ({
      date,
      label: formatShortLabel(date),
      pageviews: bucket.pageviews,
      uniqueVisitors: bucket.visitors.size,
      signups: Math.max(bucket.eventSignups, bucket.authSignups),
    }));

  const countries = buildTopCountriesWithOther(countryCounts.entries(), totalPageviews, 15);

  const sources = Array.from(sourceCounts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .map(([group, count]) => {
      const details = Array.from((sourceDetails.get(group) ?? new Map()).entries())
        .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
        .slice(0, 5)
        .map(([detail, detailCount]) => ({ detail, count: detailCount }));
      return {
        group,
        count,
        pct: totalPageviews > 0 ? Number(((count / totalPageviews) * 100).toFixed(1)) : 0,
        topDetails: details,
      };
    });

  const topPages = Array.from(pageCounts.entries())
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, 15)
    .map(([path, count]) => ({
      path,
      count,
      pct: totalPageviews > 0 ? Number(((count / totalPageviews) * 100).toFixed(1)) : 0,
    }));

  const campaigns: AnalyticsCampaignRow[] = Array.from(campaignCounts.values())
    .sort((a, b) => b.count - a.count || a.campaign.localeCompare(b.campaign))
    .slice(0, 10)
    .map((c) => ({
      ...c,
      pct: totalPageviews > 0 ? Number(((c.count / totalPageviews) * 100).toFixed(1)) : 0,
    }));

  let ledgerBeforeSignupCount = 0;
  for (const vh of signupVisitorSet) {
    if (ledgerVisitorSet.has(vh)) ledgerBeforeSignupCount += 1;
  }
  const ledgerBeforeSignupPct =
    signupVisitorSet.size > 0
      ? Number(((ledgerBeforeSignupCount / signupVisitorSet.size) * 100).toFixed(1))
      : 0;

  return {
    range: input.range,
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
      loginPageVisitors: loginVisitorSet.size,
      magicLinkRequests,
      freeSignups,
      onboardingCompleted: 0,
      ledgerBeforeSignupPct,
    },
  };
}
