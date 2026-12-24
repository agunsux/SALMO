'use client';

import { formatMarketSelection, formatMarketSide } from '@/lib/markets/marketLabels';
import { useMemo, useState } from 'react';
import Link from 'next/link';
import { getDictionary } from '@/i18n/locales';
import {
  Activity,
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Calculator,
  CalendarClock,
  ShieldCheck,
} from 'lucide-react';
import {
  computeMiniKelly,
  getNoSignalCopy,
  type MarketDriftRow,
  type WeeklySettlementRecap,
} from '@/lib/ledger/marketIntelligence';

interface NoSignalMarketIntelligenceProps {
  locale: string;
  marketDrift: MarketDriftRow[];
  weeklyRecap: WeeklySettlementRecap;
  isFilteredEmpty?: boolean;
  radarCount?: number;
}

export function NoSignalMarketIntelligence({
  locale,
  marketDrift,
  weeklyRecap,
  isFilteredEmpty = false,
  radarCount = 0,
}: NoSignalMarketIntelligenceProps) {
  const copy = getNoSignalCopy(locale);
  const radarCopy = getDictionary(locale).phase11;

  const [bankroll, setBankroll] = useState<string>('1000');
  const [winProbPct, setWinProbPct] = useState<string>('54');
  const [decimalOdds, setDecimalOdds] = useState<string>('2.05');
  const [kellyFraction, setKellyFraction] = useState<number>(0.25);

  const kelly = useMemo(
    () =>
      computeMiniKelly({
        bankroll: Number(bankroll),
        winProbPct: Number(winProbPct),
        decimalOdds: Number(decimalOdds),
        kellyFraction,
      }),
    [bankroll, winProbPct, decimalOdds, kellyFraction]
  );

  return (
    <section
      data-testid="no-signal-market-intelligence"
      className="space-y-4"
      aria-label={copy.title}
    >
      {/* 1. Discipline & Capital Protection Banner */}
      <div className="bento-card p-6 border-[var(--border-subtle)]">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-2 max-w-2xl">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-[var(--accent-terracotta)]">
              <ShieldCheck className="h-3.5 w-3.5" />
              {copy.badge}
            </span>
            <h3 className="font-display text-lg font-bold tracking-tight text-[var(--text-primary)]">
              {copy.title}
            </h3>
            <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
              {isFilteredEmpty ? copy.filterNote : copy.subtitle}
            </p>
          </div>
          <Link
            href={`/${locale}/ledger`}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3.5 py-2 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)] transition-colors"
          >
            <span>{locale === 'id' ? 'Lihat Ledger Publik' : 'Inspect Public Ledger'}</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      <Link href={`/${locale}/radar`} className="inline-flex min-h-11 items-center gap-2 rounded-full border border-[var(--accent-terracotta)] px-4 py-2 text-xs font-semibold">{radarCopy.radarTitle} · {radarCount} {radarCopy.fixturesMonitored}</Link>

      {/* 2-4. Three-Column Market Intelligence Strip */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {/* Card A: Recent Market Drift (Opening Fair -> Closing Sharp) */}
        <div className="bento-card p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-[var(--accent-terracotta)]">
              <Activity className="h-4 w-4" />
              <h4 className="font-display text-sm font-bold text-[var(--text-primary)]">
                {copy.driftTitle}
              </h4>
            </div>
            <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">{copy.driftSubtitle}</p>

            {marketDrift.length === 0 ? (
              <p className="mt-4 rounded-lg border border-dashed border-[var(--border-subtle)] p-4 text-xs text-[var(--text-secondary)]">
                {copy.driftEmpty}
              </p>
            ) : (
              <ul className="mt-3 divide-y divide-[var(--border-subtle)]">
                {marketDrift.map(row => (
                  <li key={row.pick_id} className="py-2.5 first:pt-1 last:pb-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-[10px] font-semibold uppercase text-[var(--accent-terracotta)]">
                        <span translate="no" className="notranslate">{row.league_code}</span> • {formatMarketSide(formatMarketSelection(row.selection, locale), locale)}
                      </span>
                      <span className="inline-flex items-center gap-0.5 font-mono text-[11px] font-semibold text-[var(--text-primary)]">
                        {row.direction === 'steamed' && (
                          <ArrowUpRight className="h-3.5 w-3.5 text-emerald-700" />
                        )}
                        {row.direction === 'drifted' && (
                          <ArrowDownRight className="h-3.5 w-3.5 text-amber-700" />
                        )}
                        <span translate="no" className="notranslate">{row.clv_pct !== null
                          ? `CLV ${row.clv_pct > 0 ? '+' : ''}${row.clv_pct.toFixed(2)}%`
                          : row.drift_pct_pts !== null
                            ? `${row.drift_pct_pts > 0 ? '+' : ''}${row.drift_pct_pts.toFixed(1)} pp`
                            : copy.flatLabel}</span>
                      </span>
                    </div>
                    <p className="mt-0.5 truncate text-xs font-medium text-[var(--text-primary)]">
                      {row.match_label} {row.final_score && <span className="font-mono text-[10px] tabular-nums">{row.final_score}</span>}
                    </p>
                    <p className="mt-0.5 font-mono text-[11px] text-[var(--text-secondary)]">
                      Open <span translate="no" className="notranslate">{row.opening_fair_odds.toFixed(2)}</span> ({row.opening_fair_prob}%) →{' '}
                      <span translate="no" className="notranslate">{row.closing_fair_odds
                        ? `Close ${row.closing_fair_odds.toFixed(2)} (${row.closing_sharp_prob}%)`
                        : 'Close n/a'}</span>
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>

        {/* Card B: 7-Day Settled Recap */}
        <div className="bento-card p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-[var(--accent-terracotta)]">
              <CalendarClock className="h-4 w-4" />
              <h4 className="font-display text-sm font-bold text-[var(--text-primary)]">
                {copy.recapTitle}
              </h4>
            </div>
            <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">{copy.recapSubtitle}</p>

            {weeklyRecap.settled_count === 0 ? (
              <p className="mt-4 rounded-lg border border-dashed border-[var(--border-subtle)] p-4 text-xs text-[var(--text-secondary)]">
                {copy.recapEmpty}
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                <div className="grid grid-cols-3 gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3 text-center">
                  <div>
                    <div className="font-mono text-[10px] uppercase text-[var(--text-muted)]">
                      {locale === 'id' ? 'W-L-V' : 'Record'}
                    </div>
                    <div className="font-mono text-sm font-bold text-[var(--text-primary)]">
                      {weeklyRecap.wins}-{weeklyRecap.losses}-{weeklyRecap.voids}
                    </div>
                  </div>
                  <div>
                    <div className="font-mono text-[10px] uppercase text-[var(--text-muted)]">
                      Net PnL
                    </div>
                    <div
                      className={`font-mono text-sm font-bold ${
                        weeklyRecap.net_pnl_units >= 0 ? 'text-emerald-700' : 'text-rose-700'
                      }`}
                    >
                      {weeklyRecap.net_pnl_units >= 0 ? '+' : ''}
                      <span translate="no" className="notranslate">{weeklyRecap.net_pnl_units.toFixed(2)}</span>u
                    </div>
                  </div>
                  <div>
                    <div className="font-mono text-[10px] uppercase text-[var(--text-muted)]">
                      Mean CLV
                    </div>
                    <div className="font-mono text-sm font-bold text-[var(--text-primary)]">
                      <span translate="no" className="notranslate">{weeklyRecap.mean_clv_pct !== null
                        ? `${weeklyRecap.mean_clv_pct > 0 ? '+' : ''}${weeklyRecap.mean_clv_pct.toFixed(2)}%`
                        : '—'}</span>
                    </div>
                  </div>
                </div>

                {weeklyRecap.by_league.length > 0 && (
                  <ul className="space-y-1.5">
                    {weeklyRecap.by_league.slice(0, 5).map(lg => (
                      <li
                        key={lg.league_code}
                        className="flex items-center justify-between rounded-md border border-[var(--border-subtle)] px-3 py-1.5 font-mono text-xs"
                      >
                        <span className="font-semibold text-[var(--text-primary)]">
                          <span translate="no" className="notranslate">{lg.league_code}</span> ({lg.settled_count})
                        </span>
                        <span
                          className={`font-bold ${
                            lg.net_pnl_units >= 0 ? 'text-emerald-700' : 'text-rose-700'
                          }`}
                        >
                          {lg.net_pnl_units >= 0 ? '+' : ''}
                          <span translate="no" className="notranslate">{lg.net_pnl_units.toFixed(2)}</span>u
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Card C: Mini Bankroll & Fractional Kelly Calculator */}
        <div className="bento-card p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-[var(--accent-terracotta)]">
              <Calculator className="h-4 w-4" />
              <h4 className="font-display text-sm font-bold text-[var(--text-primary)]">
                {copy.kellyTitle}
              </h4>
            </div>
            <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">{copy.kellySubtitle}</p>

            <div className="mt-3 grid grid-cols-3 gap-2">
              <label className="block">
                <span className="block font-mono text-[10px] uppercase text-[var(--text-muted)]">
                  {copy.kellyBankrollLabel}
                </span>
                <input
                  type="number"
                  min={0}
                  step="50"
                  value={bankroll}
                  onChange={e => setBankroll(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1.5 font-mono text-xs text-[var(--text-primary)]"
                />
              </label>
              <label className="block">
                <span className="block font-mono text-[10px] uppercase text-[var(--text-muted)]">
                  {copy.kellyProbLabel}
                </span>
                <input
                  type="number"
                  min={1}
                  max={99}
                  step="0.5"
                  value={winProbPct}
                  onChange={e => setWinProbPct(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1.5 font-mono text-xs text-[var(--text-primary)]"
                />
              </label>
              <label className="block">
                <span className="block font-mono text-[10px] uppercase text-[var(--text-muted)]">
                  {copy.kellyOddsLabel}
                </span>
                <input
                  type="number"
                  min={1.02}
                  step="0.01"
                  value={decimalOdds}
                  onChange={e => setDecimalOdds(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1.5 font-mono text-xs text-[var(--text-primary)]"
                />
              </label>
            </div>

            <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-[10px] uppercase text-[var(--text-muted)]">
                {copy.kellyFractionLabel}
              </span>
              <div className="inline-flex rounded-md border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-0.5">
                {[0.25, 0.5].map(frac => (
                  <button
                    key={frac}
                    type="button"
                    onClick={() => setKellyFraction(frac)}
                    className={`rounded px-2.5 py-1 font-mono text-[11px] font-semibold transition-colors ${
                      kellyFraction === frac
                        ? 'bg-[var(--accent-terracotta)] text-white'
                        : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                    }`}
                  >
                    {frac}x
                  </button>
                ))}
              </div>
            </div>

            <div className="mt-3 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3 space-y-1">
              <div className="flex items-center justify-between font-mono text-xs">
                <span className="text-[var(--text-muted)]">{copy.kellyEvLabel}</span>
                <span
                  className={`font-bold ${
                    kelly.isPositiveEv ? 'text-emerald-700' : 'text-rose-700'
                  }`}
                >
                  {kelly.evPct > 0 ? '+' : ''}
                  <span translate="no" className="notranslate">{kelly.evPct.toFixed(2)}</span>%
                </span>
              </div>
              <div className="flex items-center justify-between font-mono text-xs">
                <span className="text-[var(--text-muted)]">{copy.kellyStakeLabel}</span>
                <span className="font-bold text-[var(--text-primary)]">
                  <span translate="no" className="notranslate">{kelly.isPositiveEv
                    ? `${kelly.recommendedStake.toFixed(2)} (${kelly.fractionPct.toFixed(2)}%)`
                    : copy.kellyNoBet}</span>
                </span>
              </div>
            </div>
          </div>

          <Link
            href={`/${locale}/tools`}
            className="mt-3 inline-flex items-center justify-end text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {copy.kellyToolsCta}
          </Link>
        </div>
      </div>
    </section>
  );
}
