'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import { Activity, Lock } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { formatSettledMatchDate } from '@/lib/ledger/formatKickoffWib';
import { formatOdds } from '@/lib/odds/formatOdds';
import {
  computeTennisKpisFromRows,
  formatTennisEvPct,
  type TennisEquityPoint,
  type TennisKpi,
  type TennisPick,
  type TennisRatingsSummary,
} from '@/lib/tennis/tennisQueries';
import { useEditorial } from '../editorial/EditorialContext';
import { TennisSealDrawer } from './TennisSealDrawer';

type TourTab = 'ALL' | 'ATP' | 'WTA';

function fmtSigned(v: number | null | undefined, digits = 2, suffix = ''): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  return `${n > 0 ? '+' : ''}${n.toFixed(digits)}${suffix}`;
}

export function TennisLedgerView({
  locale,
  dict,
  overall,
  byTour,
  curve,
  settledRows,
  upcomingPicks,
  ratingsSummary,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  overall: TennisKpi;
  byTour: TennisKpi[];
  curve: TennisEquityPoint[];
  settledRows: TennisPick[];
  upcomingPicks: TennisPick[];
  ratingsSummary: TennisRatingsSummary;
}) {
  const { oddsFormat } = useEditorial();
  const [tourTab, setTourTab] = useState<TourTab>('ALL');
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const [activePick, setActivePick] = useState<TennisPick | null>(null);

  const t = dict.tennis;

  const filteredSettled = useMemo(
    () => (tourTab === 'ALL' ? settledRows : settledRows.filter((r) => r.tour === tourTab)),
    [settledRows, tourTab]
  );

  const activeKpi = useMemo(() => {
    if (tourTab === 'ALL') return overall;
    const matched = byTour.find((x) => x.tour === tourTab);
    if (matched) return matched;
    return computeTennisKpisFromRows(
      [...settledRows, ...upcomingPicks].filter((r) => r.tour === tourTab)
    ).overall;
  }, [tourTab, overall, byTour, settledRows, upcomingPicks]);

  const filteredCurve = useMemo(() => {
    if (tourTab === 'ALL') return curve;
    let running = 0;
    return curve
      .filter((pt) => pt.tour === tourTab)
      .map((pt) => {
        running += Number(pt.pnl_units);
        return { ...pt, equity_units: running };
      });
  }, [curve, tourTab]);

  const pointsData = [
    { label: 'Start', pnl: 0, equity: 0 },
    ...filteredCurve.map((pt, idx) => ({
      label: `Bet #${idx + 1}`,
      pnl: Number(pt.pnl_units),
      equity: Number(pt.equity_units),
    })),
  ];
  const minVal = Math.min(0, ...pointsData.map((p) => p.equity));
  const maxVal = Math.max(1, ...pointsData.map((p) => p.equity));
  const span = Math.max(1, maxVal - minVal);
  const W = 760;
  const H = 200;
  const padX = 32;
  const padY = 24;
  const toX = (i: number) => padX + ((W - padX * 2) * i) / Math.max(1, pointsData.length - 1);
  const toY = (v: number) => padY + (H - padY * 2) * (1 - (v - minVal) / span);
  const zeroY = toY(0);
  const pathD = pointsData.map((p, i) => `${i === 0 ? 'M' : 'L'} ${toX(i).toFixed(1)} ${toY(p.equity).toFixed(1)}`).join(' ');
  const areaD =
    pointsData.length > 1
      ? `${pathD} L ${toX(pointsData.length - 1).toFixed(1)} ${zeroY.toFixed(1)} L ${toX(0).toFixed(1)} ${zeroY.toFixed(1)} Z`
      : '';
  const hovered = hoverIdx !== null ? pointsData[hoverIdx] : null;

  const roi = activeKpi.roi_yield_pct == null ? null : Number(activeKpi.roi_yield_pct);
  const netU = Number(activeKpi.net_profit_units ?? 0);

  return (
    <div className="space-y-6">
      {/* Unmistakable Sport Switcher + Tour Filter Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-4 py-2.5">
        <div className="space-y-1">
          <div
            className="inline-flex flex-wrap items-center gap-1 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-1 font-quant text-xs"
            aria-label="Sport switcher"
          >
            <Link
              href={`/${locale}/ledger`}
              className="rounded-full px-3.5 py-1 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
            >
              {dict.phase11c.footballLedgerLink}
            </Link>
            <Link
              href={`/${locale}/tennis/ledger`}
              aria-current="page"
              className="rounded-full bg-[var(--accent-terracotta)] px-3.5 py-1 font-semibold text-white shadow-sm"
            >
              {dict.phase11c.tennisLedgerActive}
            </Link>
          </div>
          <p className="text-[11px] text-[var(--text-secondary)]">{dict.phase11c.tennisScopeNote}</p>
        </div>

        <div className="inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          {([
            ['ALL', t.tabAllTours],
            ['ATP', t.tabAtp],
            ['WTA', t.tabWta],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setTourTab(key)}
              className={`rounded-full px-3.5 py-1.5 transition-colors ${
                tourTab === key
                  ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                  : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* 4 Bento KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="bento-card p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {t.kpiRoi}
          </p>
          <p
            className="font-quant mt-2.5 text-3xl font-bold"
            style={{
              color:
                roi === null
                  ? 'var(--text-primary)'
                  : roi > 0
                  ? 'var(--quant-positive)'
                  : roi < 0
                  ? 'var(--quant-negative)'
                  : 'var(--text-primary)',
            }}
          >
            <span translate="no" className="notranslate">{roi === null ? '0.00%' : fmtSigned(roi, 2, '%')}</span>
          </p>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            {activeKpi.total_staked_units > 0
              ? `${activeKpi.total_staked_units} U staked (1.00 U flat)`
              : t.curveEmptyTitle}
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {t.kpiNetUnits}
          </p>
          <p
            className="font-quant mt-2.5 text-3xl font-bold"
            style={{
              color:
                netU > 0
                  ? 'var(--quant-positive)'
                  : netU < 0
                  ? 'var(--quant-negative)'
                  : 'var(--text-primary)',
            }}
          >
            <span translate="no" className="notranslate">{fmtSigned(netU, 2, ' U')}</span>
          </p>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Win Rate: <span translate="no" className="notranslate">{activeKpi.win_rate_pct == null ? '—' : `${Number(activeKpi.win_rate_pct).toFixed(1)}%`}</span>
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {t.kpiRecord}
          </p>
          <p className="font-quant mt-2.5 text-3xl font-bold text-[var(--text-primary)]">
            {activeKpi.total_settled_bets}{' '}
            <span className="text-base font-normal text-[var(--text-tertiary)]">/</span>{' '}
            <span className="text-[var(--accent-terracotta)]">{activeKpi.pending_bets}</span>
          </p>
          <p className="font-quant mt-1 text-[11px] text-[var(--text-secondary)]">
            W {activeKpi.wins} · L {activeKpi.losses} · V {activeKpi.voids}
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {t.kpiAvg}
          </p>
          <p className="font-quant mt-2.5 text-3xl font-bold text-[var(--text-primary)]">
            <span translate="no" className="notranslate">{formatOdds(activeKpi.avg_odds, oddsFormat)}</span>{' '}
            <span className="text-base font-normal text-[var(--text-tertiary)]">/</span>{' '}
            {formatTennisEvPct(activeKpi.avg_ev_pct, 1)}
          </p>
          <p className="font-quant mt-1 text-[11px] text-[var(--text-secondary)]">
            ACTIVE {activeKpi.active_elo_picks} · WARMING_UP {activeKpi.warming_up_elo_picks}
          </p>
        </div>
      </div>

      {/* Equity Curve */}
      <section className="bento-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">{t.curveTitle}</h2>
          {hovered && (
            <div className="rounded-full bg-[var(--bg-subtle)] px-3 py-1 font-quant text-xs text-[var(--text-primary)]">
              {hovered.label} · PnL <span translate="no" className="notranslate">{fmtSigned(hovered.pnl, 2, ' U')}</span> · Cum <span translate="no" className="notranslate">{fmtSigned(hovered.equity, 2, ' U')}</span>
            </div>
          )}
        </div>
        {filteredCurve.length > 0 ? (
          <div className="mt-4 overflow-x-auto">
            <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[520px]" role="img" aria-label="Tennis equity curve">
              <line x1={padX} x2={W - padX} y1={zeroY} y2={zeroY} stroke="var(--border-strong)" strokeDasharray="4 4" />
              {areaD && <path d={areaD} fill="var(--accent-terracotta)" fillOpacity="0.14" />}
              <path d={pathD} fill="none" stroke="var(--accent-terracotta)" strokeWidth="2.5" strokeLinejoin="round" />
              {pointsData.map((pt, i) => (
                <circle
                  key={pt.label}
                  cx={toX(i)}
                  cy={toY(pt.equity)}
                  r={hoverIdx === i ? 5.5 : 3.5}
                  fill="var(--accent-terracotta)"
                  className="cursor-pointer"
                  onMouseEnter={() => setHoverIdx(i)}
                  onMouseLeave={() => setHoverIdx(null)}
                />
              ))}
            </svg>
          </div>
        ) : (
          <div className="mt-4 rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] p-8 text-center">
            <Activity className="mx-auto h-6 w-6 text-[var(--accent-terracotta)]" />
            <p className="font-display mt-3 text-sm font-bold text-[var(--text-primary)]">{t.curveEmptyTitle}</p>
            <p className="mx-auto mt-1.5 max-w-xl text-xs text-[var(--text-secondary)]">{t.curveEmptyDesc}</p>
          </div>
        )}
      </section>

      {/* Tour Breakdown & Organic Cold-Start Elo Telemetry */}
      <div className="grid gap-4 lg:grid-cols-2">
        <div className="bento-card overflow-x-auto p-5">
          <h3 className="font-display text-base font-bold text-[var(--text-primary)]">{t.tourBreakdown}</h3>
          {byTour.length > 0 ? (
            <table className="mt-3 w-full text-left font-quant text-xs">
              <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
                <tr>
                  <th className="py-2">Tour</th>
                  <th className="py-2 text-right">Settled</th>
                  <th className="py-2 text-right">Pending</th>
                  <th className="py-2 text-right">Net U</th>
                  <th className="py-2 text-right">Yield %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-hairline)]">
                {byTour.map((row) => (
                  <tr key={row.tour ?? 't'}>
                    <td className="py-2.5 font-semibold text-[var(--accent-terracotta)]">{row.tour}</td>
                    <td className="py-2.5 text-right">{row.total_settled_bets}</td>
                    <td className="py-2.5 text-right">{row.pending_bets}</td>
                    <td className="py-2.5 text-right"><span translate="no" className="notranslate">{fmtSigned(row.net_profit_units, 2)}</span></td>
                    <td className="py-2.5 text-right font-semibold"><span translate="no" className="notranslate">{fmtSigned(row.roi_yield_pct, 2, '%')}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="mt-3 text-xs text-[var(--text-secondary)]">{t.curveEmptyDesc}</p>
          )}
        </div>

        <div className="bento-card p-5">
          <h3 className="font-display text-base font-bold text-[var(--text-primary)]">{t.organicPoolLabel}</h3>
          <div className="mt-3 grid grid-cols-3 gap-3 font-quant text-xs">
            <div className="bento-subtle p-3">
              <p className="text-[10px] uppercase text-[var(--text-tertiary)]">Total Players</p>
              <p className="mt-1 text-xl font-bold text-[var(--text-primary)]">{ratingsSummary.totalPlayers}</p>
            </div>
            <div className="bento-subtle p-3">
              <p className="text-[10px] uppercase text-[var(--text-tertiary)]">{t.eloActiveBadge}</p>
              <p className="mt-1 text-xl font-bold text-[var(--quant-positive)]">{ratingsSummary.activePlayers}</p>
            </div>
            <div className="bento-subtle p-3">
              <p className="text-[10px] uppercase text-[var(--text-tertiary)]">{t.eloWarmingBadge}</p>
              <p className="mt-1 text-xl font-bold text-[var(--quant-warning)]">{ratingsSummary.warmingUpPlayers}</p>
            </div>
          </div>
          <p className="mt-3 text-xs text-[var(--text-secondary)]">
            ATP {ratingsSummary.atpPlayers} · WTA {ratingsSummary.wtaPlayers} · 0 imported non-commercial CSVs.
          </p>
        </div>
      </div>

      {/* Settled Tennis Ledger Table (Desktop) + Mobile Cards */}
      <section className="bento-card min-w-0 p-4 sm:p-5">
        <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
          {t.tableTitle} ({filteredSettled.length})
        </h3>
        {!filteredSettled.length ? (
          <p className="mt-4 text-xs text-[var(--text-secondary)]">—</p>
        ) : (
          <div className="mt-4 min-w-0">
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full text-left text-xs" aria-label={t.tableTitle}>
                <thead className="border-b border-[var(--border-hairline)] font-quant text-[10px] uppercase text-[var(--text-secondary)]">
                  <tr>
                    <th className="py-2.5 pr-2">{t.colMatch}</th>
                    <th className="py-2.5 pr-2">{t.colTour}</th>
                    <th className="py-2.5 pr-2">Pick &amp; Odds</th>
                    <th className="py-2.5 pr-2 text-center">{t.colElo}</th>
                    <th className="py-2.5 text-right">PnL (1U)</th>
                    <th className="py-2.5 text-right">{t.colSeal}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-hairline)]">
                  {filteredSettled.map((p) => {
                    const dt = formatSettledMatchDate(p.starts_at, null);
                    const isWarming = p.elo_status === 'WARMING_UP';
                    return (
                      <tr key={p.pick_id} className="align-top">
                        <td className="py-3 pr-2">
                          <p className="font-bold text-[var(--text-primary)]">
                            <span translate="no" className="notranslate">{p.player_a}</span> vs <span translate="no" className="notranslate">{p.player_b}</span>
                            {p.score_summary && (
                              <span className="ml-1.5 font-normal text-[var(--text-secondary)]">({p.score_summary})</span>
                            )}
                          </p>
                          <p className="font-quant text-[11px] text-[var(--text-secondary)]">
                            {p.tournament_name}{dt ? ` · ${dt.label}` : ''}
                          </p>
                        </td>
                        <td className="py-3 pr-2 font-quant text-[11px] text-[var(--text-secondary)]">
                          {p.tour} · {p.surface}
                        </td>
                        <td className="py-3 pr-2 font-quant">
                          <span className="font-semibold text-[var(--text-primary)]">{p.selection}</span>
                          <div className="text-[11px] text-[var(--text-secondary)]">
                            <span translate="no" className="notranslate">{formatOdds(p.soft_odds, oddsFormat)}</span> (<span translate="no" className="notranslate">{p.soft_book}</span>) · {p.settlement_status}
                          </div>
                        </td>
                        <td className="py-3 pr-2 text-center">
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 font-quant text-[10px] font-bold uppercase ${
                              isWarming
                                ? 'border border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--quant-warning)]'
                                : 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]'
                            }`}
                          >
                            {isWarming ? t.eloWarmingBadge : t.eloActiveBadge}
                          </span>
                        </td>
                        <td className="py-3 text-right font-quant font-semibold text-[var(--text-primary)]">
                          <span translate="no" className="notranslate">{fmtSigned(p.pnl_units, 2, ' U')}</span>
                        </td>
                        <td className="py-2.5 text-right">
                          <button
                            type="button"
                            onClick={() => setActivePick(p)}
                            aria-haspopup="dialog"
                            className="inline-flex min-h-8 items-center gap-1 rounded border border-[var(--border-hairline)] px-2 font-quant text-[10px] text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
                          >
                            <Lock className="h-3 w-3 text-[var(--accent-terracotta)]" />
                            <span><span translate="no" className="notranslate">{p.seal_hash.slice(0, 10)}</span></span>
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <ul className="space-y-2.5 pb-16 md:hidden" aria-label={t.tableTitle}>
              {filteredSettled.map((p) => {
                const dt = formatSettledMatchDate(p.starts_at, null);
                const isWarming = p.elo_status === 'WARMING_UP';
                return (
                  <li
                    key={p.pick_id}
                    className="rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-quant text-[11px] text-[var(--text-secondary)]">
                        <strong className="text-[var(--accent-terracotta)]">{p.tour}</strong> · {p.surface}
                        {dt ? ` · ${dt.label}` : ''}
                      </span>
                      <span className="font-quant text-[10px] font-bold text-[var(--text-primary)]">
                        {p.settlement_status} · <span translate="no" className="notranslate">{fmtSigned(p.pnl_units, 2, ' U')}</span>
                      </span>
                    </div>
                    <h4 className="mt-1.5 text-sm font-bold text-[var(--text-primary)]">
                      <span translate="no" className="notranslate">{p.player_a}</span> vs <span translate="no" className="notranslate">{p.player_b}</span>
                    </h4>
                    <p className="mt-1 font-quant text-xs text-[var(--text-secondary)]">
                      {p.selection} · <span translate="no" className="notranslate">{formatOdds(p.soft_odds, oddsFormat)}</span> (<span translate="no" className="notranslate">{p.soft_book}</span>)
                    </p>
                    <div className="mt-2 flex items-center justify-between border-t border-[var(--border-hairline)] pt-2">
                      <span className="font-quant text-[10px] font-semibold uppercase text-[var(--text-secondary)]">
                        {isWarming ? t.eloWarmingBadge : t.eloActiveBadge}
                      </span>
                      <button
                        type="button"
                        onClick={() => setActivePick(p)}
                        aria-haspopup="dialog"
                        className="inline-flex items-center gap-1 rounded border border-[var(--border-hairline)] px-2 py-1 font-quant text-[10px] text-[var(--text-primary)]"
                      >
                        <Lock className="h-3 w-3 text-[var(--accent-terracotta)]" />
                        <span translate="no" className="notranslate">{p.seal_hash.slice(0, 10)}</span>
                      </button>
                    </div>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </section>

      <TennisSealDrawer pick={activePick} dict={dict} onClose={() => setActivePick(null)} />
    </div>
  );
}
