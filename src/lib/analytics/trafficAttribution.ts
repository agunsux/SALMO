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

export const ATTRIBUTION_COOKIE = 'salmo_attr';
export const PAGEVIEW_UTM_KEYS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term', 'utm_id'] as const;

export function readPageviewUtm(get: (key: string) => unknown) {
  const [utmSource, utmMedium, utmCampaign, utmContent, utmTerm, utmId] = PAGEVIEW_UTM_KEYS.map((key) => {
    const value = get(key);
    return typeof value === 'string' ? value : null;
  });
  return { utmSource, utmMedium, utmCampaign, utmContent, utmTerm, utmId };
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

type TrafficInput = ReturnType<typeof readPageviewUtm>;

export function hasExplicitUtm(input: Partial<TrafficInput>): boolean {
  return [input.utmSource, input.utmMedium, input.utmCampaign, input.utmContent, input.utmTerm, input.utmId]
    .some((value) => Boolean(value?.trim()));
}

export function classifyTrafficSource(input: Partial<TrafficInput> & {
  referrer?: string | null;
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

  const explicit = hasExplicitUtm(input);
  const utmSrcLower = (utmSource || '').toLowerCase();
  const isSelfReferral =
    Boolean(refHost) &&
    (refHost === 'salmo.dev' || refHost === siteHost ||
      refHost.endsWith(`.${siteHost}`) ||
      refHost === 'localhost' ||
      refHost === '127.0.0.1');
  // A campaign without a source can still be classified by its referrer.
  // A named UTM source (even an unrecognized one) always wins over the referrer.
  const useReferrer = !utmSource && !isSelfReferral;

  // 1. Reddit (+ subreddit detection from referrer path or UTM params)
  const isRedditRef =
    refHost === 'reddit.com' ||
    refHost.endsWith('.reddit.com') ||
    refHost === 'redd.it' ||
    refHost === 'com.reddit.frontpage';
  const isRedditUtm = utmSrcLower === 'reddit' || utmSrcLower.startsWith('reddit') || utmSrcLower.startsWith('r/');

  if (isRedditUtm || (useReferrer && isRedditRef)) {
    const subreddit =
      extractSubreddit(utmSource) ||
      extractSubreddit(utmCampaign) ||
      extractSubreddit(utmContent) ||
      extractSubreddit(utmMedium) ||
      (isRedditRef && !isSelfReferral ? extractSubreddit(refPath) : null);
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
    refHost === 'org.telegram' || refHost === 'org.telegram.messenger';
  const isTelegramUtm = utmSrcLower === 'telegram' || utmSrcLower === 'tg' || utmSrcLower.startsWith('telegram');
  if (isTelegramUtm || (useReferrer && isTelegramRef)) {
    const channelMatch = isTelegramRef && !isSelfReferral ? refPath.match(/^\/([a-zA-Z0-9_]{3,40})/) : null;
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
  if (isDiscordUtm || (useReferrer && isDiscordRef)) {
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
  if (isTwitterUtm || (useReferrer && isTwitterRef)) {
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
    refHost === 'com.google.android.googlequicksearchbox';
  const isGoogleUtm = utmSrcLower === 'google' || utmSrcLower === 'google_search';
  if (isGoogleUtm || (useReferrer && isGoogleRef)) {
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
  if (isAiUtm || (useReferrer && isAiRef)) {
    return {
      sourceGroup: 'AI / LLM',
      sourceDetail: utmCampaign || utmSource || refHost || null,
      utmSource,
      utmMedium,
      utmCampaign,
    };
  }

  // 6. Direct (no external referrer and no explicit campaign)
  if ((!refHost || isSelfReferral) && !explicit) {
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
    sourceDetail: explicit ? utmSource || utmCampaign : refHost,
    utmSource,
    utmMedium,
    utmCampaign,
  };
}

/** Keep only campaign labels, hostnames and subreddit names, never raw URLs or handles. */
function cookieToken(value: unknown, maxLength: number, allowSubreddit = false): string | null {
  if (typeof value !== 'string') return null;
  const token = value.trim();
  const validLabel = /^[a-z0-9][a-z0-9._ -]*$/i.test(token);
  const validSubreddit = allowSubreddit && /^r\/[a-z0-9_]{2,30}$/i.test(token);
  if ((!validLabel && !validSubreddit) || /\d{1,3}(?:\.\d{1,3}){3}|rollout_smoke/i.test(token)) return null;
  return token.slice(0, maxLength);
}

export function readAttributionCookie(header: string | null | undefined): TrafficClassification | null {
  const value = header?.split(';').map((part) => part.trim())
    .find((part) => part.startsWith(`${ATTRIBUTION_COOKIE}=`))?.slice(ATTRIBUTION_COOKIE.length + 1);
  if (!value || value.length > 2048) return null;
  try {
    const data = JSON.parse(value.startsWith('{') ? value : decodeURIComponent(value));
    const group = SOURCE_GROUPS.find((source) => source === data?.source_group);
    if (!group || group === 'Direct') return null;
    if ([data.source_detail, data.utm_source, data.utm_medium, data.utm_campaign].some(
      (field) => typeof field === 'string' && /rollout_smoke/i.test(field),
    )) return null;
    return {
      sourceGroup: group,
      sourceDetail: cookieToken(data.source_detail, 100, group === 'Reddit'),
      utmSource: cookieToken(data.utm_source, 80, group === 'Reddit'),
      utmMedium: cookieToken(data.utm_medium, 80),
      utmCampaign: cookieToken(data.utm_campaign, 100, group === 'Reddit'),
    };
  } catch {
    return null;
  }
}

export function serializeAttributionCookie(traffic: TrafficClassification, secure: boolean): string {
  const value = encodeURIComponent(JSON.stringify({
    source_group: traffic.sourceGroup,
    source_detail: cookieToken(traffic.sourceDetail, 100, traffic.sourceGroup === 'Reddit'),
    utm_source: cookieToken(traffic.utmSource, 80, traffic.sourceGroup === 'Reddit'),
    utm_medium: cookieToken(traffic.utmMedium, 80),
    utm_campaign: cookieToken(traffic.utmCampaign, 100, traffic.sourceGroup === 'Reddit'),
  }));
  return `${ATTRIBUTION_COOKIE}=${value}; Path=/; Max-Age=2592000; SameSite=Lax${secure ? '; Secure' : ''}`;
}
