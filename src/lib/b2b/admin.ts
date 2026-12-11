import { getAdminSessionStatus } from '@/lib/auth/adminSession';
import { parseAnalyticsExcludedEmails } from '@/lib/auth/adminIdentity';
import { b2bDb } from './signals';
import { gateKeys } from './inquiries';

export const PRIVATE = {
  'Cache-Control': 'private, no-store, max-age=0', 'CDN-Cache-Control': 'no-store',
  'Cloudflare-CDN-Cache-Control': 'no-store', 'X-Robots-Tag': 'noindex, nofollow',
};
export const json = (value: unknown, status = 200) => Response.json(value, { status, headers: PRIVATE });
export const isPhaseAdmin = (status: Awaited<ReturnType<typeof getAdminSessionStatus>>) =>
  status.state === 'authorized' && status.email === 'admin@salmo.dev';

export async function authorize(request: Request, write = false) {
  if (['key', 'token', 'secret'].some((key) => new URL(request.url).searchParams.has(key))) return json({ error: 'Unauthorized' }, 401);
  const status = await getAdminSessionStatus().catch(() => null);
  if (!status || status.state === 'unauthenticated') return json({ error: 'Unauthorized' }, 401);
  if (!isPhaseAdmin(status)) return json({ error: 'Forbidden' }, 403);
  if (write && request.headers.get('sec-fetch-site') === 'cross-site') return json({ error: 'Forbidden' }, 403);
  return null;
}

const leadFields = 'id,created_at,email,name_or_org,role_type,target_tier,country_code,source_group,utm_source,utm_medium,utm_campaign,status,use_case';
export async function listInquiries(offset = 0, size = 50) {
  const { data, error, count } = await b2bDb().from('salmo_b2b_inquiries').select(leadFields, { count: 'exact' })
    .order('created_at', { ascending: false }).order('id', { ascending: false }).range(offset, offset + size - 1);
  if (error) throw error;
  return { rows: data, total: count ?? 0 };
}

export async function listGates() {
  const { data, error } = await b2bDb().from('salmo_compliance_checklist').select('*').in('gate_key', gateKeys);
  if (error) throw error;
  return data.sort((a, b) => gateKeys.indexOf(a.gate_key) - gateKeys.indexOf(b.gate_key));
}

export async function countFreeMembers() {
  const db = b2bDb();
  const excluded = new Set(parseAnalyticsExcludedEmails());
  excluded.add('admin@salmo.dev');
  let count = 0;
  for (let offset = 0; ; offset += 500) {
    const { data, error } = await db.from('salmo_member_profiles').select('email,user_id').order('user_id').range(offset, offset + 499);
    if (error) throw error;
    count += data.filter((row) => !excluded.has(row.email?.trim().toLowerCase())).length;
    if (data.length < 500) return count;
  }
}

export function csvCell(value: unknown) {
  const text = String(value ?? '');
  const safe = /^[\s\uFEFF]*[=+\-@]|^[\t\r\n]/.test(text) ? `'${text}` : text;
  return `"${safe.replaceAll('"', '""')}"`;
}