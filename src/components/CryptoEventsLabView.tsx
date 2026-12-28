'use client';

import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { Radar } from '@/lib/cryptoEvents/feed';
import type { manualQuote } from '@/lib/cryptoEvents/pricing';

type Contract = Radar['contracts'][number];
type Quote = NonNullable<ReturnType<typeof manualQuote>> & { deribit_health: string };
const panel = 'min-w-0 rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]';
const control = 'min-h-10 min-w-0 rounded-lg border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3 py-2 text-sm';
const accent = 'rounded-lg border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3 py-2 font-semibold text-[var(--accent-terracotta)] disabled:opacity-50';
const muted = 'text-[var(--text-secondary)]';
const pct = (value: number | null) => value === null ? '—' : `${value.toFixed(2)}%`;
const probability = (value: number | null) => pct(value === null ? null : value * 100);
const ask = (value: number) => `$${value.toFixed(3)}`;
const money = (value: number | null, locale: string) => value === null ? '—' : new Intl.NumberFormat(locale, { style: 'currency', currency: 'USD', maximumFractionDigits: 2 }).format(value);

function Status({ value }: { value: Contract['quality_status'] }) {
  return <span className={`inline-flex max-w-full rounded-md border border-[var(--border-hairline)] px-1.5 py-1 font-quant text-[10px] font-bold ${value === 'PLUS_EV' ? 'text-[var(--quant-positive)]' : muted}`}>{value}</span>;
}

const columns = ['Contract', 'Time left', 'Deribit reference', 'Fair YES: BS / spread', 'Side, ask & liquidity', 'Gross EV', 'Guard'];
function cells(c: Contract, locale: string) {
  return [
    <div key="contract"><div className="flex flex-wrap items-center gap-1.5"><strong>{c.asset} &gt; {money(c.strike, locale)}</strong><span className="rounded border border-[var(--border-hairline)] px-1.5 font-quant text-[10px]">{c.venue}</span></div><div className={`mt-1 ${muted}`}>{c.title}</div></div>,
    <span key="time">{c.hours_left.toFixed(1)}h</span>,
    <div key="ref"><div className="break-words">{c.ref_option}</div><div className={muted}>{pct(c.ref_iv_pct)} IV · {c.expiry_gap_hours.toFixed(1)}h gap</div></div>,
    <span key="fair">{probability(c.bs)} / {probability(c.bl)}</span>,
    <div key="ask"><strong>{c.side} {ask(c.best_ask)}</strong><div className={muted}>Spread {probability(c.spread)}</div><div className={`break-words ${muted}`}>{c.liquidity === null ? 'Ask depth unverified' : `${c.liquidity.toLocaleString(locale)} ${c.liquidity_field}`}</div></div>,
    <strong key="ev">{pct(c.conservative_ev_pct)}</strong>,
    <Status key="guard" value={c.quality_status} />,
  ];
}

export function CryptoEventsLabView({ locale, label, subtitle }: { locale: string; label: string; subtitle: string }) {
  const [radar, setRadar] = useState<Radar | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [asset, setAsset] = useState('All');
  const [venue, setVenue] = useState('All');
  const [guarded, setGuarded] = useState(false);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [quoteError, setQuoteError] = useState('');
  const [quoting, setQuoting] = useState(false);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoading(true); setError('');
    try {
      const response = await fetch('/api/crypto-events/radar', { cache: 'no-store', signal });
      if (!response.ok) throw new Error('Could not refresh the radar.');
      setRadar(await response.json() as Radar);
    } catch { if (!signal?.aborted) setError('Could not refresh the radar. Previously loaded data may be stale.'); }
    finally { if (!signal?.aborted) setLoading(false); }
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    void refresh(controller.signal);
    const timer = setInterval(() => { void refresh(controller.signal); }, 60_000);
    return () => { controller.abort(); clearInterval(timer); };
  }, [refresh]);

  async function calculate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setQuote(null); setQuoteError(''); setQuoting(true);
    const params = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, key) => { if (typeof value === 'string' && value !== '') params.set(key, value); });
    try {
      const response = await fetch(`/api/crypto-events/quote?${params}`, { signal: AbortSignal.timeout(6_000) });
      if (!response.ok) { const failure = await response.json() as { error?: string }; throw new Error(failure.error ?? 'Quote unavailable.'); }
      setQuote(await response.json() as Quote);
    } catch (failure) { setQuoteError(failure instanceof Error ? failure.message : 'Quote unavailable.'); }
    finally { setQuoting(false); }
  }

  const contracts = (radar?.contracts ?? []).filter(c => (asset === 'All' || asset === c.asset) && (venue === 'All' || venue === c.venue) && (!guarded || c.quality_status === 'PLUS_EV'));
  const updated = radar?.fetched_at_utc ? new Date(radar.fetched_at_utc) : null;
  const time = (zone: string) => updated?.toLocaleTimeString(locale, { timeZone: zone, hour12: false });
  return <div className="min-w-0 space-y-7">
    <header className="space-y-3 border-b border-[var(--border-hairline)] pb-6">
      <span className="inline-flex rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3 py-1 font-quant text-[10px] font-bold tracking-[0.2em] text-[var(--accent-terracotta)]">LAB · BETA</span>
      <h1 className="font-display text-4xl font-extrabold tracking-tight sm:text-5xl">{label} Events Lab</h1>
      <p className={`max-w-3xl text-sm leading-relaxed ${muted}`}>{subtitle}</p>
    </header>

    <section aria-label="Market data status" className={`${panel} grid grid-cols-2 gap-4 p-4 sm:grid-cols-4`}>
      {([['BTC', radar?.spot_btc], ['ETH', radar?.spot_eth]] as const).map(([symbol, spot]) => <div key={symbol} className="min-w-0">
        <div className={`font-quant text-[10px] uppercase tracking-wider ${muted}`}>{symbol} · Deribit Index</div><div className="break-words font-quant text-lg font-bold">{money(spot ?? null, locale)}</div>
      </div>)}
      <div className="text-xs leading-relaxed" aria-live="polite">
        {([['Deribit', 'deribit'], ['Kalshi', 'kalshi'], ['Polymarket', 'polymarket']] as const).map(([name, key]) => <div key={key}><strong>{name}</strong> · {radar?.venue_health[key] ?? '—'}</div>)}
      </div>
      <div className={`text-xs ${muted}`}><button type="button" disabled={loading} onClick={() => void refresh()} className={accent}>{loading ? 'Refreshing…' : 'Refresh'}</button>
        <div className="mt-2">{radar?.contracts.length ?? '—'} active priced contracts</div><div>Updated {updated ? `${time('UTC')} UTC / ${time('Asia/Jakarta')} WIB` : '—'}</div>
      </div>
      {error && <p role="alert" className="col-span-full text-sm">{error}</p>}
    </section>

    <section aria-labelledby="crypto-radar" className="min-w-0 space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3"><h2 id="crypto-radar" className="font-display text-2xl font-bold">Contract radar</h2>
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Filter asset" className={control} value={asset} onChange={e => setAsset(e.target.value)}>{['All', 'BTC', 'ETH'].map(v => <option key={v} value={v}>{v === 'All' ? 'All assets' : v}</option>)}</select>
          <select aria-label="Filter venue" className={control} value={venue} onChange={e => setVenue(e.target.value)}>{['All', 'Kalshi', 'Polymarket'].map(v => <option key={v} value={v}>{v === 'All' ? 'All venues' : v}</option>)}</select>
          <label className="flex items-center gap-2 p-2 text-sm"><input type="checkbox" checked={guarded} onChange={e => setGuarded(e.target.checked)} />Playable Guards Only</label>
        </div>
      </div>
      {!contracts.length && <p className={`${panel} p-5 text-sm ${muted}`} role="status">{loading ? 'Loading public market feeds…' : 'No priced contracts match these filters. Check feed health or try refreshing.'}</p>}
      {!!contracts.length && <>
        <div className={`${panel} hidden xl:block`}><table className="w-full table-fixed text-left text-xs">
          <thead className={`bg-[var(--bg-subtle)] font-quant uppercase ${muted}`}><tr>{columns.map((name, i) => <th scope="col" key={name} className={`break-words p-2.5 ${i === 0 ? 'w-[22%]' : i === 1 ? 'w-[8%]' : ''}`}>{name}</th>)}</tr></thead>
          <tbody>{contracts.map(c => <tr key={`${c.venue}:${c.id}`} className="border-t border-[var(--border-hairline)]">{cells(c, locale).map((cell, i) => <td key={columns[i]} className="break-words p-2.5 align-top">{cell}</td>)}</tr>)}</tbody>
        </table></div>
        <div className="grid gap-3 sm:grid-cols-2 xl:hidden">{contracts.map(c => {
          const [heading, ...values] = cells(c, locale);
          return <article className={`${panel} p-4 text-sm`} key={`${c.venue}:${c.id}`}>
            {heading}<dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-3 border-t border-[var(--border-hairline)] pt-3 text-xs">
              {values.map((value, i) => <div className="min-w-0 break-words" key={columns[i + 1]}><dt className={`mb-0.5 ${muted}`}>{columns[i + 1]}</dt><dd>{value}</dd></div>)}
            </dl>
          </article>;
        })}</div>
      </>}
    </section>

    <section aria-labelledby="crypto-calculator" className={`${panel} space-y-4 p-4 sm:p-6`}>
      <h2 id="crypto-calculator" className="font-display text-2xl font-bold">Manual fair-price calculator</h2>
      <form onSubmit={calculate} className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <label className="grid gap-1 text-xs">Asset<select className={control} name="asset"><option>BTC</option><option>ETH</option></select></label>
        <label className="grid gap-1 text-xs">Strike (USD)<input className={control} type="number" name="strike" min="0.01" step="any" required /></label>
        <label className="grid gap-1 text-xs">Hours to expiry<input className={control} type="number" name="hours" min="0.5" max="840" step="any" required /></label>
        <label className="grid gap-1 text-xs">Market YES ask<input className={control} type="number" name="ask" min="0.01" max="0.99" step="any" required /></label>
        <label className="grid gap-1 text-xs">Market NO ask (optional)<input className={control} type="number" name="no_ask" min="0.01" max="0.99" step="any" /></label>
        <button className={`${accent} self-end`} type="submit" disabled={quoting}>{quoting ? 'Calculating…' : 'Calculate'}</button>
      </form>
      <div aria-live="polite">
        {quoteError && <p className="text-sm" role="alert">{quoteError}</p>}
        {quote && <dl className="grid grid-cols-2 gap-3 border-t border-[var(--border-hairline)] pt-4 text-sm sm:grid-cols-3">
          {[
            ['Deribit reference', `${quote.ref_option} · ${pct(quote.ref_iv_pct)} IV · ${quote.expiry_gap_hours.toFixed(1)}h gap · ${quote.deribit_health}`], ['BS fair YES', probability(quote.bs)],
            ['Call-spread fair YES', probability(quote.bl)], ['Gross EV YES / NO', `${pct(quote.gross_ev_yes_pct)} / ${quote.no_ask === null ? 'NO ask required' : pct(quote.gross_ev_no_pct)}`],
            ['Max ask at +2% gross EV (YES / NO)', `${ask(quote.max_playable_yes_ask)} / ${ask(quote.max_playable_no_ask)}`], ['Model basis', quote.model_basis],
          ].map(([key, value]) => <div key={key} className="min-w-0 break-words"><dt className={`text-xs ${muted}`}>{key}</dt><dd className="font-quant">{value}</dd></div>)}
        </dl>}
      </div>
    </section>

    <aside className={`${panel} space-y-2 p-4 text-sm leading-relaxed ${muted}`}>
      <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">Methodology & limitations</h2>
      <p>A European binary observes the price at a specified time; a one-touch barrier observes the price throughout a window and is excluded. Deribit options expire at 08:00 UTC. Kalshi uses CF Benchmarks for these series, while the Polymarket closing-price contracts may use Binance. Timing and settlement indices are not interchangeable.</p>
      <p>The radar uses the lower side-specific probability from Black–Scholes and the Deribit call spread when both are available. Returns are gross, before venue fees. Kalshi liquidity guard uses at least 100 contracts of reported open interest or 24-hour volume. Gamma market-wide liquidity does not verify the $250 ask-depth guard.</p>
      <p>Research only. No order execution. Not financial or wagering advice.</p>
    </aside>
  </div>;
}
