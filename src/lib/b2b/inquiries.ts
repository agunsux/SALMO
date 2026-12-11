import { createHmac, randomBytes } from 'node:crypto';
import { isIP } from 'node:net';
import { classifyTrafficSource, SOURCE_GROUPS } from '@/lib/analytics/analyticsCore';

export const roles = ['pro_bettor', 'quant_group', 'researcher', 'platform_media', 'other'];
export const tiers = ['entry_150', 'pro_250', 'syndicate_300', 'custom'];
export const statuses = ['new', 'contacted', 'pilot_approved', 'active_client', 'archived'];
export const gateKeys = ['nm_llc_formation', 'us_cpa_form_5472', 'id_tax_cfc_review', 'legal_analytics_tos', 'billing_rails_ready'];
const salt = randomBytes(32);

export async function readObject(request: Request): Promise<Record<string, unknown>> {
  if (request.headers.get('content-type')?.split(';')[0].trim() !== 'application/json' || !request.body) throw new Error('Invalid body');
  const reader = request.body.getReader();
  const decoder = new TextDecoder('utf-8', { fatal: true });
  let text = '', size = 0;
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.length;
      if (size > 8192) throw new Error('Body too large');
      text += decoder.decode(value, { stream: true });
    }
    const value: unknown = JSON.parse(text + decoder.decode());
    if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Invalid body');
    return value as Record<string, unknown>;
  } finally { await reader.cancel().catch(() => {}); }
}

export function validateInquiry(body: Record<string, unknown>) {
  const { email, name_or_org, role_type, target_tier, use_case, website } = body;
  if (website !== undefined && website !== '') return null;
  if (typeof email !== 'string' || email.length > 254 || /[\r\n]/.test(email) || !/^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/i.test(email.trim()) || email.trim().split('@')[0].length > 64) return null;
  if (name_or_org !== undefined && (typeof name_or_org !== 'string' || name_or_org.length > 160)) return null;
  if (typeof role_type !== 'string' || !roles.includes(role_type) || typeof target_tier !== 'string' || !tiers.includes(target_tier)) return null;
  if (use_case !== undefined && (typeof use_case !== 'string' || use_case.length > 1000)) return null;
  return { email: email.trim().toLowerCase(), name_or_org: (name_or_org as string | undefined)?.trim() || null,
    role_type, target_tier, use_case: (use_case as string | undefined)?.trim() || null };
}

export function makeDailyLimiter(max = 8) {
  let date = '';
  const counts = new Map<string, number>();
  return (headers: Headers, now = new Date()) => {
    const day = now.toISOString().slice(0, 10);
    if (date !== day) { date = day; counts.clear(); }
    const raw = [headers.get('cf-connecting-ip'), headers.get('x-real-ip'), headers.get('x-forwarded-for')?.split(',').at(-1)]
      .map((value) => value?.trim() || '').find((value) => isIP(value)) || 'unknown';
    const key = createHmac('sha256', salt).update(`${day}|${raw}`).digest('hex');
    const n = counts.get(key) ?? 0;
    if (n >= max || (!n && counts.size >= 20_000)) return false;
    counts.set(key, n + 1);
    return true;
  };
}

export function inquiryAttribution(cookie: string | undefined, country: string | null) {
  let attr: Record<string, unknown> = {};
  if (cookie && cookie.length <= 2048) {
    try { attr = JSON.parse(cookie) ?? {}; }
    catch { try { attr = JSON.parse(decodeURIComponent(cookie)) ?? {}; } catch { /* Invalid cookie. */ } }
  }
  const safe = (key: string) => typeof attr[key] === 'string' ? (attr[key] as string).slice(0, 160) : null;
  const traffic = classifyTrafficSource({ utmSource: safe('utm_source'), utmMedium: safe('utm_medium'), utmCampaign: safe('utm_campaign'), siteHostname: 'salmo.dev' });
  const givenGroup = safe('source_group');
  return {
    country_code: /^[a-z]{2}$/i.test(country || '') ? country!.toUpperCase() : 'XX',
    source_group: givenGroup && (SOURCE_GROUPS as readonly string[]).includes(givenGroup) ? givenGroup : traffic.sourceGroup,
    utm_source: traffic.utmSource, utm_medium: traffic.utmMedium, utm_campaign: traffic.utmCampaign,
  };
}