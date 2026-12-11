import { authorize, csvCell, json, listInquiries, PRIVATE } from '@/lib/b2b/admin';

export const dynamic = 'force-dynamic';

export async function GET(request: Request) {
  const denied = await authorize(request);
  if (denied) return denied;
  try {
    const cols = ['created_at','email','name_or_org','role_type','target_tier','country_code','source_group','utm_source','utm_medium','utm_campaign','status','use_case'] as const;
    const lines = [cols.join(',')];
    for (let offset = 0; ; offset += 500) {
      const { rows } = await listInquiries(offset, 500);
      for (const row of rows) lines.push(cols.map((col) => csvCell(row[col])).join(','));
      if (rows.length < 500) break;
    }
    return new Response(lines.join('\r\n') + '\r\n', { headers: { ...PRIVATE,
      'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="salmo-b2b-inquiries.csv"' } });
  } catch { return json({ error: 'Export unavailable' }, 503); }
}