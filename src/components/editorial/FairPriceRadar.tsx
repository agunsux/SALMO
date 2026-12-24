'use client';

import Link from 'next/link';
import { useMemo, useState } from 'react';
import { ArrowUpRight, Search, ShieldCheck } from 'lucide-react';
import { formatMarketSelection } from '@/lib/markets/marketLabels';
import { marketSpreadTier, PUBLIC_FAIR_PRICE_LEAGUES } from '@/lib/markets/fairPrice';
import type { FairPriceFixture } from '@/lib/ledger/fairPriceQueries';
import { getDictionary, type AppLocale } from '@/i18n/locales';

const LEAGUE_NAMES: Record<string, string> = { E0: 'Premier League', E1: 'Championship', E2: 'League One', E3: 'League Two', I1: 'Serie A', I2: 'Serie B', D1: 'Bundesliga', T1: 'Süper Lig' };
const dateFormat = (date: string, locale: string, timeZone: string) => new Intl.DateTimeFormat(locale, { timeZone, weekday: 'short', day: '2-digit', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(date));

export function FairPriceRadar({ fixtures, locale }: { fixtures: FairPriceFixture[]; locale: AppLocale }) {
  const t = getDictionary(locale).phase11;
  const [league, setLeague] = useState('ALL');
  const [search, setSearch] = useState('');
  const visible = useMemo(() => fixtures.filter(fixture => (league === 'ALL' || fixture.league_code === league)
    && `${fixture.home_team} ${fixture.away_team}`.toLocaleLowerCase().includes(search.trim().toLocaleLowerCase())), [fixtures, league, search]);
  return <div className="space-y-6">
    <header className="relative overflow-hidden rounded-[2rem] border border-[var(--border-hairline)] bg-[radial-gradient(ellipse_at_92%_12%,rgba(191,102,72,.16),transparent_43%),var(--bg-surface)] p-6 sm:p-10">
      <div className="relative max-w-3xl"><span className="font-quant text-[10px] font-semibold uppercase tracking-[.2em] text-[var(--accent-terracotta)]"><span translate="no" className="notranslate">SALMO</span> / Market desk · Football · 01</span>
        <h1 className="font-display mt-4 text-4xl font-extrabold tracking-tight sm:text-5xl">{t.radarTitle}</h1>
        <p className="mt-4 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">A quiet screen for sharp-benchmarked Moneyline and Asian Handicap. Derived <span translate="no" className="notranslate">SALMO</span> prices only—no third-party bookmaker quote boards.</p>
        <div className="mt-5 inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-[10px] text-[var(--text-secondary)]"><ShieldCheck className="h-3.5 w-3.5 text-[var(--quant-positive)]"/>8 public leagues · archive-model labels shown only when verified</div>
      </div>
    </header>
    <section className="space-y-4" aria-label="Fair-price fixtures">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="font-quant text-xs text-[var(--text-secondary)]"><strong className="text-[var(--text-primary)]">{visible.length}</strong> {t.fixturesMonitored} <span className="text-[var(--text-tertiary)]">/ {fixtures.length} total</span></p>
        <label className="relative"><Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-[var(--text-tertiary)]"/><input value={search} onChange={event => setSearch(event.target.value)} placeholder={t.search} aria-label={t.search} className="min-h-10 w-full rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-9 pr-3 text-sm outline-none focus:border-[var(--accent-terracotta)] sm:w-52"/></label>
      </div>
      <div className="flex gap-2 overflow-x-auto pb-1" aria-label="Filter by league">
        {['ALL', ...PUBLIC_FAIR_PRICE_LEAGUES].map(code => <button key={code} type="button" onClick={() => setLeague(code)} aria-pressed={league === code} className={`shrink-0 rounded-full border px-3 py-1.5 font-quant text-[10px] transition-colors ${league === code ? 'border-[var(--accent-terracotta)] bg-[var(--accent-terracotta)] text-white' : 'border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'}`}>{code === 'ALL' ? t.allLeagues : LEAGUE_NAMES[code]}</button>)}
      </div>
      {visible.length === 0 ? <div className="rounded-2xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] px-5 py-12 text-center"><span className="font-quant text-[10px] uppercase tracking-[.18em] text-[var(--accent-terracotta)]">{t.derivedOnly}</span><h2 className="font-display mt-3 text-xl font-bold">{fixtures.length === 0 ? t.empty : t.noMatches}</h2><p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-[var(--text-secondary)]">{fixtures.length === 0 ? `${t.emptyNote} ${t.nextScan}` : t.retry}</p></div> : <div className="grid gap-4 lg:grid-cols-2">{visible.map((fixture, index) => <article key={fixture.fixture_key} className="group min-w-0 rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-4 transition-colors hover:border-[var(--border-strong)] sm:p-5" style={{ animationDelay: `${Math.min(index, 8) * 35}ms` }}>
        <div className="flex flex-wrap items-center justify-between gap-2"><span className="font-quant text-[10px] font-semibold uppercase tracking-[.12em] text-[var(--accent-terracotta)]"><span translate="no" className="notranslate">{LEAGUE_NAMES[fixture.league_code] ?? fixture.league_code}</span></span><span className="font-quant text-[10px] text-[var(--text-tertiary)]">WIB {dateFormat(fixture.kickoff_utc, locale, 'Asia/Jakarta')} · UTC {dateFormat(fixture.kickoff_utc, 'en-GB', 'UTC')}</span></div>
        <div className="mt-3 flex items-center gap-2 font-display text-lg font-bold leading-snug"><span className="min-w-0 break-words"><span translate="no" className="notranslate">{fixture.home_team}</span> <span className="font-normal text-[var(--text-tertiary)]">vs</span> <span translate="no" className="notranslate">{fixture.away_team}</span></span><Link href={`/${locale}/fixtures/${fixture.slug}`} aria-label={`Inspect ${fixture.home_team} versus ${fixture.away_team}`} className="ml-auto shrink-0 rounded-full border border-[var(--border-hairline)] p-2 text-[var(--accent-terracotta)] hover:bg-[var(--accent-terracotta-soft)]"><ArrowUpRight className="h-4 w-4"/></Link></div>
        <div className="mt-4 divide-y divide-[var(--border-hairline)]">{fixture.markets.map(row => <div key={`${row.market}:${row.selection}:${row.line_key}`} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 py-3 first:pt-0 last:pb-0"><div className="min-w-0"><p className="truncate text-xs font-semibold">{formatMarketSelection(row.market, locale, row.selection, row.line)}</p><p className="mt-1 break-words font-quant text-[10px] text-[var(--text-tertiary)]">Fair <span translate="no" className="notranslate">{row.sharp_fair_odds.toFixed(2)}</span> · Playable <span translate="no" className="notranslate">{row.min_playable_odds.toFixed(2)}</span> · +5% <span translate="no" className="notranslate">{row.strong_value_odds.toFixed(2)}</span></p></div><span className={`max-w-40 rounded-full px-2 py-1 font-quant text-[9px] font-semibold ${row.status === 'SIGNAL_ACTIVE' ? 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]' : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)]'}`}><span translate="no" className="notranslate">{row.status === 'SIGNAL_ACTIVE' ? 'SEALED' : `WAIT · ${row.min_playable_odds.toFixed(2)}`}</span></span></div>)}</div>
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] pt-3 font-quant text-[10px] text-[var(--text-tertiary)]"><span>Spread · {marketSpreadTier(fixture.markets[0]?.soft_median_spread_pct).replace('_', ' ')}</span><time dateTime={fixture.updated_at}>{t.updated} {dateFormat(fixture.updated_at, 'en-GB', 'UTC')} UTC</time></div>
      </article>)}</div>}
      <p className="text-[11px] leading-relaxed text-[var(--text-tertiary)]">{t.derivedOnly} {t.disclaimer}</p>
    </section>
  </div>;
}