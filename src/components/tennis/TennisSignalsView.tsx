'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import { ArrowUpDown, CalendarClock, Lock, ShieldCheck, SlidersHorizontal } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { formatKickoffWib } from '@/lib/ledger/formatKickoffWib';
import { formatOdds } from '@/lib/odds/formatOdds';
import {
  formatTennisEvPct,
  type TennisKpi,
  type TennisPick,
  type TennisRatingsSummary,
} from '@/lib/tennis/tennisQueries';
import { useEditorial } from '../editorial/EditorialContext';
import { TennisSealDrawer } from './TennisSealDrawer';

type TourFilter = 'ALL' | 'ATP' | 'WTA';
type EloFilter = 'ALL' | 'ACTIVE' | 'WARMING_UP';

export function TennisSignalsView({
  locale,
  dict,
  picks,
  overall,
  ratingsSummary,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  picks: TennisPick[];
  overall: TennisKpi;
  ratingsSummary: TennisRatingsSummary;
}) {
  const { oddsFormat } = useEditorial();
  const [tour, setTour] = useState<TourFilter>('ALL');
  const [eloFilter, setEloFilter] = useState<EloFilter>('ALL');
  const [sortBy, setSortBy] = useState<'START' | 'EV'>('START');
  const [activePick, setActivePick] = useState<TennisPick | null>(null);

  const t = dict.tennis;

  const filtered = useMemo(() => {
    const out = picks.filter((p) => {
      if (tour !== 'ALL' && p.tour !== tour) return false;
      if (eloFilter !== 'ALL' && p.elo_status !== eloFilter) return false;
      return true;
    });
    return [...out].sort((a, b) =>
      sortBy === 'EV'
        ? Number(b.ev_pct) - Number(a.ev_pct)
        : Date.parse(a.starts_at) - Date.parse(b.starts_at) || Number(b.ev_pct) - Number(a.ev_pct)
    );
  }, [picks, tour, eloFilter, sortBy]);

  const atpCount = useMemo(() => picks.filter((p) => p.tour === 'ATP').length, [picks]);
  const wtaCount = useMemo(() => picks.filter((p) => p.tour === 'WTA').length, [picks]);
  const activeEloCount = useMemo(() => picks.filter((p) => p.elo_status === 'ACTIVE').length, [picks]);
  const warmingUpCount = useMemo(() => picks.filter((p) => p.elo_status === 'WARMING_UP').length, [picks]);

  return (
    <div className="space-y-6">
      {/* Isolated Sport Switcher & Status Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          className="inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs"
          aria-label="Sport switcher"
        >
          <Link
            href={`/${locale}/picks`}
            className="rounded-full px-3.5 py-1.5 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
          >
            {t.switchFootball}
          </Link>
          <Link
            href={`/${locale}/tennis`}
            className="inline-flex items-center gap-1.5 rounded-full bg-[var(--bg-surface)] px-3.5 py-1.5 font-semibold text-[var(--accent-terracotta)] shadow-sm"
          >
            <span>{t.switchTennis}</span>
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-2 font-quant text-[11px] text-[var(--text-secondary)]">
          <span className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1">
            {t.organicPoolLabel}: <strong className="text-[var(--text-primary)]">{ratingsSummary.totalPlayers}</strong>{' '}
            ({ratingsSummary.activePlayers} ACTIVE · {ratingsSummary.warmingUpPlayers} WARMING_UP)
          </span>
          <span className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1">
            {t.kpiRecord}:{' '}
            <strong className="text-[var(--text-primary)]">{overall.total_settled_bets}</strong> /{' '}
            <strong className="text-[var(--accent-terracotta)]">{picks.length}</strong>
          </span>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="bento-card flex flex-col gap-3 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          {([
            ['ALL', `${t.tabAllTours} (${picks.length})`],
            ['ATP', `${t.tabAtp} (${atpCount})`],
            ['WTA', `${t.tabWta} (${wtaCount})`],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTour(key)}
              className={`rounded-full px-3.5 py-1.5 font-quant text-xs font-semibold transition-colors ${
                tour === key
                  ? 'bg-[var(--accent-terracotta)] text-white'
                  : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative flex items-center">
            <SlidersHorizontal className="pointer-events-none absolute left-2.5 h-3 w-3 text-[var(--text-secondary)]" />
            <select
              aria-label="Filter Elo status"
              value={eloFilter}
              onChange={(e) => setEloFilter(e.target.value as EloFilter)}
              className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] py-1.5 pl-7 pr-3 font-quant text-[11px] text-[var(--text-primary)] outline-none"
            >
              <option value="ALL">{t.filterAllElo}</option>
              <option value="ACTIVE">{t.filterActiveElo} ({activeEloCount})</option>
              <option value="WARMING_UP">{t.filterWarmingUp} ({warmingUpCount})</option>
            </select>
          </div>

          <button
            type="button"
            onClick={() => setSortBy((s) => (s === 'START' ? 'EV' : 'START'))}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1.5 font-quant text-[11px] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
          >
            <ArrowUpDown className="h-3 w-3 text-[var(--accent-terracotta)]" />
            {sortBy === 'START' ? t.sortKickoff : t.sortEv}
          </button>
        </div>
      </div>

      {/* Active Signals Table (Desktop) + Mobile Cards OR Honest Off-Season State */}
      {!filtered.length ? (
        <section
          data-testid="tennis-offseason-empty"
          className="bento-card space-y-5 p-6 sm:p-8"
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="max-w-2xl space-y-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3 py-1 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--accent-terracotta)]">
                <CalendarClock className="h-3.5 w-3.5" />
                {t.betaBadge}
              </span>
              <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">
                {t.offSeasonTitle}
              </h2>
              <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
                {picks.length > 0 ? t.filteredEmptyDesc : t.offSeasonDesc}
              </p>
            </div>

            <Link
              href={`/${locale}/tennis/ledger`}
              className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-terracotta)] px-4 py-2 font-quant text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {t.viewLedger} →
            </Link>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                Pricing & Guardrails
              </p>
              <p className="font-quant mt-1 text-xs font-semibold text-[var(--text-primary)]">
                Pinnacle 2-Way Power De-Vig · 2.5%–12.0% EV · 1.45–3.50 Odds
              </p>
            </div>
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                Cold-Start Elo Policy
              </p>
              <p className="font-quant mt-1 text-xs font-semibold text-[var(--text-primary)]">
                WARMING_UP (&lt; 5 matches) → ACTIVE (≥ 5 matches, |Δp| ≤ 0.12)
              </p>
            </div>
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                Australian Swing Target
              </p>
              <p className="font-quant mt-1 text-xs font-semibold text-[var(--text-primary)]">
                January 2027 · ATP &amp; WTA Singles · ONE_SET_COMPLETED
              </p>
            </div>
          </div>
        </section>
      ) : (
        <div className="bento-card overflow-hidden">
          {/* Desktop Table */}
          <div className="hidden overflow-x-auto md:block">
            <table className="w-full text-left text-xs" aria-label={t.title}>
              <thead className="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
                <tr>
                  <th className="px-4 py-3">{t.colMatch}</th>
                  <th className="px-3 py-3">{t.colTour}</th>
                  <th className="px-3 py-3 text-right">{t.colSharpFair}</th>
                  <th className="px-3 py-3 text-right">{t.colBestSoft}</th>
                  <th className="px-3 py-3 text-right">{t.colEv}</th>
                  <th className="px-3 py-3 text-center">{t.colElo}</th>
                  <th className="px-4 py-3 text-right">{t.colSeal}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-hairline)]">
                {filtered.map((p) => {
                  const isWarming = p.elo_status === 'WARMING_UP';
                  return (
                    <tr key={p.pick_id} className="transition-colors hover:bg-[var(--bg-subtle)]">
                      <td className="px-4 py-3.5">
                        <p className="font-display text-sm font-bold text-[var(--text-primary)]">
                          <span translate="no" className="notranslate">{p.player_a}</span> <span className="font-normal text-[var(--text-tertiary)]">vs</span> <span translate="no" className="notranslate">{p.player_b}</span>
                        </p>
                        <p className="font-quant mt-0.5 text-[11px] text-[var(--text-secondary)]">
                          <span className="font-semibold text-[var(--accent-terracotta)]">{p.selection}</span>
                          {' · '}
                          <time dateTime={p.starts_at}>{formatKickoffWib(p.starts_at)}</time>
                        </p>
                      </td>
                      <td className="px-3 py-3.5 font-quant text-[11px] text-[var(--text-secondary)]">
                        <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-semibold text-[var(--text-primary)]">
                          {p.tour}
                        </span>{' '}
                        {p.surface} · Bo{p.best_of}
                        <div className="mt-0.5 truncate max-w-[180px] text-[10px] text-[var(--text-tertiary)]">
                          {p.tournament_name}
                        </div>
                      </td>
                      <td className="px-3 py-3.5 text-right font-quant">
                        <span className="font-semibold text-[var(--text-primary)]">
                          <span translate="no" className="notranslate">{formatOdds(p.sharp_fair_odds, oddsFormat)}</span>
                        </span>
                        <div className="text-[10px] uppercase text-[var(--text-tertiary)]">{p.sharp_book}</div>
                      </td>
                      <td className="px-3 py-3.5 text-right font-quant">
                        <span className="font-bold text-[var(--accent-terracotta)]">
                          <span translate="no" className="notranslate">{formatOdds(p.soft_odds, oddsFormat)}</span>
                        </span>
                        <div className="text-[10px] uppercase text-[var(--text-secondary)]"><span translate="no" className="notranslate">{p.soft_book}</span></div>
                      </td>
                      <td className="px-3 py-3.5 text-right">
                        <span className="inline-flex rounded-full bg-[var(--quant-positive-soft)] px-2.5 py-1 font-quant text-xs font-semibold text-[var(--quant-positive)]">
                          <span translate="no" className="notranslate">{formatTennisEvPct(p.ev_pct, 1)}</span>
                        </span>
                      </td>
                      <td className="px-3 py-3.5 text-center">
                        <span
                          title={isWarming ? t.eloWarmingNote : t.eloActiveNote}
                          className={`inline-flex rounded-full px-2 py-0.5 font-quant text-[10px] font-bold uppercase ${
                            isWarming
                              ? 'border border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--quant-warning)]'
                              : 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]'
                          }`}
                        >
                          {isWarming ? t.eloWarmingBadge : t.eloActiveBadge}
                        </span>
                        <div className="font-quant mt-0.5 text-[10px] text-[var(--text-tertiary)]">
                          <span translate="no" className="notranslate">{(Number(p.elo_prob) * 100).toFixed(1)}</span>% Elo
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <button
                          type="button"
                          onClick={() => setActivePick(p)}
                          aria-haspopup="dialog"
                          className="inline-flex items-center gap-1 rounded border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 py-1 font-quant text-[10px] text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
                        >
                          <Lock className="h-3 w-3 text-[var(--accent-terracotta)]" />
                          <span translate="no" className="notranslate">{p.seal_hash.slice(0, 8)}</span>
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile Cards */}
          <ul className="divide-y divide-[var(--border-hairline)] md:hidden" aria-label={t.title}>
            {filtered.map((p) => {
              const isWarming = p.elo_status === 'WARMING_UP';
              return (
                <li key={p.pick_id} className="space-y-2.5 p-4">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-quant text-[10px] font-semibold text-[var(--text-primary)]">
                        {p.tour}
                      </span>{' '}
                      <span className="font-quant text-[11px] text-[var(--text-secondary)]">
                        {p.surface} · Bo{p.best_of}
                      </span>
                    </div>
                    <span
                      className={`rounded-full px-2 py-0.5 font-quant text-[10px] font-bold uppercase ${
                        isWarming
                          ? 'border border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--quant-warning)]'
                          : 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]'
                      }`}
                    >
                      {isWarming ? t.eloWarmingBadge : t.eloActiveBadge}
                    </span>
                  </div>
                  <p className="font-display text-sm font-bold text-[var(--text-primary)]">
                    <span translate="no" className="notranslate">{p.player_a}</span> <span className="font-normal text-[var(--text-tertiary)]">vs</span> <span translate="no" className="notranslate">{p.player_b}</span>
                  </p>
                  <p className="font-quant text-xs text-[var(--text-secondary)]">
                    <strong className="text-[var(--accent-terracotta)]">{p.selection}</strong> ·{' '}
                    <time dateTime={p.starts_at}>{formatKickoffWib(p.starts_at)}</time>
                  </p>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] pt-2 font-quant text-xs">
                    <span>
                      <span translate="no" className="notranslate">{formatOdds(p.soft_odds, oddsFormat)}</span> (<span translate="no" className="notranslate">{p.soft_book}</span>) ·{' '}
                      <strong className="text-[var(--quant-positive)]"><span translate="no" className="notranslate">{formatTennisEvPct(p.ev_pct, 1)}</span></strong>
                    </span>
                    <button
                      type="button"
                      onClick={() => setActivePick(p)}
                      aria-haspopup="dialog"
                      className="inline-flex items-center gap-1 rounded border border-[var(--border-hairline)] px-2 py-1 text-[10px] text-[var(--text-primary)]"
                    >
                      <Lock className="h-3 w-3 text-[var(--accent-terracotta)]" />
                      <span translate="no" className="notranslate">{p.seal_hash.slice(0, 8)}</span>
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <TennisSealDrawer pick={activePick} dict={dict} onClose={() => setActivePick(null)} />
    </div>
  );
}
