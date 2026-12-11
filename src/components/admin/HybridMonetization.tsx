'use client';

import { useEffect, useState } from 'react';
import type { getB2BProof } from '@/lib/b2b/signals';

type Metrics = Awaited<ReturnType<typeof getB2BProof>>['metrics'];
type Gate = { gate_key: string; title: string; description: string; is_completed: boolean; owner_note: string | null; updated_at: string };
type Lead = { id: string; created_at: string; email: string; name_or_org: string | null; role_type: string; target_tier: string; country_code: string; source_group: string; utm_source: string | null; utm_medium: string | null; utm_campaign: string | null; status: string; use_case: string | null };
type Page = { rows: Lead[]; total: number };
const leadUrl = '/api/admin/b2b-inquiries';
const gateUrl = '/api/admin/compliance-checklist';
const options = ['new', 'contacted', 'pilot_approved', 'active_client', 'archived'];
const control = 'rounded border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2 py-1 disabled:opacity-50';

async function request(url: string, body?: unknown, signal?: AbortSignal) {
  const res = await fetch(url, { cache: 'no-store', signal, ...(body ? { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}) });
  if (!res.ok) throw new Error(res.status === 409 ? 'The checklist changed. Reload before saving again.' : 'Request failed. Please retry.');
  return res.json();
}

export function HybridMonetization({ metrics, members, locked }: { metrics: Metrics | null; members: number | null; locked: boolean }) {
  const [page, setPage] = useState(0);
  const [leads, setLeads] = useState<Page | null>(null);
  const [gates, setGates] = useState<Gate[] | null>(null);
  const [drafts, setDrafts] = useState<Record<string, Gate>>({});
  const [leadError, setLeadError] = useState('');
  const [gateError, setGateError] = useState('');
  const [saved, setSaved] = useState('');
  const [busy, setBusy] = useState('');
  useEffect(() => {
    const c = new AbortController();
    request(`${leadUrl}?page=${page}`, undefined, c.signal).then(setLeads).catch(() => { if (!c.signal.aborted) setLeadError('Inquiries unavailable.'); });
    return () => c.abort();
  }, [page]);
  useEffect(() => {
    const c = new AbortController();
    request(gateUrl, undefined, c.signal).then((data) => setGates(data.rows)).catch(() => { if (!c.signal.aborted) setGateError('Checklist unavailable.'); });
    return () => c.abort();
  }, []);

  async function updateLead(lead: Lead, status: string) {
    setBusy(lead.id); setLeadError('');
    try {
      const { data } = await request(leadUrl, { id: lead.id, status });
      setLeads((p) => p && { ...p, rows: p.rows.map((row) => row.id === lead.id ? { ...row, status: data.status } : row) });
    } catch { setLeadError('Status not saved. Please retry.'); }
    finally { setBusy(''); }
  }
  async function save(gate: Gate) {
    setBusy(gate.gate_key); setSaved(''); setGateError('');
    try {
      const { data } = await request(gateUrl, { gate_key: gate.gate_key, is_completed: gate.is_completed, owner_note: gate.owner_note ?? '', updated_at: gate.updated_at });
      setGates((list) => list?.map((row) => row.gate_key === gate.gate_key ? data : row) ?? null);
      setDrafts((list) => Object.fromEntries(Object.entries(list).filter(([key]) => key !== gate.gate_key)));
      setSaved(`${gate.title} saved.`);
    } catch (e) { setGateError(e instanceof Error ? e.message : 'Checklist not saved.'); }
    finally { setBusy(''); }
  }
  const settled = metrics?.settled;
  const clv = metrics?.meanClv;
  const brier = metrics?.brier;
  return <div className="space-y-5">
    <section className="bento-card space-y-3 border-t-2 border-t-[var(--accent-terracotta)] p-5">
      <h2 className="font-display text-xl font-bold">Monetization &amp; Validation Gate Readiness</h2>
      <p className="inline-block rounded border border-current px-2 py-1 font-quant text-xs font-bold text-[var(--accent-terracotta)]">{locked ? 'MONETIZATION LOCKED (ZERO-BILLING)' : 'Monetization flag is on — review required'}</p>
      <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
        <div><dt>Settled picks</dt><dd>{settled ?? '—'} / 150 min · {settled ?? '—'} / 200 full</dd></div>
        <div><dt>Live Mean CLV (&gt; 0%)</dt><dd>{clv == null ? 'Unavailable' : `${clv.toFixed(3)}% · ${clv > 0 ? 'Met' : 'Not met'}`}</dd></div>
        <div><dt>Live Brier Score (&lt; 0.153)</dt><dd>{brier == null ? 'Unavailable' : `${brier.toFixed(4)} · ${brier < 0.153 ? 'Met' : 'Not met'} · n=${metrics?.brierN}`}</dd></div>
        <div><dt>Free members · 3% conversion scenario</dt><dd>{members ?? '—'} / 434 BEP · {members ?? '—'} / 1,067 Hybrid</dd></div>
        <div><dt>Compliance gates</dt><dd>{gates?.filter((g) => g.is_completed).length ?? '—'} / 5 complete{gates && gates.length !== 5 && ' · Missing checklist rows'}</dd></div>
      </dl>
    </section>
    <section className="bento-card space-y-3 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="font-display text-xl font-bold">B2B Pilot Inquiries</h2><a className={control} href={`${leadUrl}/export`}>Export CSV</a></div>
      <p role="status" className="text-sm">{leadError || (!leads ? 'Loading…' : `${leads.total} inquiries`)}</p>
      {!!leads?.rows.length && <div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead><tr>{['Date','Contact / use case','Organization / role','Tier','Country','Source / UTM','Status'].map((h) => <th key={h} scope="col" className="p-2">{h}</th>)}</tr></thead><tbody>
        {leads.rows.map((lead) => <tr key={lead.id} className="border-t border-[var(--border-hairline)] align-top"><td className="whitespace-nowrap p-2">{lead.created_at.slice(0, 10)}</td><td className="p-2">{lead.email}{lead.use_case && <details><summary>Use case</summary>{lead.use_case}</details>}</td><td className="p-2">{lead.name_or_org || '—'} / {lead.role_type}</td><td className="p-2">{lead.target_tier}</td><td className="p-2">{lead.country_code}</td><td className="p-2">{[lead.source_group, lead.utm_source, lead.utm_medium, lead.utm_campaign].filter(Boolean).join(' / ') || '—'}</td><td className="p-2"><select aria-label={`Status for ${lead.email}`} className={control} value={lead.status} disabled={!!busy} onChange={(e) => updateLead(lead, e.target.value)}>{options.map((s) => <option key={s} value={s}>{s}</option>)}</select></td></tr>)}
      </tbody></table></div>}
      <div className="flex gap-2 text-xs"><button className={control} disabled={!page || !!busy} onClick={() => { setLeads(null); setLeadError(''); setPage(page - 1); }}>Previous</button><button className={control} disabled={!leads || (page + 1) * 50 >= leads.total || !!busy} onClick={() => { setLeads(null); setLeadError(''); setPage(page + 1); }}>Next</button></div>
    </section>
    <section className="bento-card space-y-3 p-5">
      <h2 className="font-display text-xl font-bold">Pre-Invoice Compliance Checklist (US LLC New Mexico)</h2>
      <p role="status" className="text-sm">{gateError || saved || (!gates ? 'Loading…' : '')}</p>
      {gates?.map((gate) => {
        const draft = drafts[gate.gate_key] ?? gate;
        const edit = (fields: Partial<Gate>) => setDrafts((d) => ({ ...d, [gate.gate_key]: { ...draft, ...fields } }));
        return <div key={gate.gate_key} className="space-y-2 rounded-lg border border-[var(--border-hairline)] p-3 text-sm">
          <label className="flex items-center gap-2 font-semibold"><input type="checkbox" checked={draft.is_completed} disabled={!!busy} onChange={(e) => edit({ is_completed: e.target.checked })} />{gate.title}</label>
          <p className="text-[var(--text-secondary)]">{gate.description}</p>
          <textarea className={`${control} block w-full`} aria-label={`${gate.title} progress note`} maxLength={2000} value={draft.owner_note ?? ''} disabled={!!busy} onChange={(e) => edit({ owner_note: e.target.value })} />
          <button className={control} disabled={!!busy || !drafts[gate.gate_key]} onClick={() => save(draft)}>Save progress</button>
        </div>;
      })}
    </section>
  </div>;
}