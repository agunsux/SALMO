'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import type { loadDashboard } from '@/lib/member/memberDashboard';
import { PUBLIC_FOOTBALL_LEAGUES, type TrackedPick } from '@/lib/member/trackerMath';
import { formatMarketSelection } from '@/lib/markets/marketLabels';
import { formatKickoffWib } from '@/lib/ledger/formatKickoffWib';

type Dict = EditorialDictionary['dashboard'];
const input = 'w-full rounded border border-[var(--border-strong)] bg-[var(--bg-surface)] p-2 font-quant';
const action = 'rounded-full border border-[var(--border-strong)] px-3 py-1.5 text-xs font-semibold hover:border-[var(--accent-terracotta)] disabled:opacity-50';

function EquityCurve({ values, label }: { values: number[]; label: string }) {
  const low = values.reduce((a, b) => Math.min(a, b), 0), high = values.reduce((a, b) => Math.max(a, b), 0);
  const y = (v: number) => 94 - (v - low) / (high - low || 1) * 76;
  const points = [0, ...values].map((v, i) => `${8 + i / values.length * 304},${y(v)}`).join(' ');
  return <svg className="mt-5 h-32 w-full" viewBox="0 0 320 110" role="img" aria-label={label} preserveAspectRatio="none">
    <path d={`M8 ${y(0)} H312`} stroke="var(--border-strong)" strokeDasharray="4 4" />
    <polyline points={points} fill="none" stroke="var(--accent-terracotta)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
  </svg>;
}

function TrackerCard({ pick, locale, copy, onChange, number }: { pick: TrackedPick; locale: AppLocale; copy: Dict;
  onChange: () => void; number: (n: number) => string }) {
  const [busy, setBusy] = useState(false), [failed, setFailed] = useState(false);
  const [editing, setEditing] = useState(false);
  const status = copy.status[pick.settlement_status as keyof Dict['status']] ?? pick.settlement_status;
  async function mutate(method: 'POST' | 'DELETE', stake?: number) {
    setBusy(true); setFailed(false);
    try {
      const res = await fetch(`/api/member/tracked-picks${method === 'DELETE' ? `/${pick.pick_id}` : ''}`, {
        method, ...(method === 'POST' ? { headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pick_id: pick.pick_id, stake_units: stake }) } : {}),
      });
      if (!res.ok) throw new Error();
      setEditing(false); onChange();
    } catch { setFailed(true); } finally { setBusy(false); }
  }
  return <article className="rounded-lg border border-[var(--border-hairline)] p-4">
    <p className="font-quant text-xs text-[var(--text-secondary)]"><span translate="no" className="notranslate">{pick.league_code}</span> · {formatKickoffWib(pick.kickoff_utc)}</p>
    <h3 className="mt-1 font-display text-lg font-bold"><span translate="no" className="notranslate">{pick.home_team}</span> vs <span translate="no" className="notranslate">{pick.away_team}</span></h3>
    <p className="text-sm">{formatMarketSelection(pick.market, locale, pick.selection, pick.line)}</p>
    <p className="mt-2 font-quant text-xs">{copy.taken}: {pick.odds_taken == null ? '—' : number(pick.odds_taken)} · {copy.sealed}: <span translate="no" className="notranslate">{number(pick.best_odds)}</span> · {copy.stake}: <span translate="no" className="notranslate">{number(pick.stake_units)}</span> U</p>
    <p className="mt-2 text-sm font-semibold">{status}<span translate="no" className="notranslate">{pick.pnl_units === null ? '' : ` · ${number(pick.pnl_units)} U`}</span></p>
    {pick.notes && <p className="mt-1 break-words text-sm">{pick.notes}</p>}
    <div className="mt-3 flex flex-wrap gap-2">
      {editing ? <form className="flex items-center gap-2" onSubmit={e => { e.preventDefault(); void mutate('POST', Number(new FormData(e.currentTarget).get('stake'))); }}>
        <input name="stake" type="number" aria-label={copy.stake} className={`${input} max-w-24`} required min="0.01" max="100" step="0.01" defaultValue={pick.stake_units} />
        <button className={action} disabled={busy}>{copy.save}</button>
      </form> : <button className={action} disabled={busy} onClick={() => setEditing(true)}>{copy.edit}</button>}
      <button className={action} disabled={busy} onClick={() => void mutate('DELETE')}>{copy.remove}</button>
    </div>
    {failed && <p role="alert" className="mt-2 text-sm">{copy.error}</p>}
  </article>;
}

export function MemberDashboardView({ locale, dict, data }: { locale: AppLocale; dict: EditorialDictionary; data: Awaited<ReturnType<typeof loadDashboard>> }) {
  const copy = dict.dashboard, router = useRouter();
  const [tab, setTab] = useState<'pending' | 'settled'>('pending');
  const [busy, setBusy] = useState(false), [notice, setNotice] = useState('');
  const [leagues, setLeagues] = useState<string[]>(data.preferred_leagues);
  useEffect(() => {
    const timer = window.setInterval(() => { if (!document.hidden) router.refresh(); }, 60_000);
    return () => clearInterval(timer);
  }, [router]);
  const number = (n: number) => new Intl.NumberFormat(locale, { maximumFractionDigits: 3 }).format(n);
  const percent = (n: number | null) => n == null ? '—' : `${number(n)}%`;
  const { stats } = data;
  async function preferences(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); setBusy(true); setNotice('');
    const form = new FormData(e.currentTarget);
    try {
      const response = await fetch('/api/member/preferences', { method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ preferred_leagues: leagues, default_bankroll: Number(form.get('bankroll')), default_unit_size: Number(form.get('unit')) }) });
      if (!response.ok) throw new Error();
      setNotice(copy.saved); router.refresh();
    } catch { setNotice(copy.error); } finally { setBusy(false); }
  }
  const metrics = [[copy.settled, number(stats.settled_count)], [copy.pending, number(stats.pending_count)],
    [copy.net, `${number(stats.net_units)} U`], [copy.roi, percent(stats.roi_pct)], [copy.clv, percent(stats.mean_clv_pct)]];
  const visible = data.tracked_picks.filter(p => (p.pnl_units === null) === (tab === 'pending'));
  return <div className="space-y-6">
    <section className="bento-card grid gap-6 border-t-2 border-t-[var(--accent-terracotta)] p-6 lg:grid-cols-2">
      <div>
        <p className="font-quant text-xs font-semibold uppercase tracking-widest text-[var(--accent-terracotta)]">{copy.founding}</p>
        <h1 className="mt-2 font-display text-3xl font-extrabold">{copy.title}</h1>
        <p className="mt-3 inline-block rounded border border-[var(--border-strong)] px-3 py-1 font-quant text-xl">{data.member_code}</p>
        <p className="mt-3 text-sm text-[var(--text-secondary)]">{copy.joined} {new Intl.DateTimeFormat(locale, { dateStyle: 'long', timeZone: 'UTC' }).format(new Date(data.signup_at))}</p>
      </div>
      <form onSubmit={preferences} className="space-y-3 text-sm">
        <div className="grid grid-cols-2 gap-3">
          <label>{copy.bankroll}<input name="bankroll" type="number" className={input} min="0.01" max="9999999999.99" step="0.01" required defaultValue={data.default_bankroll} /></label>
          <label>{copy.unit}<input name="unit" type="number" className={input} min="0.01" max="99999999.99" step="0.01" required defaultValue={data.default_unit_size} /></label>
        </div>
        <fieldset><legend className="mb-1 font-semibold">{copy.leagues}</legend><div className="flex flex-wrap gap-1.5">
          {PUBLIC_FOOTBALL_LEAGUES.map(code => <label key={code} className="flex items-center gap-1.5 rounded border border-[var(--border-hairline)] px-2 py-1 font-quant">
            <input type="checkbox" checked={leagues.includes(code)} onChange={e => setLeagues(e.target.checked ? [...leagues, code] : leagues.filter(l => l !== code))} />{code}
          </label>)}
        </div></fieldset>
        <button className={action} disabled={busy}>{copy.save}</button> <span role="status">{notice}</span>
      </form>
    </section>
    <section className="bento-card p-6">
      <h2 className="font-display text-xl font-bold">{copy.performance}</h2>
      {stats.settled_count === 0 ? <p className="mt-3 text-sm">{copy.empty} <Link className="underline" href={`/${locale}/picks`}>{dict.nav.picks} →</Link></p>
        : <><dl className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-5">{metrics.map(([label, value]) => <div key={label}>
          <dt className="text-xs text-[var(--text-secondary)]">{label}</dt><dd className="font-quant text-xl font-semibold">{value}</dd>
        </div>)}</dl><p className="mt-3 text-xs text-[var(--text-secondary)]">{copy.nominal}: {number(stats.net_units * Number(data.default_unit_size))} · {copy.bankroll}: {number(Number(data.default_bankroll))}</p>
        <EquityCurve values={stats.curve.map(p => p.units)} label={copy.net} /></>}
    </section>
    <section className="bento-card p-6">
      <h2 className="font-display text-xl font-bold">{copy.tracker}</h2>
      <div className="my-4 flex gap-2">{(['pending', 'settled'] as const).map(t => <button key={t} className={action}
        aria-pressed={tab === t} onClick={() => setTab(t)}>{copy[t]} · {stats[`${t}_count`]}</button>)}</div>
      {visible.length ? <div className="grid gap-3 xl:grid-cols-2">{visible.map(pick => <TrackerCard key={pick.pick_id} pick={pick} locale={locale}
        copy={copy} onChange={() => router.refresh()} number={number} />)}</div> : <p className="text-sm">{copy.noRows}</p>}
    </section>
    <nav className="flex flex-wrap gap-2" aria-label={copy.links}>
      {(['picks', 'ledger', 'tools'] as const).map(path => <Link key={path} className={action} href={`/${locale}/${path}`}>{dict.nav[path]} →</Link>)}
      <Link className={action} href={`/${locale}/tennis`}>Tennis · <small>BETA</small> →</Link>
    </nav>
  </div>;
}