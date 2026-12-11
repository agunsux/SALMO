'use client';

import { useEffect, useState, type FormEvent } from 'react';
import type { AppLocale } from '@/i18n/locales';
import { getB2BCopy } from '@/i18n/b2b';

export function B2BProofActions({ locale }: { locale: AppLocale }) {
  const t = getB2BCopy(locale);
  const [preview, setPreview] = useState('');
  const [state, setState] = useState('');
  const [copy, setCopy] = useState('');
  const [busy, setBusy] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/v1/signals/sample', { signal: controller.signal }).then(async (r) => {
      if (!r.ok) throw new Error('Sample unavailable');
      setPreview(JSON.stringify(await r.json(), null, 2));
    }).catch(() => { if (!controller.signal.aborted) setUnavailable(true); });
    return () => controller.abort();
  }, []);

  async function clipboard(value: string) {
    try { await navigator.clipboard.writeText(value); setCopy(t.copied); }
    catch { setCopy(t.error); }
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    setBusy(true); setState('');
    try {
      const r = await fetch('/api/b2b/inquiry', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(Object.fromEntries(new FormData(form))) });
      if (r.status === 201) { form.reset(); setState(t.success); }
      else setState(r.status === 429 ? t.rate : t.error);
    } catch { setState(t.error); }
    finally { setBusy(false); }
  }
  const input = 'mt-1 w-full rounded-md border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-2.5 text-sm';
  const action = 'rounded-md border border-[var(--border-hairline)] px-3 py-2 text-xs font-semibold hover:underline disabled:opacity-50';
  return <div className="grid min-w-0 gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.82fr)]">
    <section className="bento-card min-w-0 space-y-4 p-5">
      <h2 className="break-all font-quant text-sm font-bold">GET /api/v1/signals/sample</h2>
      <div className="flex flex-wrap items-center gap-2">
        <button className={action} disabled={!preview} onClick={() => clipboard(preview)}>{t.copyJson}</button>
        <button className={action} onClick={() => clipboard(`curl -fsS '${window.location.origin}/api/v1/signals/sample'`)}>{t.copyCurl}</button>
        <span role="status" className="text-xs">{copy}</span>
      </div>
      <pre tabIndex={0} aria-label="JSON" className="max-h-96 overflow-auto rounded-lg bg-[#142422] p-4 text-xs leading-relaxed text-[#d0f0dc]">{preview || (unavailable ? t.unavailable : '…')}</pre>
    </section>
    <section className="bento-card min-w-0 space-y-4 p-5" id="pilot">
      <h2 className="font-display text-xl font-bold">{t.request}</h2>
      <form onSubmit={submit} className="space-y-3 text-sm">
        <label className="block">{t.email}<input className={input} name="email" type="email" maxLength={254} autoComplete="email" required /></label>
        <label className="block">{t.organization}<input className={input} name="name_or_org" maxLength={160} autoComplete="organization" /></label>
        <div className="grid gap-3 sm:grid-cols-2">
          <label>{t.role}<select className={input} name="role_type" defaultValue="" required><option value="" disabled>—</option><option value="pro_bettor">Pro Bettor</option><option value="quant_group">Quant Group</option><option value="researcher">Researcher</option><option value="platform_media">Platform / Media</option><option value="other">Other</option></select></label>
          <label>{t.tier}<select className={input} name="target_tier" defaultValue="" required><option value="" disabled>—</option><option value="entry_150">Entry Feed</option><option value="pro_250">Pro Feed</option><option value="syndicate_300">Syndicate</option><option value="custom">Custom</option></select></label>
        </div>
        <label className="block">{t.useCase}<textarea className={input} name="use_case" rows={3} maxLength={1000} /></label>
        <div className="sr-only" aria-hidden="true"><input name="website" tabIndex={-1} autoComplete="off" aria-label="Website" /></div>
        <button className="rounded-md bg-[var(--accent-terracotta)] px-4 py-2.5 font-semibold text-white disabled:opacity-50" disabled={busy}>{busy ? '…' : t.send}</button>
        <p role="status" className="text-sm text-[var(--text-secondary)]">{state}</p>
      </form>
    </section>
  </div>;
}