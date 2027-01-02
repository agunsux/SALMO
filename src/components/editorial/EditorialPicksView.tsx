'use client';

import { formatMarketLabel, formatMarketSide, formatMarketLine } from '@/lib/markets/marketLabels';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { useEffect, useMemo, useState } from 'react';
import { isTrackableFootballPick } from '@/lib/member/trackerMath';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { ArrowUpDown, Flame, Lock, SlidersHorizontal } from 'lucide-react';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';
import type { LockedPick } from '@/lib/ledger/softGate';
import type {
  HomepageSanitizedLockedPick,
  HomepageSanitizedPick,
} from '@/lib/ledger/homepageRscSanitizer';
import { getLatestPickWaveIds, isLatestWavePick } from '@/lib/ledger/latestPickWave';
import { buildMatchSlug } from '@/lib/ledger/matchSlug';
import { formatKickoffWib } from '@/lib/ledger/formatKickoffWib';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { formatOdds } from '@/lib/odds/formatOdds';
import { isPocketPilotWatchlist } from '@/lib/archive/edgePolicyConfig';
import { useEditorial } from './EditorialContext';
import { PickSealDrawer } from './PickSealDrawer';
import { ExecutionStrip, MyBookmakers, useBookmakerPreferences } from './LineShopping';
import { ForwardTrackRecord } from './ForwardTrackRecord';
import { TermTooltip } from './TermTooltip';
import { NoSignalMarketIntelligence } from './NoSignalMarketIntelligence';
import type { MarketDriftRow, WeeklySettlementRecap } from '@/lib/ledger/marketIntelligence';

const DEFAULT_WEEKLY_RECAP: WeeklySettlementRecap = {
  window_days: 7,
  settled_count: 0,
  wins: 0,
  losses: 0,
  voids: 0,
  net_pnl_units: 0,
  win_rate_pct: 0,
  mean_clv_pct: null,
  by_league: [],
};

type TierMode = 'HIGH_CONFIDENCE' | 'ALL';
type MarketTab = 'ALL' | 'ML' | 'AH' | 'OU' | 'BTTS';
type GroupTab = 'ALL' | 'HIGH_DISPARITY' | 'POPULAR';
type EditorialPickRow = LedgerPick | HomepageSanitizedPick;
type EditorialLockedPickRow = LockedPick | HomepageSanitizedLockedPick;

function isFullLedgerPick(pick: EditorialPickRow): pick is LedgerPick {
  return (
    'best_odds' in pick &&
    typeof pick.best_odds === 'number' &&
    'best_bookmaker' in pick &&
    typeof pick.best_bookmaker === 'string' &&
    'seal_payload' in pick &&
    typeof pick.seal_payload === 'string'
  );
}

export function EditorialPicksView({
  locale,
  dict,
  picks,
  lockedPicks = [],
  latestWaveIds,
  settledByLeague = {},
  previewMode = false,
  member = false,
  openAccess = false,
  marketDrift = [],
  weeklyRecap = DEFAULT_WEEKLY_RECAP,
  radarCount = 0,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  picks: EditorialPickRow[];
  lockedPicks?: EditorialLockedPickRow[];
  latestWaveIds?: string[];
  settledByLeague?: Record<string, number>;
  previewMode?: boolean;
  member?: boolean;
  openAccess?: boolean;
  marketDrift?: MarketDriftRow[];
  weeklyRecap?: WeeklySettlementRecap;
  radarCount?: number;
}) {
  const { oddsFormat } = useEditorial();
  const router = useRouter();
  const [tier, setTier] = useState<TierMode>('ALL');
  const [market, setMarket] = useState<MarketTab>('ALL');
  const [group, setGroup] = useState<GroupTab>('ALL');
  const [sortBy, setSortBy] = useState<'KICKOFF' | 'EV'>('KICKOFF');
  const [activePick, setActivePick] = useState<LedgerPick | null>(null);
  const fullPicks = useMemo(() => picks.filter(isFullLedgerPick), [picks]);
  const bookmakers = useBookmakerPreferences(fullPicks, !previewMode);
  const [myLeagues, setMyLeagues] = useState(false);
  const [preferences, setPreferences] = useState<string[] | null>(null);
  const [tracked, setTracked] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState<Record<string, boolean>>({});
  const [trackError, setTrackError] = useState('');

  useEffect(() => {
    if (!member || previewMode) return;
    const controller = new AbortController();
    fetch('/api/member/dashboard', { signal: controller.signal, cache: 'no-store' }).then(async response => {
      if (!response.ok) throw new Error();
      const data: { preferred_leagues: string[]; tracked_picks: { pick_id: string }[] } = await response.json();
      if (controller.signal.aborted) return;
      setTracked(Object.fromEntries(data.tracked_picks.map(row => [row.pick_id, true])));
      setPreferences(data.preferred_leagues);
    }).catch(() => { if (!controller.signal.aborted) setTrackError(dict.dashboard.error); });
    return () => controller.abort();
  }, [member, previewMode, dict.dashboard.error]);

  async function toggleTrack(pickId: string) {
    const wasTracked = Boolean(tracked[pickId]);
    setBusy(prev => ({ ...prev, [pickId]: true }));
    setTrackError('');
    setTracked(prev => ({ ...prev, [pickId]: !wasTracked }));
    try {
      const response = await (wasTracked ? fetch(`/api/member/tracked-picks/${pickId}`, { method: 'DELETE' })
        : fetch('/api/member/tracked-picks', { method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ pick_id: pickId }) }));
      if (!response.ok) throw new Error();
    } catch {
      setTracked(prev => ({ ...prev, [pickId]: wasTracked }));
      setTrackError(dict.dashboard.error);
    } finally { setBusy(prev => ({ ...prev, [pickId]: false })); }
  }

  const hcCount = useMemo(
    () => picks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length,
    [picks]
  );

  const resolvedLatestWaveIds = useMemo(
    () => (latestWaveIds !== undefined ? new Set(latestWaveIds) : getLatestPickWaveIds(picks)),
    [latestWaveIds, picks]
  );

  const filtered = useMemo(() => {
    const out = picks.filter((p) => {
      if (member && myLeagues && !preferences?.includes(p.league_code)) return false;
      if (tier === 'HIGH_CONFIDENCE' && p.confidence_tier !== 'HIGH_CONFIDENCE') return false;
      if (market !== 'ALL' && p.market !== market) return false;
      if (group !== 'ALL' && p.league_group !== group) return false;
      return true;
    });
    return [...out].sort((a, b) =>
      sortBy === 'EV'
        ? Number(b.ev_pct) - Number(a.ev_pct)
        : Date.parse(a.kickoff_utc) - Date.parse(b.kickoff_utc) || Number(b.ev_pct) - Number(a.ev_pct)
    );
  }, [picks, tier, market, group, sortBy, member, myLeagues, preferences]);

  const previewLimit = openAccess ? 6 : 2;
  const unlockedRows = previewMode ? filtered.slice(0, previewLimit) : filtered;
  const hasFullExecution = unlockedRows.some(isFullLedgerPick);
  const remainingPreviewCount = previewMode ? Math.max(0, filtered.length - previewLimit) : 0;
  const lockedCount = previewMode && !openAccess
    ? Math.max(lockedPicks.length, Math.max(0, filtered.length - 2))
    : 0;
  const blurredPreview: Array<{
    pick_id: string;
    league_code: string;
    home_team: string;
    away_team: string;
    market: string;
    ev_pct: number;
  }> = previewMode && !openAccess
    ? (lockedPicks.length > 0 ? lockedPicks.slice(0, 4) : filtered.slice(2, 6))
    : [];

  return (
    <div className="space-y-5">
      {member && !previewMode && <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={!preferences} aria-pressed={myLeagues} onClick={() => setMyLeagues(v => !v)}
          className="rounded-full border border-[var(--border-strong)] px-3 py-1.5 text-xs font-semibold disabled:opacity-50">{dict.dashboard.myLeagues}</button>
        {trackError && <p role="alert" className="text-sm">{trackError}</p>}
      </div>}
      {!previewMode && <MyBookmakers locale={locale} {...bookmakers} />}
      {/* Filter Bar (Hidden in compact Home Preview mode) */}
      {!previewMode && (
        <div className="bento-card flex flex-col gap-3 p-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setTier('HIGH_CONFIDENCE')}
              className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all ${
                tier === 'HIGH_CONFIDENCE'
                  ? 'bg-[var(--accent-terracotta)] text-white'
                  : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              <Flame className="h-3.5 w-3.5" />
              <span>{dict.picks.tabHighConfidence}</span>
              <span className="font-quant text-[11px] opacity-90">({hcCount})</span>
            </button>

            <button
              type="button"
              onClick={() => setTier('ALL')}
              className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-all ${
                tier === 'ALL'
                  ? 'bg-[var(--text-primary)] text-[var(--bg-surface)]'
                  : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              <span>{dict.picks.tabAllValue}</span>
              <span className="font-quant text-[11px] opacity-90">({picks.length})</span>
            </button>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Market Pills */}
            <div className="flex min-w-0 flex-wrap gap-2 font-quant text-[11px]">
              {(['ALL', 'ML', 'AH', 'OU', 'BTTS'] as MarketTab[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => setMarket(m)}
                  className={`whitespace-nowrap rounded-full px-2.5 py-1 transition-colors ${
                    market === m
                      ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                      : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  {m === 'ALL' ? dict.picks.filterAllMarkets : formatMarketLabel(m, locale)}
                </button>
              ))}
            </div>

            {/* League Group Select */}
            <div className="relative flex items-center">
              <SlidersHorizontal className="pointer-events-none absolute left-2.5 h-3 w-3 text-[var(--text-secondary)]" />
              <select
                aria-label="Filter league group"
                value={group}
                onChange={(e) => setGroup(e.target.value as GroupTab)}
                className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] py-1.5 pl-7 pr-3 font-quant text-[11px] text-[var(--text-primary)] outline-none"
              >
                <option value="ALL">{dict.picks.filterAllLeagues}</option>
                <option value="HIGH_DISPARITY">{dict.picks.filterHighDisparity}</option>
                <option value="POPULAR">{dict.picks.filterPopular}</option>
              </select>
            </div>

            <button
              type="button"
              onClick={() => setSortBy((s) => (s === 'KICKOFF' ? 'EV' : 'KICKOFF'))}
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1.5 font-quant text-[11px] text-[var(--text-primary)] hover:border-[var(--border-strong)]"
            >
              <ArrowUpDown className="h-3 w-3 text-[var(--accent-terracotta)]" />
              {sortBy === 'KICKOFF' ? dict.picks.sortKickoff : dict.picks.sortEv}
            </button>
          </div>
        </div>
      )}

      {/* Simplified OddsJam Scannable Rows (Desktop Table + Mobile Cards) */}
      {!unlockedRows.length ? (
        <NoSignalMarketIntelligence
          locale={locale}
          marketDrift={marketDrift}
          weeklyRecap={weeklyRecap}
          isFilteredEmpty={picks.length > 0}
          radarCount={radarCount}
        />
      ) : (
        <div className="bento-card overflow-hidden">
          {/* Desktop Header */}
          {previewMode && <div className="hidden grid-cols-12 items-center gap-3 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-3 font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)] md:grid">
            <div className="col-span-4">{dict.picks.colMatch}</div>
            <div className="col-span-2">{dict.picks.colMarket}</div>
            <div className="col-span-2 text-right">
              <TermTooltip termId="devig-fair-odds" locale={locale} label={dict.picks.colSharpFair} glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink} />
            </div>
            <div className="col-span-2 text-right">
              {hasFullExecution ? dict.picks.colBestSoft : dict.picks.inspectMath}
            </div>
            <div className="col-span-1 text-right">
              <TermTooltip termId="ev" locale={locale} label={dict.picks.colEv} glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink} />
            </div>
            <div className="col-span-1 text-right">
              <TermTooltip termId="sha256-seal" locale={locale} label={dict.picks.colSeal} glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink} />
            </div>
          </div>}

          <div className="divide-y divide-[var(--border-hairline)]">
            {unlockedRows.map((p) => {
              const isHc = p.confidence_tier === 'HIGH_CONFIDENCE';
              const isLatest = isLatestWavePick(p.pick_id, resolvedLatestWaveIds);
              return (
                <div
                  key={p.pick_id}
                  data-latest-wave={isLatest ? 'true' : 'false'}
                  className={
                    isLatest
                      ? 'border-l-[3px] border-l-[var(--quant-positive)] bg-[color-mix(in_srgb,var(--quant-positive)_6%,var(--bg-surface))] ring-1 ring-inset ring-[var(--quant-positive-border)]'
                      : undefined
                  }
                >
                <button
                  type="button"
                  onClick={() => {
                    if (isFullLedgerPick(p)) {
                      setActivePick(p);
                    } else {
                      router.push(`/${locale}/match/${buildMatchSlug(p)}`);
                    }
                  }}
                  className="grid w-full grid-cols-1 gap-3 px-5 py-4 text-left transition-colors hover:bg-[var(--bg-subtle)] md:grid-cols-12 md:items-center"
                >
                  {/* Match & Kickoff */}
                  <div className={previewMode ? 'md:col-span-4' : 'md:col-span-8'}>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-quant text-[10px] font-semibold text-[var(--text-primary)]">
                        <span translate="no" className="notranslate">{p.league_code}</span>
                      </span>
                      {isLatest && (
                        <span
                          data-badge="latest-pick-wave"
                          className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] px-2 py-0.5 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--quant-positive)]"
                        >
                          <span
                            className="h-1.5 w-1.5 rounded-full bg-[var(--quant-positive)]"
                            aria-hidden="true"
                          />
                          {dict.picks.latestPickBadge}
                        </span>
                      )}
                      {!previewMode && !isPocketPilotWatchlist(p.league_code, p.market) && (
                        <ForwardTrackRecord
                          locale={locale}
                          leagueCode={p.league_code}
                          settled={settledByLeague[p.league_code]}
                        />
                      )}
                      {isPocketPilotWatchlist(p.league_code, p.market) && (
                        <span
                          data-badge="pilot-track-record"
                          className="rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2 py-0.5 font-quant text-[10px] font-semibold text-[var(--accent-terracotta)]"
                        >
                          {pilotTrackRecordLabel(locale)}
                        </span>
                      )}
                      <span className="font-quant text-[11px] text-[var(--text-secondary)]">
                        <time dateTime={p.kickoff_utc}>{formatKickoffWib(p.kickoff_utc)}</time>
                      </span>
                      {isHc && (
                        <span className="rounded-full bg-[var(--accent-terracotta-soft)] px-2 py-0.5 font-quant text-[10px] font-semibold text-[var(--accent-terracotta)]">
                          HIGH CONF
                        </span>
                      )}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <p className="font-display text-sm font-bold text-[var(--text-primary)]">
                        <span translate="no" className="notranslate">{p.home_team}</span>{' '}
                        <span className="font-normal text-[var(--text-tertiary)]">vs</span>{' '}
                        <span translate="no" className="notranslate">{p.away_team}</span>
                      </p>
                      <Link
                        href={`/${locale}/match/${buildMatchSlug(p)}`}
                        onClick={(e) => e.stopPropagation()}
                        className="font-quant text-[10px] font-semibold text-[var(--accent-terracotta)] hover:underline"
                      >
                        {dict.matchPage.viewProofLink}
                      </Link>
                    </div>
                  </div>

                  {/* Market & Line */}
                  <div className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-2 md:col-span-2 md:block">
                    <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)] md:block">
                      <TermTooltip
                        termId={p.market === 'AH' ? 'ah' : p.market === 'OU' ? 'ou' : p.market === 'BTTS' ? 'btts' : 'ml'}
                        locale={locale}
                        label={formatMarketLabel(p.market, locale)}
                        glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink}
                      />
                    </span>
                    <span className="font-quant text-xs font-semibold text-[var(--text-primary)]">
                      {formatMarketSide(p.selection, locale)} {formatMarketLine(p.market, p.line)}
                    </span>
                  </div>

                  {/* Sharp Fair */}
                  {previewMode && <div className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-2 md:col-span-2 md:block md:text-right">
                    <span className="text-[11px] text-[var(--text-secondary)] md:hidden">
                      {dict.picks.colSharpFair}
                    </span>
                    <div>
                      <span className="font-quant text-sm font-medium text-[var(--text-primary)]">
                        <span translate="no" className="notranslate">{formatOdds(p.sharp_fair_odds, oddsFormat)}</span>
                      </span>
                      <span className="ml-1.5 font-quant text-[10px] uppercase text-[var(--text-tertiary)] md:block md:ml-0">
                        {p.sharp_source}
                      </span>
                    </div>
                  </div>}

                  {/* Best Soft (full execution rows) or Derived Proof CTA (sanitized homepage preview) */}
                  {previewMode && <div className="flex min-w-0 flex-wrap items-baseline justify-between gap-x-2 md:col-span-2 md:block md:text-right">
                    <span className="text-[11px] text-[var(--text-secondary)] md:hidden">
                      {isFullLedgerPick(p) ? dict.picks.colBestSoft : dict.picks.inspectMath}
                    </span>
                    {isFullLedgerPick(p) ? (
                      <div>
                        <span className="font-quant text-sm font-bold text-[var(--accent-terracotta)]">
                          <span translate="no" className="notranslate">{formatOdds(p.best_odds, oddsFormat)}</span>
                        </span>
                        <span className="ml-1.5 rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-quant text-[10px] uppercase text-[var(--text-secondary)] md:ml-0 md:mt-0.5 md:inline-block">
                          <span translate="no" className="notranslate">{p.best_bookmaker}</span>
                        </span>
                      </div>
                    ) : (
                      <div>
                        <span className="font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
                          {dict.matchPage.viewProofLink}
                        </span>
                        <span className="ml-1.5 block font-quant text-[10px] uppercase text-[var(--text-tertiary)] md:ml-0">
                          1.00 U Flat
                        </span>
                      </div>
                    )}
                  </div>}

                  {/* +EV Pill */}
                  {previewMode && <div className="flex items-center justify-between md:col-span-1 md:justify-end">
                    <span className="text-[11px] text-[var(--text-secondary)] md:hidden">
                      {dict.picks.colEv}
                    </span>
                    <span className="inline-flex rounded-full bg-[var(--quant-positive-soft)] px-2.5 py-1 font-quant text-xs font-semibold text-[var(--quant-positive)]">
                      +<span translate="no" className="notranslate">{Number(p.ev_pct).toFixed(1)}</span>%
                    </span>
                  </div>}

                  {/* SHA-256 Seal */}
                  <div className={`flex items-center justify-between md:justify-end ${previewMode ? 'md:col-span-1' : 'md:col-span-2'}`}>
                    <span className="text-[11px] text-[var(--text-secondary)] md:hidden">1.00 U Flat</span>
                    <span className="inline-flex items-center gap-1 font-quant text-[10px] text-[var(--text-secondary)]">
                      <Lock className="h-3 w-3 text-[var(--accent-terracotta)]" />
                      <span translate="no" className="notranslate">{p.seal_hash.slice(0, 6)}</span>
                    </span>
                  </div>
                </button>
                {!previewMode && isFullLedgerPick(p) && <ExecutionStrip pick={p} locale={locale} selected={bookmakers.selected} now={bookmakers.now} />}
                {member && !previewMode && isFullLedgerPick(p) && isTrackableFootballPick(p) && <button type="button" disabled={!preferences || busy[p.pick_id]}
                  aria-pressed={Boolean(tracked[p.pick_id])} onClick={() => void toggleTrack(p.pick_id)}
                  className="mt-2 rounded-full border border-[var(--border-strong)] px-3 py-1.5 text-xs font-semibold disabled:opacity-50">
                  {tracked[p.pick_id] ? `✓ ${dict.dashboard.tracked}` : `+ ${dict.dashboard.track}`}
                </button>}
                </div>
              );
            })}
          </div>

          {/* Clean Open-Access Footer Link on Home Preview (Zero Blur / Zero Paywall) */}
          {previewMode && openAccess && remainingPreviewCount > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-5 py-3.5">
              <p className="font-quant text-xs text-[var(--text-secondary)]">
                Showing {unlockedRows.length} of {filtered.length} open prematch picks — 100% free, no login required.
              </p>
              <Link
                href={`/${locale}/picks`}
                className="rounded-full bg-[var(--accent-terracotta)] px-4 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
              >
                {dict.hook.viewAllPicks} ({filtered.length}) →
              </Link>
            </div>
          )}

          {/* Blurred Preview Hook + Free Sign-Up CTA Overlay on Home Page (when soft-gate active) */}
          {previewMode && !openAccess && lockedCount > 0 && (
            <div className="relative border-t border-[var(--border-hairline)]">
              <div
                aria-hidden="true"
                className="pointer-events-none select-none divide-y divide-[var(--border-hairline)] opacity-55 blur-[5px]"
              >
                {blurredPreview.map((p) => (
                  <div
                    key={p.pick_id}
                    className="grid grid-cols-12 items-center gap-3 px-5 py-4 font-quant text-xs"
                  >
                    <div className="col-span-4 font-bold">
                      <span translate="no" className="notranslate">{p.league_code}</span> · <span translate="no" className="notranslate">{p.home_team}</span> vs <span translate="no" className="notranslate">{p.away_team}</span>
                    </div>
                    <div className="col-span-2">{formatMarketLabel(p.market, locale)}</div>
                    <div className="col-span-2 text-right">•.••</div>
                    <div className="col-span-2 text-right">•.••</div>
                    <div className="col-span-2 text-right text-[var(--quant-positive)]">
                      +<span translate="no" className="notranslate">{Number(p.ev_pct).toFixed(1)}</span>% EV
                    </div>
                  </div>
                ))}
              </div>
              <div className="absolute inset-0 flex flex-col items-center justify-center bg-gradient-to-t from-[var(--bg-surface)] via-[var(--bg-surface)] to-transparent px-4 py-6 text-center">
                <p className="font-display text-sm font-bold text-[var(--text-primary)]">
                  +{lockedCount} {dict.hook.blurredTitle}
                </p>
                <p className="mt-1 max-w-md text-xs text-[var(--text-secondary)]">
                  100% free during Public Beta via one-click Magic Link. No password, no credit card.
                </p>
                <div className="mt-3.5 flex flex-wrap items-center justify-center gap-2.5">
                  <Link
                    href={`/${locale}/login?next=${encodeURIComponent(`/${locale}/picks`)}`}
                    className="rounded-full bg-[var(--accent-terracotta)] px-5 py-2 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
                  >
                    Sign up / Log in Free to Unlock All Picks
                  </Link>
                  <Link
                    href={`/${locale}/ledger`}
                    className="rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold text-[var(--text-primary)] hover:bg-[var(--bg-subtle)]"
                  >
                    {dict.nav.ledger} (100% Open)
                  </Link>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Match & Seal Audit Slide-Over Drawer */}
      <PickSealDrawer pick={activePick} dict={dict} onClose={() => setActivePick(null)} />
    </div>
  );
}
