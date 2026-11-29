'use client';

import { useMemo, useState } from 'react';
import { Flame, Layers, ShieldCheck, Sparkles, ArrowUpRight } from 'lucide-react';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';
import { desk, formatLine, marketName, number, wib } from './ForwardLayout';
import { PrematchClock } from './PrematchClock';
import { SealBadge } from './SealBadge';

type TierTab = 'HIGH_CONFIDENCE' | 'ALL';
type MarketFilter = 'ALL' | 'ML' | 'AH' | 'OU' | 'BTTS';
type GroupFilter = 'ALL' | 'HIGH_DISPARITY' | 'POPULAR';

export function UpcomingPicksBoard({
  initialPicks,
  initialTier = 'HIGH_CONFIDENCE',
}: {
  initialPicks: LedgerPick[];
  initialTier?: TierTab;
}) {
  const [tierTab, setTierTab] = useState<TierTab>(initialTier);
  const [marketFilter, setMarketFilter] = useState<MarketFilter>('ALL');
  const [groupFilter, setGroupFilter] = useState<GroupFilter>('ALL');

  const highConfCount = useMemo(
    () => initialPicks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length,
    [initialPicks]
  );
  const standardCount = useMemo(
    () => initialPicks.filter((p) => p.confidence_tier === 'STANDARD_VALUE').length,
    [initialPicks]
  );

  const filtered = useMemo(() => {
    return initialPicks.filter((p) => {
      if (tierTab === 'HIGH_CONFIDENCE' && p.confidence_tier !== 'HIGH_CONFIDENCE') return false;
      if (marketFilter !== 'ALL' && p.market !== marketFilter) return false;
      if (groupFilter !== 'ALL' && p.league_group !== groupFilter) return false;
      return true;
    });
  }, [initialPicks, tierTab, marketFilter, groupFilter]);

  const avgEv = useMemo(() => {
    if (!filtered.length) return null;
    return filtered.reduce((acc, p) => acc + Number(p.ev_pct), 0) / filtered.length;
  }, [filtered]);

  return (
    <div>
      {/* Guardrails & Summary Ribbon */}
      <div className="mb-6 grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-[#1A2330] bg-[#0B1017] p-4">
          <p
            className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            Active 7-Day Signals
          </p>
          <div className="mt-1.5 flex items-baseline gap-2.5">
            <span
              className="text-2xl font-semibold text-white"
              style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
            >
              {highConfCount}
            </span>
            <span className="text-xs text-amber-300">High Confidence</span>
            <span className="text-xs text-[#64748B]">· {standardCount} Standard +EV</span>
          </div>
        </div>

        <div className="rounded-xl border border-[#1A2330] bg-[#0B1017] p-4">
          <p
            className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            Filtered Mean Edge (EV)
          </p>
          <div className="mt-1.5 flex items-baseline gap-2">
            <span
              className="text-2xl font-semibold text-emerald-400"
              style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
            >
              {avgEv !== null ? `+${avgEv.toFixed(2)}%` : '—'}
            </span>
            <span className="text-xs text-[#64748B]">FeedOutlierGuard ≤ +15.0%</span>
          </div>
        </div>

        <div className="rounded-xl border border-[#1A2330] bg-[#0B1017] p-4">
          <p
            className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            Execution Discipline
          </p>
          <p
            className="mt-1.5 text-xs leading-relaxed text-[#CBD5E1]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            Odds 1.50–4.50 · 1.00 U Flat · Dynamic 1 Line / Market
          </p>
        </div>
      </div>

      {/* Primary Tier Tabs + Interactive Filters */}
      <div className="mb-7 flex flex-col gap-4 rounded-xl border border-[#1A2330] bg-[#0B1017] p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setTierTab('HIGH_CONFIDENCE')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-medium transition-all ${
              tierTab === 'HIGH_CONFIDENCE'
                ? 'bg-amber-400/15 text-amber-200 ring-1 ring-amber-400/45 shadow-[0_0_20px_rgba(251,191,36,0.12)]'
                : 'bg-[#111824] text-[#94A3B8] hover:text-white'
            }`}
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            <Flame className="h-3.5 w-3.5 text-amber-400" />
            High Confidence
            <span className="rounded-full bg-black/40 px-2 py-0.5 text-[10px]">{highConfCount}</span>
          </button>

          <button
            type="button"
            onClick={() => setTierTab('ALL')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-medium transition-all ${
              tierTab === 'ALL'
                ? 'bg-emerald-500/15 text-emerald-200 ring-1 ring-emerald-500/45'
                : 'bg-[#111824] text-[#94A3B8] hover:text-white'
            }`}
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
            All +EV Picks
            <span className="rounded-full bg-black/40 px-2 py-0.5 text-[10px]">{initialPicks.length}</span>
          </button>
        </div>

        <div
          className="flex flex-wrap items-center gap-2 text-xs"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          <div className="flex flex-wrap items-center gap-1 rounded-lg border border-[#1A2330] bg-[#070A10] p-1">
            {(
              [
                ['ALL', 'All Markets'],
                ['ML', 'ML'],
                ['AH', 'AH'],
                ['OU', 'Asian O/U'],
              ] as [MarketFilter, string][]
            ).map(([val, label]) => (
              <button
                key={val}
                type="button"
                onClick={() => setMarketFilter(val)}
                className={`rounded-md px-2.5 py-1 text-[11px] transition-colors ${
                  marketFilter === val
                    ? 'bg-[#182231] text-white'
                    : 'text-[#64748B] hover:text-[#CBD5E1]'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-[#1A2330] bg-[#070A10] p-1">
            {(
              [
                ['ALL', '10 Leagues'],
                ['HIGH_DISPARITY', 'High-Disparity (6)'],
                ['POPULAR', 'Popular (4)'],
              ] as [GroupFilter, string][]
            ).map(([val, label]) => (
              <button
                key={val}
                type="button"
                onClick={() => setGroupFilter(val)}
                className={`rounded-md px-2.5 py-1 text-[11px] transition-colors ${
                  groupFilter === val
                    ? 'bg-[#182231] text-sky-300'
                    : 'text-[#64748B] hover:text-[#CBD5E1]'
                }`}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Empty State */}
      {filtered.length === 0 ? (
        <div className={`${desk} py-12 text-center`}>
          <Layers className="mx-auto h-8 w-8 text-[#475569]" />
          <p className="mt-3 text-base font-medium text-white">
            No sealed prematch picks match these filters right now.
          </p>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-[#8B9BB0]">
            SALMO only publishes picks verified against Pinnacle/Sharp benchmarks with decimal odds in
            [1.50, 4.50] and EV capped at +15.0%. BTTS remains quarantined in RESEARCH_ONLY mode.
          </p>
        </div>
      ) : (
        <section className="grid gap-4 md:grid-cols-2" aria-label="Upcoming prematch +EV picks">
          {filtered.map((pick) => {
            const isHC = pick.confidence_tier === 'HIGH_CONFIDENCE';
            const lineLabel = formatLine(pick.market, pick.line);
            return (
              <article
                key={pick.pick_id}
                className={`${desk} group relative transition-all hover:border-[#2B3B52] ${
                  isHC ? 'ring-1 ring-amber-400/15' : ''
                }`}
              >
                <PrematchClock kickoff={pick.kickoff_utc}>
                  {/* League + Tier Badges */}
                  <div
                    className="flex flex-wrap items-center justify-between gap-2 text-[11px]"
                    style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                  >
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-[#16202E] px-2 py-0.5 font-semibold text-sky-300">
                        {pick.league_code}
                      </span>
                      <span className="text-[#94A3B8]">{pick.league_name}</span>
                      <span className="hidden rounded border border-[#243244] px-1.5 py-0.5 text-[10px] text-[#64748B] sm:inline">
                        {pick.league_group === 'HIGH_DISPARITY' ? 'HIGH-DISPARITY' : 'POPULAR'}
                      </span>
                    </div>

                    {isHC ? (
                      <span className="inline-flex items-center gap-1 rounded-full border border-amber-400/40 bg-amber-400/10 px-2.5 py-0.5 text-[10px] font-semibold text-amber-300">
                        <Flame className="h-3 w-3" />
                        HIGH CONFIDENCE
                      </span>
                    ) : (
                      <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] font-medium text-emerald-300">
                        STANDARD +EV
                      </span>
                    )}
                  </div>

                  {/* Matchup */}
                  <h2
                    className="mt-3 text-2xl font-semibold tracking-tight text-white"
                    style={{ fontFamily: 'var(--font-salmo-serif), Georgia, serif' }}
                  >
                    {pick.home_team}{' '}
                    <span className="font-sans text-base font-normal text-[#64748B]">vs</span>{' '}
                    {pick.away_team}
                  </h2>
                  <p
                    className="mt-1 text-xs text-[#8B9BB0]"
                    title={`UTC: ${pick.kickoff_utc}`}
                    style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                  >
                    Kickoff: {wib(pick.kickoff_utc)}
                  </p>

                  {/* Selection & Edge Box */}
                  <div className="mt-4 rounded-lg border border-[#1E293B] bg-[#080C12] p-3.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span
                          className="text-[10px] uppercase tracking-widest text-[#64748B]"
                          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                        >
                          {marketName(pick.market)}
                        </span>
                        <p
                          className="mt-0.5 text-lg font-semibold text-white"
                          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                        >
                          {pick.selection} {lineLabel}
                        </p>
                      </div>

                      <div className="text-right">
                        <span
                          className="inline-flex items-center gap-1 rounded-md border border-emerald-500/35 bg-emerald-500/15 px-3 py-1 text-sm font-bold text-emerald-300"
                          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                        >
                          <ArrowUpRight className="h-4 w-4" />+{number(pick.ev_pct)}% EV
                        </span>
                      </div>
                    </div>

                    <div
                      className="mt-3 grid grid-cols-3 gap-2 border-t border-[#161F2C] pt-3 text-xs"
                      style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                    >
                      <div>
                        <p className="text-[10px] uppercase text-[#64748B]">Best Soft</p>
                        <p className="mt-0.5 font-semibold text-white">{number(pick.best_odds)}</p>
                        <p className="text-[10px] uppercase text-emerald-400/90">{pick.best_bookmaker}</p>
                      </div>
                      <div>
                        <p className="text-[10px] uppercase text-[#64748B]">Sharp Fair</p>
                        <p className="mt-0.5 font-semibold text-sky-300">{number(pick.sharp_fair_odds)}</p>
                        <p className="text-[10px] uppercase text-[#64748B]">{pick.sharp_source}</p>
                      </div>
                      <div className="text-right">
                        <p className="text-[10px] uppercase text-[#64748B]">Flat Stake</p>
                        <p className="mt-0.5 font-semibold text-white">1.00 U</p>
                        <p className="inline-flex items-center justify-end gap-1 text-[10px] text-[#64748B]">
                          <ShieldCheck className="h-3 w-3 text-emerald-500" />
                          {pick.regime.replace('_', ' ')}
                        </p>
                      </div>
                    </div>
                  </div>

                  {/* Cryptographic Seal Footer */}
                  <div className="mt-4 flex items-center justify-between pt-1">
                    <SealBadge pick={pick} />
                    <span
                      className="text-[10px] text-[#475569]"
                      style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                    >
                      {pick.strategy_tag}
                    </span>
                  </div>
                </PrematchClock>
              </article>
            );
          })}
        </section>
      )}
    </div>
  );
}
