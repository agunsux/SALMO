'use client';

import { formatKickoffWib } from '@/lib/ledger/formatKickoffWib';

import { formatMarketLabel, formatMarketSide } from '@/lib/markets/marketLabels';
import { useMemo, useState } from 'react';
import { ArrowUpDown, Flame, Layers, ShieldAlert, Sparkles } from 'lucide-react';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';
import { getLatestPickWaveIds, isLatestWavePick } from '@/lib/ledger/latestPickWave';
import { isPocketPilotWatchlist } from '@/lib/archive/edgePolicyConfig';
import { PrematchClock } from './PrematchClock';
import { SealBadge } from './SealBadge';
import { desk, formatLine, number } from './ForwardLayout';

type TierTab = 'HIGH_CONFIDENCE' | 'ALL';
type MarketFilter = 'ALL' | 'ML' | 'AH' | 'OU' | 'BTTS';
type GroupFilter = 'ALL' | 'HIGH_DISPARITY' | 'POPULAR';
type SortMode = 'KICKOFF' | 'EV_DESC';

export function UpcomingPicksBoard({ initialPicks }: { initialPicks: LedgerPick[] | null }) {
  const [tierTab, setTierTab] = useState<TierTab>('HIGH_CONFIDENCE');
  const [market, setMarket] = useState<MarketFilter>('ALL');
  const [group, setGroup] = useState<GroupFilter>('ALL');
  const [sortBy, setSortBy] = useState<SortMode>('KICKOFF');

  const safePicks = initialPicks ?? [];

  const latestWaveIds = useMemo(
    () => getLatestPickWaveIds(safePicks),
    [safePicks]
  );

  const hcCount = useMemo(
    () => safePicks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length,
    [safePicks]
  );

  const filtered = useMemo(() => {
    const list = safePicks.filter((p) => {
      if (tierTab === 'HIGH_CONFIDENCE' && p.confidence_tier !== 'HIGH_CONFIDENCE') return false;
      if (market !== 'ALL' && p.market !== market) return false;
      if (group !== 'ALL' && p.league_group !== group) return false;
      return true;
    });
    return [...list].sort((a, b) => {
      if (sortBy === 'EV_DESC') return Number(b.ev_pct) - Number(a.ev_pct);
      return Date.parse(a.kickoff_utc) - Date.parse(b.kickoff_utc) || Number(b.ev_pct) - Number(a.ev_pct);
    });
  }, [safePicks, tierTab, market, group, sortBy]);

  const avgEv = useMemo(() => {
    if (!filtered.length) return null;
    return filtered.reduce((acc, p) => acc + Number(p.ev_pct), 0) / filtered.length;
  }, [filtered]);

  const uniqueMatches = useMemo(
    () => new Set(filtered.map((p) => p.fixture_key)).size,
    [filtered]
  );

  if (initialPicks === null) {
    return (
      <div className={`${desk} flex items-center gap-3 text-sm text-rose-300`}>
        <ShieldAlert className="h-5 w-5 text-rose-400" />
        <span>The public prematch ledger is temporarily unavailable. Check Supabase connectivity.</span>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Telemetry Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className={desk}>
          <p
            className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            HIGH CONFIDENCE SIGNALS
          </p>
          <p
            className="mt-2 text-3xl font-semibold text-amber-300 font-tabular"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            {hcCount}
          </p>
          <p className="mt-1 text-xs text-[#6E7D91]">
            {safePicks.length} total +EV published · {uniqueMatches} fixtures shown
          </p>
        </div>

        <div className={desk}>
          <p
            className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            MEAN EXPECTED EDGE (EV)
          </p>
          <p
            className="mt-2 text-3xl font-semibold text-emerald-400 font-tabular"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            <span translate="no" className="notranslate">{avgEv === null ? '—' : `+${avgEv.toFixed(2)}%`}</span>
          </p>
          <p className="mt-1 text-xs text-[#6E7D91]">FeedOutlierGuard cap ≤ +15.0% EV</p>
        </div>

        <div className={desk}>
          <p
            className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            EXECUTION ODDS BAND
          </p>
          <p
            className="mt-2 text-3xl font-semibold text-white font-tabular"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            1.50 – 4.50
          </p>
          <p className="mt-1 text-xs text-[#6E7D91]">Zero &lt;1.50 hit-rate padding · 1.00 U flat</p>
        </div>

        <div className={desk}>
          <p
            className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            SHARP BENCHMARK ANCHOR
          </p>
          <p
            className="mt-2 text-3xl font-semibold text-sky-300 font-tabular"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            Pinnacle
          </p>
          <p className="mt-1 text-xs text-[#6E7D91]">vs. 22Bet · Unibet · Bet365 · Betano · Betway</p>
        </div>
      </div>

      {/* Interactive Controls Bar */}
      <div className={`${desk} flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between`}>
        {/* Primary Tier Toggle */}
        <div
          className="flex flex-wrap items-center gap-2"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          <button
            type="button"
            onClick={() => setTierTab('HIGH_CONFIDENCE')}
            className={`inline-flex items-center gap-2 rounded-md border px-3.5 py-2 text-xs font-medium transition-all ${
              tierTab === 'HIGH_CONFIDENCE'
                ? 'border-amber-400/50 bg-amber-400/10 text-amber-200 shadow-[0_0_20px_rgba(245,158,11,0.12)]'
                : 'border-[#303339] bg-[#141517] text-[#8B9BB0] hover:border-[#334155] hover:text-white'
            }`}
          >
            <Flame className="h-3.5 w-3.5 text-amber-400" />
            <span>HIGH CONFIDENCE</span>
            <span className="rounded bg-black/40 px-1.5 py-0.5 text-[10px]">{hcCount}</span>
          </button>

          <button
            type="button"
            onClick={() => setTierTab('ALL')}
            className={`inline-flex items-center gap-2 rounded-md border px-3.5 py-2 text-xs font-medium transition-all ${
              tierTab === 'ALL'
                ? 'border-emerald-400/50 bg-emerald-400/10 text-emerald-200'
                : 'border-[#303339] bg-[#141517] text-[#8B9BB0] hover:border-[#334155] hover:text-white'
            }`}
          >
            <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
            <span>ALL +EV PICKS</span>
            <span className="rounded bg-black/40 px-1.5 py-0.5 text-[10px]">{safePicks.length}</span>
          </button>
        </div>

        {/* Market, League Group & Sort Pills */}
        <div
          className="flex flex-wrap items-center gap-2 text-xs"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          <div className="flex flex-wrap items-center gap-2 rounded-md border border-[#303339] bg-[#141517] p-1">
            {(['ALL', 'ML', 'AH', 'OU', 'BTTS'] as MarketFilter[]).map((m) => (
              <button
                key={m}
                type="button"
                onClick={() => setMarket(m)}
                className={`whitespace-nowrap rounded px-2.5 py-1 text-[11px] transition-colors ${
                  market === m ? 'bg-[#24272B] text-white' : 'text-[#8B9BB0] hover:text-white'
                }`}
              >
                {m === 'ALL' ? 'All markets' : formatMarketLabel(m)}
              </button>
            ))}
          </div>

          <select
            aria-label="Filter by League Group"
            value={group}
            onChange={(e) => setGroup(e.target.value as GroupFilter)}
            className="rounded-md border border-[#303339] bg-[#141517] px-3 py-1.5 text-[11px] text-[#CBD5E1] outline-none focus:border-sky-400"
          >
            <option value="ALL">ALL 10 LEAGUES</option>
            <option value="HIGH_DISPARITY">GROUP A · HIGH-DISPARITY (≥+3.0%)</option>
            <option value="POPULAR">GROUP B · POPULAR MAJOR (≥+3.5%)</option>
          </select>

          <button
            type="button"
            onClick={() => setSortBy(sortBy === 'KICKOFF' ? 'EV_DESC' : 'KICKOFF')}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#303339] bg-[#141517] px-3 py-1.5 text-[11px] text-[#CBD5E1] hover:border-[#334155] hover:text-white"
          >
            <ArrowUpDown className="h-3 w-3 text-sky-400" />
            {sortBy === 'KICKOFF' ? 'SORT: KICKOFF' : 'SORT: HIGHEST EV'}
          </button>
        </div>
      </div>

      {/* Picks Grid */}
      {!filtered.length ? (
        <div className={`${desk} py-12 text-center`}>
          <Layers className="mx-auto h-7 w-7 text-[#475569]" />
          <p className="mt-3 text-sm font-medium text-[#CBD5E1]">
            No published prematch picks match the active filters.
          </p>
          <p className="mt-1 text-xs text-[#64748B]">
            Only picks passing sharp benchmark verification, 1.50–4.50 odds floor, and EV gates are published.
          </p>
        </div>
      ) : (
        <section className="grid gap-4 md:grid-cols-2" aria-label="Upcoming prematch picks">
          {filtered.map((pick) => {
            const isHc = pick.confidence_tier === 'HIGH_CONFIDENCE';
            const isLatest = isLatestWavePick(pick.pick_id, latestWaveIds);
            const lineTxt = formatLine(pick.market, pick.line);
            const fairProbPct = (Number(pick.sharp_fair_prob) * 100).toFixed(1);
            return (
              <article
                key={pick.pick_id}
                data-latest-wave={isLatest ? 'true' : 'false'}
                className={`${desk} relative overflow-hidden transition-all duration-200 ${
                  isLatest
                    ? 'border-emerald-500/45 bg-emerald-500/[0.04] ring-1 ring-emerald-500/30 hover:border-emerald-400/60'
                    : 'hover:border-[#303339]'
                }`}
              >
                <div
                  className={`absolute inset-x-0 top-0 h-[2px] ${
                    isLatest
                      ? 'bg-gradient-to-r from-emerald-400 via-teal-400 to-emerald-500'
                      : isHc
                      ? 'bg-gradient-to-r from-amber-400 via-emerald-400 to-sky-400'
                      : 'bg-gradient-to-r from-sky-500/60 to-emerald-500/40'
                  }`}
                />

                <PrematchClock kickoff={pick.kickoff_utc}>
                  <div>
                    {/* League & Confidence Badges */}
                    <div
                      className="flex flex-wrap items-center justify-between gap-2 text-[11px]"
                      style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                    >
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="rounded bg-[#24272B] px-2 py-0.5 font-semibold text-sky-300">
                          <span translate="no" className="notranslate">{pick.league_code}</span>
                        </span>
                        <span className="text-[#94A3B8]"><span translate="no" className="notranslate">{pick.league_name}</span></span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        {isLatest && (
                          <span
                            data-badge="latest-pick-wave"
                            className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border border-emerald-500/45 bg-emerald-500/15 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-300"
                          >
                            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" aria-hidden="true" />
                            Latest Pick
                          </span>
                        )}
                        {isPocketPilotWatchlist(pick.league_code, pick.market) && (
                          <span
                            data-badge="pilot-track-record"
                            className="rounded-full border border-amber-400/50 bg-amber-500/15 px-2.5 py-0.5 text-[10px] font-semibold tracking-wider text-amber-200"
                          >
                            PILOT · BUILDING TRACK RECORD
                          </span>
                        )}
                        <span
                          className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold tracking-wider ${
                            isHc
                              ? 'border-amber-400/40 bg-amber-400/10 text-amber-300'
                              : 'border-sky-400/30 bg-sky-400/10 text-sky-300'
                          }`}
                        >
                          {isHc ? 'HIGH CONFIDENCE' : 'STANDARD VALUE'}
                        </span>
                      </div>
                    </div>

                    {/* Fixture Heading */}
                    <h2
                      className="mt-3 text-xl font-semibold tracking-tight text-white"
                      style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
                    >
                      <span translate="no" className="notranslate">{pick.home_team}</span>{' '}
                      <span className="text-sm font-normal text-[#64748B]">vs</span>{' '}
                      <span translate="no" className="notranslate">{pick.away_team}</span>
                    </h2>
                    <p
                      className="mt-1 text-xs text-[#8B9BB0]"
                      style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                    >
                      <time dateTime={pick.kickoff_utc}>{formatKickoffWib(pick.kickoff_utc)}</time>
                      {' · '}{pick.league_group === 'POPULAR' ? 'Popular Major' : 'High-Disparity'}
                    </p>

                    {/* Pricing Telemetry Box */}
                    <div
                      className="mt-4 grid grid-cols-2 gap-3 rounded-md border border-[#24272B] bg-[#141517] p-3.5 sm:grid-cols-4"
                      style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                    >
                      <div className="col-span-2 sm:col-span-1">
                        <p className="text-[10px] uppercase tracking-wider text-[#64748B]">
                          {formatMarketLabel(pick.market)}
                        </p>
                        <p className="mt-1 text-sm font-semibold text-white">
                          {formatMarketSide(pick.selection)} {lineTxt}
                        </p>
                      </div>

                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-[#64748B]">
                          BEST SOFT
                        </p>
                        <p className="mt-1 text-sm font-semibold text-white font-tabular">
                          <span translate="no" className="notranslate">{number(pick.best_odds)}</span>
                        </p>
                        <p className="text-[10px] uppercase text-sky-400"><span translate="no" className="notranslate">{pick.best_bookmaker}</span></p>
                      </div>

                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-[#64748B]">
                          SHARP FAIR
                        </p>
                        <p className="mt-1 text-sm font-semibold text-[#CBD5E1] font-tabular">
                          <span translate="no" className="notranslate">{number(pick.sharp_fair_odds)}</span>
                        </p>
                        <p className="text-[10px] text-[#64748B]">
                          <span translate="no" className="notranslate">{fairProbPct}</span>% · {pick.sharp_source}
                        </p>
                      </div>

                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-[#64748B]">
                          EDGE / STAKE
                        </p>
                        <p className="mt-1 text-sm font-semibold text-emerald-400 font-tabular">
                          +<span translate="no" className="notranslate">{number(pick.ev_pct)}</span>% EV
                        </p>
                        <p className="text-[10px] text-[#94A3B8]">1.00 U Flat</p>
                      </div>
                    </div>
                  </div>

                  {/* Seal Footer */}
                  <div className="mt-4 flex items-center justify-between border-t border-[#24272B] pt-3">
                    <SealBadge pick={pick} />
                    <span
                      className="text-[10px] uppercase tracking-wider text-[#64748B]"
                      style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                    >
                      {pick.strategy_tag.replaceAll('_', ' ')}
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
