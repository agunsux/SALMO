'use client';

import { formatMarketLabel, formatMarketSelection } from '@/lib/markets/marketLabels';
import { useState } from 'react';
import Link from 'next/link';
import { Activity, BarChart3, CheckCircle2, Database, ShieldCheck, TrendingUp } from 'lucide-react';
import type {
  EquityPoint,
  LedgerKpi,
  LedgerPick,
  WalkForwardAuditPreview,
} from '@/lib/ledger/ledgerQueries';
import { SealBadge } from './SealBadge';
import { ForwardTrackRecord } from '../editorial/ForwardTrackRecord';
import { desk, number, signedNumber, wib } from './ForwardLayout';

function outcomeStyle(status: string): string {
  if (status === 'WIN') return 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300';
  if (status === 'HALF_WIN') return 'border-emerald-400/30 bg-emerald-400/5 text-emerald-200';
  if (status === 'LOSS') return 'border-rose-500/40 bg-rose-500/10 text-rose-300';
  if (status === 'HALF_LOSS') return 'border-rose-400/30 bg-rose-400/5 text-rose-200';
  return 'border-slate-500/40 bg-slate-500/10 text-slate-300';
}

export function VerifiedLedgerBoard({
  overall,
  byMarket,
  byLeague,
  curve,
  settledRows,
  settledTotal,
  page,
  auditPreview,
}: {
  overall: LedgerKpi;
  byMarket: LedgerKpi[];
  byLeague: LedgerKpi[];
  curve: EquityPoint[];
  settledRows: LedgerPick[];
  settledTotal: number;
  page: number;
  auditPreview: WalkForwardAuditPreview | null;
}) {
  const [tab, setTab] = useState<'LIVE' | 'AUDIT'>('LIVE');

  const roi = overall.roi_yield_pct == null ? null : Number(overall.roi_yield_pct);
  const netUnits = Number(overall.net_profit_units ?? 0);
  const roiColor =
    roi === null ? 'text-[#94A3B8]' : roi > 0 ? 'text-emerald-400' : roi < 0 ? 'text-rose-400' : 'text-white';

  // Responsive SVG Equity Curve calculations
  const series = [0, ...curve.map((c) => Number(c.equity_units))];
  const minVal = Math.min(0, ...series);
  const maxVal = Math.max(0.5, ...series);
  const span = Math.max(0.5, maxVal - minVal);
  const padX = 24;
  const width = 760;
  const height = 210;
  const padTop = 20;
  const padBot = 24;
  const innerH = height - padTop - padBot;
  const toY = (v: number) => padTop + innerH - ((v - minVal) / span) * innerH;
  const zeroY = toY(0);
  const coords = series.map((v, i) => ({
    x: padX + ((width - padX * 2) * i) / Math.max(1, series.length - 1),
    y: toY(v),
    v,
  }));
  const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ');
  const areaPath =
    coords.length > 1
      ? `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${zeroY.toFixed(1)} L ${coords[0].x.toFixed(1)} ${zeroY.toFixed(1)} Z`
      : '';
  const curvePositive = (series[series.length - 1] ?? 0) >= 0;

  return (
    <div className="space-y-6">
      {/* Primary Live vs Walk-Forward Benchmark Tabs */}
      <div
        className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1A222E] pb-4"
        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
      >
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setTab('LIVE')}
            className={`inline-flex items-center gap-2 rounded-md border px-4 py-2 text-xs font-medium transition-all ${
              tab === 'LIVE'
                ? 'border-sky-400/50 bg-sky-400/10 text-sky-200'
                : 'border-[#1E293B] bg-[#090D14] text-[#8B9BB0] hover:text-white'
            }`}
          >
            <ShieldCheck className="h-3.5 w-3.5 text-sky-400" />
            <span>LIVE FORWARD 1-UNIT LEDGER</span>
            <span className="rounded bg-black/40 px-1.5 py-0.5 text-[10px]">
              {overall.total_settled_bets} SETTLED
            </span>
          </button>

          {auditPreview && (
            <button
              type="button"
              onClick={() => setTab('AUDIT')}
              className={`inline-flex items-center gap-2 rounded-md border px-4 py-2 text-xs font-medium transition-all ${
                tab === 'AUDIT'
                  ? 'border-emerald-400/50 bg-emerald-400/10 text-emerald-200'
                  : 'border-[#1E293B] bg-[#090D14] text-[#8B9BB0] hover:text-white'
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5 text-emerald-400" />
              <span>
                VERIFIED 2023–2026 WALK-FORWARD AUDIT ({auditPreview.headlineStrategy.bets.toLocaleString()} BETS,{' '}
                +{auditPreview.headlineStrategy.flatYieldPct.toFixed(2)}% YIELD)
              </span>
            </button>
          )}
        </div>

        <span className="text-[11px] text-[#64748B]">
          FLAT STAKE 1.00 U · POST-KICKOFF TRIGGER LOCKED
        </span>
      </div>

      {tab === 'LIVE' ? (
        <>
          {/* Hero KPI Strip */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className={`${desk} relative overflow-hidden`}>
              <div className="flex items-center justify-between">
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  ROI / YIELD
                </p>
                <span
                  className={`rounded border px-2 py-0.5 text-[10px] ${
                    roi !== null && roi >= 1.0
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                      : 'border-[#253143] bg-[#090D14] text-[#8B9BB0]'
                  }`}
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  +1.0% TARGET
                </span>
              </div>
              <p
                className={`mt-2.5 text-4xl font-semibold font-tabular ${roiColor}`}
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {roi === null ? '0.00%' : signedNumber(roi, 2, '%')}
              </p>
              <p className="mt-1.5 text-xs text-[#6E7D91]">
                {overall.total_settled_bets > 0
                  ? `${overall.total_staked_units} staked units (1.00 U flat)`
                  : '0 Settled Bets (Forward Ledger Active)'}
              </p>
            </div>

            <div className={desk}>
              <p
                className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                NET PROFIT (UNITS)
              </p>
              <p
                className={`mt-2.5 text-4xl font-semibold font-tabular ${
                  netUnits > 0 ? 'text-emerald-400' : netUnits < 0 ? 'text-rose-400' : 'text-white'
                }`}
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {signedNumber(netUnits, 2, ' U')}
              </p>
              <p className="mt-1.5 text-xs text-[#6E7D91]">
                Win Rate: {overall.win_rate_pct == null ? '—' : `${number(overall.win_rate_pct, 1)}%`}
              </p>
            </div>

            <div className={desk}>
              <p
                className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                5-OUTCOME RECORD · PENDING
              </p>
              <p
                className="mt-2.5 text-3xl font-semibold text-white font-tabular"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {overall.total_settled_bets}{' '}
                <span className="text-base font-normal text-[#64748B]">/</span>{' '}
                <span className="text-amber-300">{overall.pending_bets}</span>
              </p>
              <p
                className="mt-1.5 text-[11px] text-[#8B9BB0]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                W {overall.wins} · HW {overall.half_wins} · P {overall.pushes} · HL {overall.half_losses} · L{' '}
                {overall.losses}
              </p>
            </div>

            <div className={desk}>
              <p
                className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                MEAN CLV % · AVG ODDS
              </p>
              <p
                className="mt-2.5 text-3xl font-semibold text-sky-300 font-tabular"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {signedNumber(overall.mean_clv_pct, 2, '%')}{' '}
                <span className="text-base font-normal text-[#64748B]">·</span>{' '}
                <span className="text-white">{number(overall.avg_odds)}</span>
              </p>
              <p className="mt-1.5 text-xs text-[#6E7D91]">
                Avg Sealed EV: {signedNumber(overall.avg_ev_pct, 2, '%')}
              </p>
            </div>
          </div>

          {/* Cumulative 1-Unit Equity Curve */}
          <section className={desk}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2
                  className="text-lg font-semibold text-white"
                  style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
                >
                  Cumulative 1-Unit Equity Curve
                </h2>
                <p className="text-xs text-[#8B9BB0]">
                  Chronological flat-stake PnL across settled public predictions (strictly live post-seal data).
                </p>
              </div>
              {curve.length > 0 && (
                <span
                  className={`rounded-md border px-2.5 py-1 text-xs font-semibold ${
                    curvePositive
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                      : 'border-rose-500/40 bg-rose-500/10 text-rose-300'
                  }`}
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  EQUITY {signedNumber(series[series.length - 1], 2, ' U')}
                </span>
              )}
            </div>

            {curve.length > 0 ? (
              <div className="mt-5 overflow-x-auto">
                <svg
                  className="w-full min-w-[540px]"
                  viewBox={`0 0 ${width} ${height}`}
                  role="img"
                  aria-label={`Cumulative 1-unit equity across ${curve.length} settled bets: ${signedNumber(series[series.length - 1], 2, ' U')}`}
                >
                  <defs>
                    <linearGradient id="salmoEquityGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop
                        offset="0%"
                        stopColor={curvePositive ? '#10B981' : '#F43F5E'}
                        stopOpacity="0.28"
                      />
                      <stop
                        offset="100%"
                        stopColor={curvePositive ? '#10B981' : '#F43F5E'}
                        stopOpacity="0.0"
                      />
                    </linearGradient>
                  </defs>
                  {/* Zero baseline */}
                  <line
                    x1={padX}
                    x2={width - padX}
                    y1={zeroY}
                    y2={zeroY}
                    stroke="#334155"
                    strokeDasharray="4 4"
                    strokeWidth="1"
                  />
                  <text
                    x={padX}
                    y={zeroY - 6}
                    fill="#64748B"
                    fontSize="10"
                    fontFamily="var(--font-salmo-mono), monospace"
                  >
                    0.00 U
                  </text>
                  {areaPath && <path d={areaPath} fill="url(#salmoEquityGrad)" />}
                  <path
                    d={linePath}
                    fill="none"
                    stroke={curvePositive ? '#34D399' : '#FB7185'}
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                  />
                  {coords.length > 1 && (
                    <circle
                      cx={coords[coords.length - 1].x}
                      cy={coords[coords.length - 1].y}
                      r="4"
                      fill={curvePositive ? '#34D399' : '#FB7185'}
                    />
                  )}
                </svg>
              </div>
            ) : (
              <div className="mt-5 rounded-md border border-dashed border-[#243044] bg-[#080C12] p-8 text-center">
                <Activity className="mx-auto h-6 w-6 text-sky-400" />
                <p className="mt-3 text-sm font-semibold text-white">
                  0 Settled Bets (Forward Ledger Active)
                </p>
                <p className="mx-auto mt-1.5 max-w-xl text-xs leading-relaxed text-[#8B9BB0]">
                  {overall.pending_bets > 0
                    ? `${overall.pending_bets} prematch pick(s) are currently sealed with SHA-256 and awaiting full-time kickoff settlement.`
                    : 'Forward picks seal automatically prior to kickoff and settle post-match via API-Football + zero-quota Pinnacle closing CLV.'}{' '}
                  Historical backtest figures are never mixed into live forward PnL.
                </p>
                {auditPreview && (
                  <button
                    type="button"
                    onClick={() => setTab('AUDIT')}
                    className="mt-4 inline-flex items-center gap-1.5 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-3.5 py-1.5 text-xs text-emerald-300 transition-colors hover:bg-emerald-500/20"
                    style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                  >
                    <TrendingUp className="h-3.5 w-3.5" />
                    Inspect Verified 2023–2026 Walk-Forward Audit →
                  </button>
                )}
              </div>
            )}
          </section>

          {/* Market & League Breakdown Tables */}
          <div className="grid gap-4 lg:grid-cols-2">
            <section className={`${desk} overflow-x-auto`}>
              <h2
                className="mb-3 text-base font-semibold text-white"
                style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
              >
                Performance by Market
              </h2>
              {byMarket.length ? (
                <table
                  className="w-full text-left text-xs"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  <thead className="border-b border-[#1A2332] text-[10px] uppercase text-[#64748B]">
                    <tr>
                      <th className="py-2">Market</th>
                      <th className="py-2 text-right">Settled</th>
                      <th className="py-2 text-right">Pending</th>
                      <th className="py-2 text-right">Net U</th>
                      <th className="py-2 text-right">Yield %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byMarket.map((row) => (
                      <tr key={row.market ?? 'm'} className="border-b border-[#141C27]">
                        <td className="py-2.5 text-white">{formatMarketLabel(row.market)}</td>
                        <td className="py-2.5 text-right">{row.total_settled_bets}</td>
                        <td className="py-2.5 text-right text-amber-300">{row.pending_bets}</td>
                        <td className="py-2.5 text-right">{signedNumber(row.net_profit_units, 2)}</td>
                        <td
                          className={`py-2.5 text-right font-semibold ${
                            Number(row.roi_yield_pct) > 0
                              ? 'text-emerald-400'
                              : Number(row.roi_yield_pct) < 0
                              ? 'text-rose-400'
                              : 'text-[#94A3B8]'
                          }`}
                        >
                          {signedNumber(row.roi_yield_pct, 2, '%')}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="text-xs text-[#64748B]">Market breakdown populates as published picks settle.</p>
              )}
            </section>

            <section className={`${desk} overflow-x-auto`}>
              <h2
                className="mb-3 text-base font-semibold text-white"
                style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
              >
                Performance by League
              </h2>
              {byLeague.length ? (
                <table
                  className="w-full text-left text-xs"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  <thead className="border-b border-[#1A2332] text-[10px] uppercase text-[#64748B]">
                    <tr>
                      <th className="py-2">League</th>
                      <th className="py-2 text-right">Settled</th>
                      <th className="py-2 text-right">Pending</th>
                      <th className="py-2 text-right">Net U</th>
                      <th className="py-2 text-right">Yield %</th>
                    </tr>
                  </thead>
                  <tbody>
                    {byLeague.map((row) => (
                      <tr key={row.league_code ?? 'l'} className="border-b border-[#141C27]">
                        <td className="py-2.5 text-sky-300">
                          {row.league_code}{' '}
                          <ForwardTrackRecord
                            locale="en"
                            leagueCode={row.league_code ?? undefined}
                            settled={row.total_settled_bets - row.voids}
                          />
                        </td>
                        <td className="py-2.5 text-right">{row.total_settled_bets}</td>
                        <td className="py-2.5 text-right text-amber-300">{row.pending_bets}</td>
                        <td className="py-2.5 text-right">{signedNumber(row.net_profit_units, 2)}</td>
                        <td
                          className={`py-2.5 text-right font-semibold ${
                            Number(row.roi_yield_pct) > 0
                              ? 'text-emerald-400'
                              : Number(row.roi_yield_pct) < 0
                              ? 'text-rose-400'
                              : 'text-[#94A3B8]'
                          }`}
                        >
                          {signedNumber(row.roi_yield_pct, 2, '%')}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="text-xs text-[#64748B]">League breakdown populates as published picks settle.</p>
              )}
            </section>
          </div>

          {/* Transparent Settled Ledger Table */}
          <section className={`${desk} overflow-x-auto`}>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2
                  className="text-lg font-semibold text-white"
                  style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
                >
                  Transparent Settled Ledger (1.00 U Flat Stake)
                </h2>
                <p className="text-xs text-[#8B9BB0]">
                  Every prediction is append-only and cryptographically sealed prior to kickoff.
                </p>
              </div>
              <span
                className="text-xs text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {settledTotal} TOTAL SETTLED
              </span>
            </div>

            {settledRows.length ? (
              <>
                <table className="w-full min-w-[960px] text-left text-xs">
                  <thead
                    className="border-b border-[#1E293B] text-[10px] uppercase tracking-wider text-[#64748B]"
                    style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                  >
                    <tr>
                      <th className="py-2.5 pr-3">Date (WIB) / Match</th>
                      <th className="py-2.5 px-2">Score</th>
                      <th className="py-2.5 px-2">Market & Line</th>
                      <th className="py-2.5 px-2">Sealed Odds</th>
                      <th className="py-2.5 px-2">Stake</th>
                      <th className="py-2.5 px-2">Status</th>
                      <th className="py-2.5 px-2 text-right">PnL (U)</th>
                      <th className="py-2.5 px-2 text-right">CLV %</th>
                      <th className="py-2.5 pl-2">SHA-256 Seal</th>
                    </tr>
                  </thead>
                  <tbody>
                    {settledRows.map((p) => {
                      const pnlVal = p.pnl_units == null ? null : Number(p.pnl_units);
                      return (
                        <tr key={p.pick_id} className="border-b border-[#141C27] align-top">
                          <td className="py-3 pr-3">
                            <p
                              className="text-[11px] text-[#8B9BB0]"
                              style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                            >
                              {wib(p.kickoff_utc)} · <span className="text-sky-300">{p.league_code}</span>
                            </p>
                            <p className="mt-0.5 font-medium text-white">
                              {p.home_team} vs {p.away_team}
                            </p>
                          </td>
                          <td
                            className="py-3 px-2 font-semibold text-white"
                            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                          >
                            {p.final_home_goals == null ? '—' : `${p.final_home_goals}–${p.final_away_goals}`}
                          </td>
                          <td
                            className="py-3 px-2 text-[#E2E8F0]"
                            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                          >
                            {formatMarketSelection(p.market, 'en', p.selection, p.line)}
                          </td>
                          <td
                            className="py-3 px-2"
                            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                          >
                            <span className="font-semibold text-white">{number(p.best_odds)}</span>
                            <span className="block text-[10px] uppercase text-[#64748B]">
                              {p.best_bookmaker}
                            </span>
                          </td>
                          <td
                            className="py-3 px-2 text-[#94A3B8]"
                            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                          >
                            1.00 U
                          </td>
                          <td className="py-3 px-2">
                            <span
                              className={`inline-block rounded border px-2 py-0.5 text-[10px] font-semibold ${outcomeStyle(
                                p.settlement_status
                              )}`}
                              style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                            >
                              {p.settlement_status.replaceAll('_', ' ')}
                            </span>
                          </td>
                          <td
                            className={`py-3 px-2 text-right font-semibold ${
                              pnlVal !== null && pnlVal > 0
                                ? 'text-emerald-400'
                                : pnlVal !== null && pnlVal < 0
                                ? 'text-rose-400'
                                : 'text-[#94A3B8]'
                            }`}
                            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                          >
                            {signedNumber(pnlVal, 2, ' U')}
                          </td>
                          <td
                            className="py-3 px-2 text-right text-sky-300"
                            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                          >
                            {signedNumber(p.clv_pct, 2, '%')}
                          </td>
                          <td className="py-3 pl-2">
                            <SealBadge pick={p} compact />
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>

                <nav
                  className="mt-4 flex items-center justify-between text-xs text-sky-300"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  <div>
                    {page > 0 && (
                      <Link href={`/ledger?page=${page}`} className="hover:underline">
                        ← Previous Page
                      </Link>
                    )}
                  </div>
                  <div>
                    {(page + 1) * 50 < settledTotal && (
                      <Link href={`/ledger?page=${page + 2}`} className="hover:underline">
                        Next Page →
                      </Link>
                    )}
                  </div>
                </nav>
              </>
            ) : (
              <p className="py-6 text-center text-xs text-[#64748B]">
                No settled predictions yet. Check{' '}
                <Link href="/picks/upcoming" className="text-sky-300 underline">
                  Upcoming High Confidence Picks
                </Link>{' '}
                for sealed fixtures currently awaiting kickoff.
              </p>
            )}
          </section>
        </>
      ) : (
        auditPreview && (
          /* Secondary Tab: Verified 2023-2026 Walk-Forward Audit (Clearly Separated from Live PnL) */
          <div className="space-y-6">
            <div className="rounded-lg border border-amber-400/30 bg-amber-400/5 p-4 text-xs text-amber-200">
              <div className="flex items-start gap-2.5">
                <Database className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                <div>
                  <strong className="font-semibold">
                    Out-of-Sample Walk-Forward Audit Benchmark (NOT Live Forward PnL)
                  </strong>
                  <p className="mt-1 text-amber-100/80">
                    Computed strictly out-of-sample across {auditPreview.totalOosMatches.toLocaleString()}{' '}
                    historical matches (`2324`–`2627`, {auditPreview.sharpCloseCoveragePct.toFixed(2)}% unified
                    sharp-close coverage, 1,000x weekly block-bootstrap, FeedOutlierGuard EV ≤ +15%). Supabase
                    Archive Run ID: <code className="text-amber-300">{auditPreview.backtestRunId}</code>.
                  </p>
                </div>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  OOS FLAT YIELD (M4 OPEN)
                </p>
                <p
                  className="mt-2 text-3xl font-semibold text-emerald-400 font-tabular"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  +{auditPreview.headlineStrategy.flatYieldPct.toFixed(2)}%
                </p>
                <p className="mt-1 text-xs text-[#6E7D91]">
                  95% CI [+{auditPreview.headlineStrategy.yieldCi95[0].toFixed(2)}%, +
                  {auditPreview.headlineStrategy.yieldCi95[1].toFixed(2)}%] · p ={' '}
                  {auditPreview.headlineStrategy.pValue.toFixed(4)}
                </p>
              </div>

              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  OOS SAMPLE & MEAN CLV
                </p>
                <p
                  className="mt-2 text-3xl font-semibold text-white font-tabular"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  {auditPreview.headlineStrategy.bets.toLocaleString()}
                </p>
                <p className="mt-1 text-xs text-sky-300">
                  Mean CLV +{auditPreview.headlineStrategy.meanClvPct.toFixed(2)}%
                </p>
              </div>

              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  0.25X KELLY GROWTH
                </p>
                <p
                  className="mt-2 text-3xl font-semibold text-emerald-300 font-tabular"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  +{auditPreview.headlineStrategy.kellyGrowthPct.toFixed(2)}%
                </p>
                <p className="mt-1 text-xs text-[#6E7D91]">
                  Weekly Sharpe {auditPreview.headlineStrategy.sharpeWeekly.toFixed(2)}
                </p>
              </div>

              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#7D8DA3]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  SEASONAL STABILITY
                </p>
                <p
                  className="mt-2 text-3xl font-semibold text-emerald-400 font-tabular"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  4 / 4
                </p>
                <p className="mt-1 text-xs text-[#6E7D91]">Positive yield & CLV every OOS season</p>
              </div>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <section className={`${desk} overflow-x-auto`}>
                <h3
                  className="mb-3 text-base font-semibold text-white"
                  style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
                >
                  4-Season Expanding Walk-Forward Stability (`2324`–`2627`)
                </h3>
                <table
                  className="w-full text-left text-xs"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  <thead className="border-b border-[#1A2332] text-[10px] uppercase text-[#64748B]">
                    <tr>
                      <th className="py-2">Season</th>
                      <th className="py-2 text-right">Bets</th>
                      <th className="py-2 text-right">Mean CLV</th>
                      <th className="py-2 text-right">Flat Yield</th>
                      <th className="py-2 text-right">p-val</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditPreview.seasons.map((s) => (
                      <tr key={s.seasonCode} className="border-b border-[#141C27]">
                        <td className="py-2.5 text-white">{s.seasonCode}</td>
                        <td className="py-2.5 text-right">{s.bets}</td>
                        <td className="py-2.5 text-right text-sky-300">
                          {signedNumber(s.meanClvPct, 2, '%')}
                        </td>
                        <td className="py-2.5 text-right font-semibold text-emerald-400">
                          {signedNumber(s.flatYieldPct, 2, '%')}
                        </td>
                        <td className="py-2.5 text-right text-[#94A3B8]">{s.pValue.toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>

              <section className={`${desk} overflow-x-auto`}>
                <h3
                  className="mb-3 text-base font-semibold text-white"
                  style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
                >
                  Aggregate Market Go / No-Go Matrix (`market_max_open`)
                </h3>
                <table
                  className="w-full text-left text-xs"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  <thead className="border-b border-[#1A2332] text-[10px] uppercase text-[#64748B]">
                    <tr>
                      <th className="py-2">Strategy · Market</th>
                      <th className="py-2 text-right">Bets</th>
                      <th className="py-2 text-right">CLV</th>
                      <th className="py-2 text-right">Yield</th>
                      <th className="py-2 text-right">Verdict</th>
                    </tr>
                  </thead>
                  <tbody>
                    {auditPreview.marketVerdicts.map((v) => (
                      <tr key={`${v.strategy}:${v.market}`} className="border-b border-[#141C27]">
                        <td className="py-2.5 text-white">
                          {v.strategy === 'M4_TopDown_SharpOpen' ? 'M4 Open' : 'M3 Hybrid'} · {formatMarketLabel(v.market)}
                        </td>
                        <td className="py-2.5 text-right">{v.bets}</td>
                        <td className="py-2.5 text-right text-sky-300">
                          {signedNumber(v.meanClvPct, 2, '%')}
                        </td>
                        <td
                          className={`py-2.5 text-right font-semibold ${
                            v.flatYieldPct > 0 ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {signedNumber(v.flatYieldPct, 2, '%')}
                        </td>
                        <td className="py-2.5 text-right">
                          <span
                            className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                              v.verdict === 'GO'
                                ? 'bg-emerald-500/15 text-emerald-300'
                                : v.verdict === 'PILOT_WATCHLIST'
                                ? 'bg-amber-400/15 text-amber-300'
                                : 'bg-rose-500/15 text-rose-300'
                            }`}
                          >
                            {v.verdict === 'GO' && <CheckCircle2 className="h-3 w-3" />}
                            {v.verdict}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>
            </div>
          </div>
        )
      )}
    </div>
  );
}
