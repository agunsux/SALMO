import { authorize, json, listGates } from '@/lib/b2b/admin';
import { gateKeys, readObject } from '@/lib/b2b/inquiries';
import { b2bDb } from '@/lib/b2b/signals';

export const dynamic = 'force-dynamic';

export async function GET(request: Request) {
  const denied = await authorize(request);
  if (denied) return denied;
  try { return json({ rows: await listGates() }); }
  catch { return json({ error: 'Checklist unavailable' }, 503); }
}

export async function PATCH(request: Request) {
  const denied = await authorize(request, true);
  if (denied) return denied;
  const body = await readObject(request).catch(() => null);
  if (!body || typeof body.gate_key !== 'string' || !gateKeys.includes(body.gate_key)
    || typeof body.is_completed !== 'boolean' || typeof body.owner_note !== 'string' || body.owner_note.length > 2000
    || typeof body.updated_at !== 'string' || !Number.isFinite(Date.parse(body.updated_at))) return json({ error: 'Invalid update' }, 400);
  try {
    const db = b2bDb();
    const { data: previous, error: lookup } = await db.from('salmo_compliance_checklist').select('completed_at')
      .eq('gate_key', body.gate_key).eq('updated_at', body.updated_at).maybeSingle();
    if (lookup) throw lookup;
    if (!previous) return json({ error: 'Checklist changed. Reload and retry.' }, 409);
    const now = new Date().toISOString();
    const { data, error } = await db.from('salmo_compliance_checklist').update({ is_completed: body.is_completed,
      owner_note: body.owner_note.trim() || null, completed_at: body.is_completed ? previous.completed_at ?? now : null, updated_at: now })
      .eq('gate_key', body.gate_key).eq('updated_at', body.updated_at).select('*').maybeSingle();
    if (error) throw error;
    return data ? json({ ok: true, data }) : json({ error: 'Checklist changed. Reload and retry.' }, 409);
  } catch { return json({ error: 'Update unavailable' }, 503); }
}