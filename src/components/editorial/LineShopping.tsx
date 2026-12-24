'use client';

import { useEffect, useMemo, useState } from 'react';
import { lineShoppingLabels } from '@/i18n/lineShopping';
import type { BookmakerOffer, LedgerPick } from '@/lib/ledger/ledgerQueries';

const STORAGE_KEY = 'salmo.my-bookmakers.v1';
const STALE_MS = 30 * 60_000;
const odds = (value: number) => Number(value).toFixed(2);
const ev = (value: number) => `${value > 0 ? '+' : ''}${Number(value).toFixed(2)}%`;

export function bestSelectedOffer(offers: BookmakerOffer[], selected: string[]) {
  return offers.find(o => o.execution_band === 'PLAYABLE' && (!selected.length || selected.includes(o.bookmaker_key)));
}

export function useBookmakerPreferences(picks: LedgerPick[], enabled: boolean) {
  const [selected, setSelected] = useState<string[]>([]);
  const [now, setNow] = useState<number | null>(null);
  const books = useMemo(() => Array.from(new Map(picks.flatMap(p => (p.offers ?? []).map(o =>
    [o.bookmaker_key, o.bookmaker_label] as const))).entries()).sort((a, b) => a[1].localeCompare(b[1])), [picks]);
  useEffect(() => {
    if (!enabled) return;
    try {
      const saved: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]');
      if (Array.isArray(saved)) setSelected([...new Set(saved.filter((key): key is string => typeof key === 'string'))]);
    } catch { /* default to All Books */ }
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 30_000);
    return () => window.clearInterval(timer);
  }, [enabled]);
  function select(keys: string[]) {
    setSelected(keys);
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(keys)); } catch { /* in-memory preferences still work */ }
  }
  return { selected, select, books, now };
}

export function MyBookmakers({ locale, books, selected, select }: {
  locale: string; books: [string, string][]; selected: string[]; select: (keys: string[]) => void;
}) {
  const l = lineShoppingLabels(locale);
  return (
    <div className="sticky top-[var(--editorial-header-height,4rem)] z-20 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2.5 shadow-sm">
      <details>
        <summary className="cursor-pointer text-sm font-bold text-[var(--text-primary)]">
          {l.myBooks} <span className="ml-2 font-quant text-xs font-normal text-[var(--text-secondary)]">
            {selected.length ? `${selected.length} ${l.selected}` : l.allBooks}
          </span>
        </summary>
        <fieldset className="mt-3 flex max-h-40 flex-wrap items-center gap-2 overflow-y-auto" aria-label={l.myBooks}>
          <button type="button" aria-pressed={!selected.length} onClick={() => select([])}
            className="rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-1 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]">{l.allBooks}</button>
          {Array.from(new Map([...selected.map(key => [key, key] as const), ...books])).map(([key, label]) => (
            <label key={key} className="flex cursor-pointer items-center gap-1.5 rounded-full bg-[var(--bg-subtle)] px-3 py-1 text-xs text-[var(--text-primary)]">
              <input type="checkbox" checked={selected.includes(key)} onChange={e =>
                select(e.target.checked ? [...selected, key] : selected.filter(k => k !== key))} />
              <span translate="no" className="notranslate">{label}</span>
            </label>
          ))}
        </fieldset>
      </details>
    </div>
  );
}

const badgeStyles = {
  PLAYABLE: 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)] font-semibold',
  MARGINAL: 'bg-[var(--quant-warning-soft)] text-[var(--quant-warning)] font-semibold',
  SKIP: 'bg-[var(--bg-subtle)] text-[var(--text-secondary)]',
  OUTLIER_REJECTED: 'bg-[var(--quant-negative-soft)] text-[var(--quant-negative)] font-semibold',
};

export function ExecutionStrip({ pick, locale, selected, now }: {
  pick: LedgerPick; locale: string; selected: string[]; now: number | null;
}) {
  const l = lineShoppingLabels(locale);
  const offers = pick.offers ?? [];
  const best = bestSelectedOffer(offers, selected);
  if (!offers.length || pick.min_playable_odds == null || pick.fair_odds == null) {
    return <div className="space-y-1 px-5 pb-4 text-xs text-[var(--text-secondary)]">
      {!selected.length && <p className="font-quant"><span translate="no" className="notranslate">{odds(pick.best_odds)}</span> · <span translate="no" className="notranslate">{pick.best_bookmaker}</span> · <span translate="no" className="notranslate">{ev(pick.ev_pct)}</span> EV</p>}
      <p>{l.unavailable}</p>
    </div>;
  }
  const updated = best && Date.parse(best.quoted_at);
  const stale = updated && now !== null && now - updated > STALE_MS;
  return (
    <div className="mx-4 mb-4 border-l-2 border-[var(--accent-terracotta)] bg-[var(--bg-subtle)] px-3 py-2.5 md:mx-5">
      <dl className="flex flex-wrap items-baseline gap-x-6 gap-y-2 text-xs">
        {best && <div><dt className="text-[var(--text-secondary)]">{l.best}</dt><dd className="font-quant text-sm font-bold">
          <span translate="no" className="notranslate">{odds(best.decimal_odds)}</span> <span className="text-xs"><span translate="no" className="notranslate">{best.bookmaker_label}</span> · <span translate="no" className="notranslate">{ev(best.ev_pct)}</span> EV</span>
          {Number(best.net_odds) !== Number(best.decimal_odds) && <span className="ml-1 text-xs font-normal text-[var(--text-secondary)]">
            ({l.net}: <span translate="no" className="notranslate">{Number(best.net_odds).toFixed(3)}</span>)
          </span>}
        </dd></div>}
        <div><dt className="text-[var(--text-secondary)]">{l.minimum}</dt><dd className="font-quant font-semibold"><span translate="no" className="notranslate">{odds(pick.min_playable_odds)}</span></dd></div>
        <div><dt className="text-[var(--text-secondary)]">{l.fair}</dt><dd className="font-quant font-semibold"><span translate="no" className="notranslate">{odds(pick.fair_odds)}</span></dd></div>
        <div className="rounded-full border border-[var(--border-hairline)] px-2 py-0.5 font-quant">
          <dt className="sr-only">{l.coverage}</dt><dd>{pick.playable_books_count}/{pick.total_books_quoted} {l.coverage}</dd>
        </div>
        {best && updated && <div className={stale ? 'rounded bg-[var(--quant-warning-soft)] px-2 py-0.5 font-medium text-[var(--quant-warning)]' : 'text-[var(--text-secondary)]'}>
          <dt className="inline">{l.quoted} </dt><dd className="inline"><time dateTime={best.quoted_at}>
            {new Intl.DateTimeFormat(locale, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', timeZone: 'UTC' }).format(updated)} UTC
          </time>{stale ? ` · ${l.stale}` : ''}</dd>
        </div>}
      </dl>
      {!best && <p role="status" className="mt-2 text-xs text-[var(--text-secondary)]">{l.noPick} <span translate="no" className="notranslate">{odds(pick.min_playable_odds)}</span></p>}
      <details className="mt-2 border-t border-[var(--border-hairline)] pt-2">
        <summary className="cursor-pointer text-xs font-semibold">{l.compare}</summary>
        <div className="overflow-x-auto">
          <table className="mt-1 w-full whitespace-nowrap text-left font-quant text-xs" aria-label={l.compare}>
            <thead><tr>{[l.bookmaker, l.odds, l.net, 'EV', l.band].map(label => <th key={label} scope="col" className="px-2 py-1">{label}</th>)}</tr></thead>
            <tbody>{offers.map(o => <tr key={o.bookmaker_key} className="border-t border-[var(--border-hairline)]">
              <th scope="row" className="px-2 py-1.5"><span translate="no" className="notranslate">{o.bookmaker_label}</span></th>
              <td className="px-2"><span translate="no" className="notranslate">{odds(o.decimal_odds)}</span></td><td className="px-2">{odds(o.net_odds)}</td>
              <td className="px-2"><span translate="no" className="notranslate">{ev(o.ev_pct)}</span></td><td className="px-2">
                <span className={`rounded-full px-2 py-0.5 ${badgeStyles[o.execution_band]}`}>{l.badge[o.execution_band]}</span>
                {o.execution_band === 'SKIP' && <span className="ml-1.5 text-[var(--text-secondary)]">
                  <span translate="no" className="notranslate">{o.ev_pct < 0 ? l.below : Number(o.ev_pct) === 0 ? l.atFair : l.outside}</span></span>}
              </td>
            </tr>)}</tbody>
          </table>
        </div>
      </details>
    </div>
  );
}