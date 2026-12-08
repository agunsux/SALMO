import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';
import { currentMember } from '@/lib/auth/supabaseServer';
import { isAnalyticsExcludedUser } from '@/lib/auth/adminIdentity';
import { SlidingWindowRateLimiter } from '@/lib/gtm/subscribeValidation';
import {
  classifyTrafficSource,
  computeDailyVisitorHash,
  isBotUserAgent,
  isInternalOrSmokeTraffic,
  normalizeAnalyticsPath,
  normalizeCountryCode,
  resolveAnalyticsSalt,
} from '@/lib/analytics/analyticsCore';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const ipRateLimiter = new SlidingWindowRateLimiter(120, 60_000);

const NO_STORE_HEADERS = {
  'Cache-Control': 'no-store, no-cache, must-revalidate',
  'CDN-Cache-Control': 'no-store',
  'Cloudflare-CDN-Cache-Control': 'no-store',
};

function resolveEphemeralClientIp(request: NextRequest): string {
  const cfIp = request.headers.get('cf-connecting-ip')?.trim();
  if (cfIp) return cfIp;
  const xff = request.headers.get('x-forwarded-for');
  if (xff) {
    const first = xff.split(',')[0]?.trim();
    if (first) return first;
  }
  return request.headers.get('x-real-ip')?.trim() || '0.0.0.0';
}

export async function POST(request: NextRequest) {
  const userAgent = request.headers.get('user-agent') || '';
  if (isBotUserAgent(userAgent)) {
    return new NextResponse(null, { status: 204, headers: NO_STORE_HEADERS });
  }

  const clientIp = resolveEphemeralClientIp(request);
  if (!ipRateLimiter.allow(clientIp)) {
    return new NextResponse(null, { status: 204, headers: NO_STORE_HEADERS });
  }

  let body: Record<string, unknown>;
  try {
    const rawText = await request.text();
    if (!rawText || rawText.length > 4096) {
      return NextResponse.json({ ok: false, error: 'Invalid payload size' }, { status: 400, headers: NO_STORE_HEADERS });
    }
    const parsed = JSON.parse(rawText);
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return NextResponse.json({ ok: false, error: 'Invalid JSON payload' }, { status: 400, headers: NO_STORE_HEADERS });
    }
    body = parsed as Record<string, unknown>;
  } catch {
    return NextResponse.json({ ok: false, error: 'Malformed JSON' }, { status: 400, headers: NO_STORE_HEADERS });
  }

  const path = normalizeAnalyticsPath(typeof body.path === 'string' ? body.path : null);
  if (!path) {
    return new NextResponse(null, { status: 204, headers: NO_STORE_HEADERS });
  }

  const countryCode = normalizeCountryCode({
    cfIpCountry: request.headers.get('cf-ipcountry'),
    vercelIpCountry: request.headers.get('x-vercel-ip-country'),
  });

  const siteHostname = (process.env.NEXT_PUBLIC_SITE_URL || 'https://salmo.dev')
    .replace(/^https?:\/\//, '')
    .split('/')[0];

  const traffic = classifyTrafficSource({
    referrer: typeof body.referrer === 'string' ? body.referrer : request.headers.get('referer'),
    utmSource: typeof body.utm_source === 'string' ? body.utm_source : null,
    utmMedium: typeof body.utm_medium === 'string' ? body.utm_medium : null,
    utmCampaign: typeof body.utm_campaign === 'string' ? body.utm_campaign : null,
    utmContent: typeof body.utm_content === 'string' ? body.utm_content : null,
    siteHostname,
  });

  if (
    isInternalOrSmokeTraffic({
      utmSource: traffic.utmSource,
      utmCampaign: traffic.utmCampaign,
      sourceDetail: traffic.sourceDetail,
      bodySourceDetail: typeof body.source_detail === 'string' ? body.source_detail : null,
    })
  ) {
    return NextResponse.json({ ok: true, tracked: false }, { status: 202, headers: NO_STORE_HEADERS });
  }

  const member = await currentMember().catch(() => null);
  if (isAnalyticsExcludedUser(member)) {
    return NextResponse.json({ ok: true, tracked: false }, { status: 202, headers: NO_STORE_HEADERS });
  }

  const utcDate = new Date().toISOString().slice(0, 10);
  const visitorHash = computeDailyVisitorHash({
    ip: clientIp,
    userAgent,
    utcDate,
    salt: resolveAnalyticsSalt(process.env),
  });

  const supabaseUrl = (process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL)?.trim();
  const serviceRoleKey = process.env.SUPABASE_SERVICE_ROLE_KEY?.trim();

  if (!supabaseUrl || !serviceRoleKey) {
    return NextResponse.json({ ok: true, tracked: false }, { status: 202, headers: NO_STORE_HEADERS });
  }

  try {
    const db = createClient(supabaseUrl, serviceRoleKey, {
      auth: { persistSession: false, autoRefreshToken: false },
    });

    const { error } = await db.from('salmo_analytics_events').insert({
      event_date: utcDate,
      event_type: 'pageview',
      visitor_hash: visitorHash,
      path,
      country_code: countryCode,
      source_group: traffic.sourceGroup,
      source_detail: traffic.sourceDetail,
      utm_source: traffic.utmSource,
      utm_medium: traffic.utmMedium,
      utm_campaign: traffic.utmCampaign,
    });

    if (error) {
      console.error('[analytics/collect] insert error:', error.code ?? 'db_error');
      return NextResponse.json({ ok: true, tracked: false }, { status: 202, headers: NO_STORE_HEADERS });
    }
  } catch {
    console.error('[analytics/collect] unavailable');
    return NextResponse.json({ ok: true, tracked: false }, { status: 202, headers: NO_STORE_HEADERS });
  }

  return NextResponse.json({ ok: true, tracked: true }, { status: 202, headers: NO_STORE_HEADERS });
}
