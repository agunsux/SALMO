import { authorize, json, listInquiries } from '@/lib/b2b/admin';
import { readObject, statuses } from '@/lib/b2b/inquiries';
import { b2bDb } from '@/lib/b2b/signals';

export const dynamic = 'force-dynamic';

export async function GET(request: Request) {
  const denied = await authorize(request);
  if (denied) return denied;
  const page = Number(new URL(request.url).searchParams.get('page') ?? 0);
  if (!Number.isSafeInteger(page) || page < 0 || page > 100_000) return json({ error: 'Invalid page' }, 400);
  try { return json(await listInquiries(page * 50)); }
  catch { return json({ error: 'Inquiries unavailable' }, 503); }
}

export async function PATCH(request: Request) {
  const denied = await authorize(request, true);
  if (denied) return denied;
  const body = await readObject(request).catch(() => null);
  if (!body || typeof body.id !== 'string' || !/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(body.id)
    || typeof body.status !== 'string' || !statuses.includes(body.status)) return json({ error: 'Invalid update' }, 400);
  try {
    const { data, error } = await b2bDb().from('salmo_b2b_inquiries').update({ status: body.status })
      .eq('id', body.id).select('id,status').maybeSingle();
    if (error) throw error;
    return data ? json({ ok: true, data }) : json({ error: 'Inquiry not found' }, 404);
  } catch { return json({ error: 'Update unavailable' }, 503); }
}