'use client';

import { useMemo, useState } from 'react';
import { Calculator, Info } from 'lucide-react';
import { checkBookieOdds, formatFairOdds, impliedProbability } from '@/lib/markets/fairPrice';
import { formatMarketSelection } from '@/lib/markets/marketLabels';
import type { FairPriceSnapshot } from '@/lib/ledger/fairPriceQueries';
import { getDictionary, type AppLocale } from '@/i18n/locales';

export function BookieOddsChecker({ markets, locale }: { markets: FairPriceSnapshot[]; locale: AppLocale }) {
  const t = getDictionary(locale).phase11;
  const [selection, setSelection] = useState('0');
  const [oddsText, setOddsText] = useState('');
  const market = markets[Number(selection)] ?? markets[0];
  const odds = oddsText.trim() ? Number(oddsText) : Number.NaN;
  const result = useMemo(() => checkBookieOdds(odds, market?.sharp_fair_odds ?? Number.NaN), [odds, market?.sharp_fair_odds]);
  const implied = impliedProbability(odds);
  if (!markets.length) return null;
  return <section className="min-w-0 rounded-2xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] p-4 sm:p-6" aria-labelledby="bookie-checker-title">
    <div className="flex items-start gap-3"><span className="rounded-xl bg-[var(--bg-surface)] p-2 text-[var(--accent-terracotta)]"><Calculator className="h-5 w-5"/></span><div><h2 id="bookie-checker-title" className="font-display mt-1 text-xl font-bold">{t.checkerTitle}</h2><p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">{t.checkerNote}</p></div></div>
    <div className="mt-5 grid min-w-0 gap-3 sm:grid-cols-2"><label className="min-w-0 text-xs font-semibold">{t.outcome}<select value={selection} onChange={event => setSelection(event.target.value)} className="mt-1.5 min-h-11 w-full min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-sm">{markets.map((row, index) => <option translate="no" className="notranslate" key={`${row.market}:${row.selection}:${row.line_key}`} value={index}>{formatMarketSelection(row.market, locale, row.selection, row.line)} · {formatFairOdds(row.sharp_fair_odds)}</option>)}</select></label>
      <label className="min-w-0 text-xs font-semibold">{t.yourOdds}<input inputMode="decimal" autoComplete="off" type="number" min="1.02" step="any" value={oddsText} onChange={event => setOddsText(event.target.value)} className="mt-1.5 min-h-11 w-full min-w-0 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 font-quant text-base outline-none focus:border-[var(--accent-terracotta)]"/></label></div>
    <div className="mt-4 grid gap-3 sm:grid-cols-3"><div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3"><p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">{t.probability}</p><p className="mt-1 font-quant text-lg font-bold"><span translate="no" className="notranslate">{implied === null ? '—' : `${(implied * 100).toFixed(2)}%`}</span></p></div><div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3"><p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">{t.impliedEv}</p><p className="mt-1 font-quant text-lg font-bold"><span translate="no" className="notranslate">{result.evPct === null ? '—' : `${result.evPct > 0 ? '+' : ''}${result.evPct.toFixed(2)}%`}</span></p></div><div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3"><p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">{t.stake}</p><p className="mt-1 font-quant text-sm font-bold"><span translate="no" className="notranslate">{result.quarterKellyUnits === null ? '—' : `${result.flatStakeUnits?.toFixed(2)} U flat · ${result.quarterKellyUnits.toFixed(3)} U ¼ Kelly`}</span></p></div></div>
    <p role="status" aria-live="polite" className={`mt-3 rounded-xl px-3 py-2.5 text-xs font-semibold ${result.verdict === 'PLAYABLE' ? 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]' : result.verdict === 'NEGATIVE' ? 'bg-[var(--quant-negative-soft)] text-[var(--quant-negative)]' : 'bg-[var(--bg-surface)] text-[var(--text-secondary)]'}`}>{t[result.verdict]}</p>
    <p className="mt-3 flex items-start gap-2 text-[10px] leading-relaxed text-[var(--text-tertiary)]"><Info className="mt-0.5 h-3.5 w-3.5 shrink-0"/>{t.kellyNote}</p>
  </section>;
}