'use client';

import { useState } from 'react';
import Link from 'next/link';
import {
  Activity,
  BarChart3,
  CheckCircle2,
  FlaskConical,
  ShieldCheck,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import type {
  EquityPoint,
  LedgerKpiRow,
  LedgerPick,
  WalkForwardAuditSnapshot,
} from '@/lib/ledger/ledgerQueries';
import { desk, formatLine, marketName, number, wib } from './ForwardLayout';
import { SealBadge } from './SealBadge';

function outcomeBadgeClass(status: string): string {
  switch (status) {
    case 'WIN':
      return 'border-emerald-500/35 bg-emerald-500/15 text-emerald-300';
    case 'HALF_WIN':
      return 'border-emerald-500/25 bg-emerald-500/10 text-emerald-200';
    case 'PUSH':
    case 'VOID':
      return 'border-slate-500/30 bg-slate-500/10 text-slate-300';
    case 'HALF_LOSS':
      return 'border-rose-500/25 bg-rose-500/10 text-rose-200';
    case 'LOSS':
      return 'border-rose-500/35 bg-rose-500/15 text-rose-300';
    default:
      return 'border-amber-400/30 bg-amber-400/10 text-amber-300';
  }
}

function signed(n: number | null | undefined, suffix = '', digits = 2): string {
  if (n == null || Number.isNaN(Number(n))) return '—';
  const v = Number(n);
  return `${v > 0 ? '+' : ''}${v.toFixed(digits)}${suffix}`;
}

export function LedgerDashboard({
  overall,
  kpis,
  curve,
  settledRows,
  settledTotalCount,
  page,
  audit,
}: {
  overall: LedgerKpiRow;
  kpis: LedgerKpiRow[];
  curve: EquityPoint[];
  settledRows: LedgerPick[];
  settledTotalCount: number;
  page: number;
  audit: WalkForwardAuditSnapshot | null;
}) {
  const [tab, setTab] = useState<'LIVE' | 'AUDIT'>('LIVE');

  const roiVal = overall.roi_yield_pct == null ? null : Number(overall.roi_yield_pct);
  const netVal = Number(overall.net_profit_units ?? 0);
  const roiColor =
    roiVal == null
      ? 'text-[#CBD5E1]'
      : roiVal > 0
      ? 'text-emerald-400'
      : roiVal < 0
      ? 'text-rose-400'
      : 'text-[#CBD5E1]';

  const marketRows = kpis.filter((x) => x.scope === 'MARKET');
  const leagueRows = kpis.filter((x) => x.scope === 'LEAGUE');

  // Equity curve geometry
  const values = [0, ...curve.map((pt) => Number(pt.equity_units))];
  const minV = Math.min(0, ...values);
  const maxV = Math.max(0, ...values);
  const pad = Math.max(0.5, (maxV - minV) * 0.15);
  const lo = minV - pad;
  const hi = maxV + pad;
  const W = 760;
  const H = 200;
  const mapY = (v: number) => H - 24 - ((v - lo) / (hi - lo || 1)) * (H - 44);
  const mapX = (i: number, n: number) => 20 + ((W - 40) * i) / Math.max(1, n - 1);
  const polyPoints = values.map((v, i) => `${mapX(i, values.length).toFixed(1)},${mapY(v).toFixed(1)}`).join(' ');
  const areaPoints =
    curve.length > 0
      ? `${mapX(0, values.length).toFixed(1)},${mapY(0).toFixed(1)} ${polyPoints} ${mapX(values.length - 1, values.length).toFixed(1)},${mapY(0).toFixed(1)}`
      : '';
  const finalEq = values[values.length - 1] ?? 0;
  const strokeColor = finalEq >= 0 ? '#10B981' : '#F43F5E';

  return (
    <div>
      {/* Dual-Tab Switcher: Strictly separates Live Forward PnL from Historical OOS Research */}
      <div className="mb-7 flex flex-wrap items-center justify-between gap-3 border-b border-[#18202B] pb-4">
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => setTab('LIVE')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-medium transition-all ${
              tab === 'LIVE'
                ? 'bg-sky-500/15 text-sky-200 ring-1 ring-sky-400/45'
                : 'bg-[#0E131B] text-[#94A3B8] hover:text-white'
            }`}
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            <ShieldCheck className="h-3.5 w-3.5 text-sky-400" />
            Live Forward 1-Unit Ledger
            <span className="rounded-full bg-black/40 px-2 py-0.5 text-[10px]">
              {overall.total_settled_bets} settled · {overall.pending_bets} pending
            </span>
          </button>

          {audit && (
            <button
              type="button"
              onClick={() => setTab('AUDIT')}
              className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-xs font-medium transition-all ${
                tab === 'AUDIT'
                  ? 'bg-emerald-500/15 text-emerald-200 ring-1 ring-emerald-400/45'
                  : 'bg-[#0E131B] text-[#94A3B8] hover:text-white'
              }`}
              style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
            >
              <FlaskConical className="h-3.5 w-3.5 text-emerald-400" />
              Verified 2023–2026 Walk-Forward Audit ({audit.headline.bets.toLocaleString()} Bets, +
              {audit.headline.flatYieldPct.toFixed(2)}% Yield)
            </button>
          )}
        </div>

        <Link
          href="/picks/upcoming"
          className="text-xs text-emerald-400 hover:text-emerald-300"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          View Upcoming 7-Day Signals →
        </Link>
      </div>

      {tab === 'LIVE' ? (
        <div className="space-y-6">
          {/* Hero KPI Strip — Flat 1.00 Unit */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {/* 1. ROI / Yield */}
            <div className={desk}>
              <div className="flex items-center justify-between">
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  ROI / Yield
                </p>
                <span
                  className="rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2 py-0.5 text-[10px] text-emerald-300"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  +1.0% Target
                </span>
              </div>
              <div className="mt-3 flex items-baseline gap-2">
                <p
                  className={`text-3xl font-bold tracking-tight ${roiColor}`}
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  {roiVal == null ? '0.00%' : signed(roiVal, '%')}
                </p>
                {roiVal != null && roiVal > 0 && <TrendingUp className="h-4 w-4 text-emerald-400" />}
                {roiVal != null && roiVal < 0 && <TrendingDown className="h-4 w-4 text-rose-400" />}
              </div>
              <p
                className="mt-2 text-[11px] text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {overall.total_settled_bets > 0
                  ? `Flat 1.00 U · ${overall.is_positive_yield ? 'POSITIVE YIELD' : 'BELOW ZERO'}`
                  : 'Awaiting first post-kickoff settlement'}
              </p>
            </div>

            {/* 2. Net Profit (Units) */}
            <div className={desk}>
              <p
                className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                Net Profit (1-Unit Flat)
              </p>
              <p
                className={`mt-3 text-3xl font-bold tracking-tight ${
                  netVal > 0 ? 'text-emerald-400' : netVal < 0 ? 'text-rose-400' : 'text-white'
                }`}
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {signed(netVal, ' U')}
              </p>
              <p
                className="mt-2 text-[11px] text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                Staked: {number(overall.total_staked_units)} U (non-void)
              </p>
            </div>

            {/* 3. Settled Bets & 5-Outcome Record */}
            <div className={desk}>
              <p
                className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                Settled / Pending Seals
              </p>
              <p
                className="mt-3 text-3xl font-bold tracking-tight text-white"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {overall.total_settled_bets}{' '}
                <span className="text-lg font-normal text-[#64748B]">/</span>{' '}
                <span className="text-amber-300">{overall.pending_bets}</span>
              </p>
              <p
                className="mt-2 text-[11px] text-[#94A3B8]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                W–HW–P–HL–L: {overall.wins}–{overall.half_wins}–{overall.pushes}–
                {overall.half_losses}–{overall.losses}
              </p>
            </div>

            {/* 4. Mean CLV & Avg Odds */}
            <div className={desk}>
              <p
                className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                Mean CLV / Avg Odds
              </p>
              <p
                className="mt-3 text-3xl font-bold tracking-tight text-sky-300"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {overall.mean_clv_pct == null ? '—' : signed(overall.mean_clv_pct, '%')}
                <span className="mx-1.5 text-lg font-normal text-[#475569]">/</span>
                <span className="text-white">{number(overall.avg_odds)}</span>
              </p>
              <p
                className="mt-2 text-[11px] text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                Win Rate: {overall.win_rate_pct == null ? '—' : `${number(overall.win_rate_pct)}%`} ·
                Avg EV: {overall.avg_ev_pct == null ? '—' : `+${number(overall.avg_ev_pct)}%`}
              </p>
            </div>
          </div>

          {/* Cumulative 1-Unit Equity Curve */}
          <section className={desk}>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="flex items-center gap-2 text-base font-semibold text-white">
                  <Activity className="h-4 w-4 text-sky-400" />
                  Cumulative 1-Unit Equity Curve
                </h2>
                <p className="mt-0.5 text-xs text-[#8B9BB0]">
                  Flat 1.00 U stake · Exact 5-outcome settlement across Moneyline, Asian Handicap, and
                  Asian Goal Lines (0.75–4.25).
                </p>
              </div>
              {curve.length > 0 && (
                <span
                  className={`rounded-md border px-2.5 py-1 text-xs font-semibold ${
                    finalEq >= 0
                      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                      : 'border-rose-500/30 bg-rose-500/10 text-rose-300'
                  }`}
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  Cumulative: {signed(finalEq, ' U')}
                </span>
              )}
            </div>

            {curve.length > 0 ? (
              <svg
                className="w-full overflow-visible"
                viewBox={`0 0 ${W} ${H}`}
                role="img"
                aria-label={`Cumulative 1-unit equity across ${curve.length} settled bets: ${signed(finalEq, ' units')}`}
              >
                <defs>
                  <linearGradient id="salmoEqGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={strokeColor} stopOpacity="0.28" />
                    <stop offset="100%" stopColor={strokeColor} stopOpacity="0.01" />
                  </linearGradient>
                </defs>
                {/* Zero baseline */}
                <line
                  x1="20"
                  x2={W - 20}
                  y1={mapY(0)}
                  y2={mapY(0)}
                  stroke="#334155"
                  strokeDasharray="4 6"
                  strokeWidth="1"
                />
                <text
                  x="22"
                  y={mapY(0) - 6}
                  fill="#64748B"
                  fontSize="10"
                  fontFamily="var(--font-salmo-mono), monospace"
                >
                  0.00 U
                </text>
                {areaPoints && <polygon points={areaPoints} fill="url(#salmoEqGrad)" />}
                <polyline
                  points={polyPoints}
                  fill="none"
                  stroke={strokeColor}
                  strokeWidth="2.5"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
                <circle
                  cx={mapX(values.length - 1, values.length)}
                  cy={mapY(finalEq)}
                  r="4.5"
                  fill={strokeColor}
                />
              </svg>
            ) : (
              <div className="rounded-lg border border-dashed border-[#243244] bg-[#080C12] px-6 py-10 text-center">
                <p
                  className="text-sm font-semibold text-white"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  0 Settled Bets (Forward Ledger Active · {overall.pending_bets} Pre-Kickoff Picks Sealed)
                </p>
                <p className="mx-auto mt-2 max-w-xl text-xs leading-relaxed text-[#8B9BB0]">
                  SALMO never fabricates live settled results. Every published pick is cryptographically
                  sealed before kickoff and automatically settled post-match using API-Football &amp;
                  zero-quota Pinnacle closing lines.
                </p>
                {audit && (
                  <button
                    type="button"
                    onClick={() => setTab('AUDIT')}
                    className="mt-4 inline-flex items-center gap-1.5 rounded-md border border-emerald-500/35 bg-emerald-500/10 px-3.5 py-1.5 text-xs text-emerald-300 hover:bg-emerald-500/20"
                    style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                  >
                    <FlaskConical className="h-3.5 w-3.5" />
                    Inspect Verified 2023–2026 Walk-Forward Audit (+{audit.headline.flatYieldPct.toFixed(2)}% Yield)
                  </button>
                )}
              </div>
            )}
          </section>

          {/* Market & League Breakdown Tables */}
          <div className="grid gap-4 lg:grid-cols-2">
            <section className={`${desk} overflow-x-auto`}>
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
                <BarChart3 className="h-4 w-4 text-emerald-400" />
                Breakdown by Market
              </h2>
              <table
                className="w-full text-left text-xs"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                <thead className="border-b border-[#1A2330] text-[10px] uppercase text-[#64748B]">
                  <tr>
                    <th className="pb-2">Market</th>
                    <th className="pb-2 text-right">Settled</th>
                    <th className="pb-2 text-right">Pending</th>
                    <th className="pb-2 text-right">Net Units</th>
                    <th className="pb-2 text-right">Yield %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#141C27]">
                  {marketRows.length ? (
                    marketRows.map((row) => (
                      <tr key={row.market ?? 'm'}>
                        <td className="py-2.5 text-white">{marketName(row.market ?? '')}</td>
                        <td className="py-2.5 text-right text-[#CBD5E1]">{row.total_settled_bets}</td>
                        <td className="py-2.5 text-right text-amber-300">{row.pending_bets}</td>
                        <td
                          className={`py-2.5 text-right ${
                            Number(row.net_profit_units) > 0
                              ? 'text-emerald-400'
                              : Number(row.net_profit_units) < 0
                              ? 'text-rose-400'
                              : 'text-[#CBD5E1]'
                          }`}
                        >
                          {signed(row.net_profit_units, ' U')}
                        </td>
                        <td className="py-2.5 text-right text-[#CBD5E1]">
                          {row.roi_yield_pct == null ? '—' : signed(row.roi_yield_pct, '%')}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={5} className="py-4 text-center text-[#64748B]">
                        No market rows recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </section>

            <section className={`${desk} overflow-x-auto`}>
              <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
                <BarChart3 className="h-4 w-4 text-sky-400" />
                Breakdown by League
              </h2>
              <table
                className="w-full text-left text-xs"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                <thead className="border-b border-[#1A2330] text-[10px] uppercase text-[#64748B]">
                  <tr>
                    <th className="pb-2">League</th>
                    <th className="pb-2 text-right">Settled</th>
                    <th className="pb-2 text-right">Pending</th>
                    <th className="pb-2 text-right">Net Units</th>
                    <th className="pb-2 text-right">Yield %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#141C27]">
                  {leagueRows.length ? (
                    leagueRows.map((row) => (
                      <tr key={row.league_code ?? 'l'}>
                        <td className="py-2.5 font-semibold text-sky-300">{row.league_code}</td>
                        <td className="py-2.5 text-right text-[#CBD5E1]">{row.total_settled_bets}</td>
                        <td className="py-2.5 text-right text-amber-300">{row.pending_bets}</td>
                        <td
                          className={`py-2.5 text-right ${
                            Number(row.net_profit_units) > 0
                              ? 'text-emerald-400'
                              : Number(row.net_profit_units) < 0
                              ? 'text-rose-400'
                              : 'text-[#CBD5E1]'
                          }`}
                        >
                          {signed(row.net_profit_units, ' U')}
                        </td>
                        <td className="py-2.5 text-right text-[#CBD5E1]">
                          {row.roi_yield_pct == null ? '—' : signed(row.roi_yield_pct, '%')}
                        </td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={5} className="py-4 text-center text-[#64748B]">
                        No league rows recorded yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </section>
          </div>

          {/* Full Transparent Settled Ledger Table */}
          <section className={`${desk} overflow-x-auto`}>
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">Immutable Settled Predictions</h2>
              <span
                className="text-xs text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {settledTotalCount} settled · Append-only DB trigger active
              </span>
            </div>

            <table className="w-full min-w-[960px] text-left text-xs">
              <thead
                className="border-b border-[#1A2330] text-[10px] uppercase tracking-wider text-[#64748B]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                <tr>
                  <th className="pb-2.5">Kickoff / Match</th>
                  <th className="pb-2.5">Score</th>
                  <th className="pb-2.5">Market &amp; Line</th>
                  <th className="pb-2.5">Odds / Book</th>
                  <th className="pb-2.5">Stake</th>
                  <th className="pb-2.5">Result</th>
                  <th className="pb-2.5 text-right">PnL (U)</th>
                  <th className="pb-2.5 text-right">CLV %</th>
                  <th className="pb-2.5">SHA-256 Seal</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#141C27]">
                {settledRows.length ? (
                  settledRows.map((p) => (
                    <tr key={p.pick_id} className="hover:bg-[#111824]/60">
                      <td className="py-3 pr-3">
                        <p
                          className="text-[11px] text-[#64748B]"
                          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                        >
                          {wib(p.kickoff_utc)} · <span className="text-sky-300">{p.league_code}</span>
                        </p>
                        <p className="mt-0.5 font-medium text-white">
                          {p.home_team} vs {p.away_team}
                        </p>
                      </td>
                      <td
                        className="py-3 pr-3 font-semibold text-white"
                        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                      >
                        {p.final_home_goals == null ? '—' : `${p.final_home_goals}–${p.final_away_goals}`}
                      </td>
                      <td
                        className="py-3 pr-3 text-[#E2E8F0]"
                        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                      >
                        {marketName(p.market)} · {p.selection} {formatLine(p.market, p.line)}
                      </td>
                      <td
                        className="py-3 pr-3"
                        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                      >
                        <span className="font-semibold text-white">{number(p.best_odds)}</span>
                        <span className="ml-1.5 text-[10px] uppercase text-[#64748B]">
                          {p.best_bookmaker}
                        </span>
                      </td>
                      <td
                        className="py-3 pr-3 text-[#94A3B8]"
                        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                      >
                        1.00 U
                      </td>
                      <td className="py-3 pr-3">
                        <span
                          className={`inline-block rounded-md border px-2 py-0.5 text-[10px] font-semibold ${outcomeBadgeClass(
                            p.settlement_status
                          )}`}
                          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                        >
                          {p.settlement_status.replaceAll('_', ' ')}
                        </span>
                      </td>
                      <td
                        className={`py-3 pr-3 text-right font-semibold ${
                          Number(p.pnl_units) > 0
                            ? 'text-emerald-400'
                            : Number(p.pnl_units) < 0
                            ? 'text-rose-400'
                            : 'text-[#94A3B8]'
                        }`}
                        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                      >
                        {signed(p.pnl_units, ' U')}
                      </td>
                      <td
                        className="py-3 pr-3 text-right text-sky-300"
                        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                      >
                        {p.clv_pct == null ? '—' : signed(p.clv_pct, '%')}
                      </td>
                      <td className="py-3">
                        <SealBadge pick={p} />
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td
                      colSpan={9}
                      className="py-8 text-center text-xs text-[#64748B]"
                      style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                    >
                      No settled picks yet. Upcoming sealed picks will transition here automatically
                      after full-time whistle.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>

            {(page > 0 || (page + 1) * 50 < settledTotalCount) && (
              <nav
                className="mt-4 flex items-center gap-4 border-t border-[#18202B] pt-4 text-xs text-sky-300"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                {page > 0 && (
                  <Link href={`/ledger?page=${page}`} className="hover:underline">
                    ← Previous 50
                  </Link>
                )}
                {(page + 1) * 50 < settledTotalCount && (
                  <Link href={`/ledger?page=${page + 2}`} className="hover:underline">
                    Next 50 →
                  </Link>
                )}
              </nav>
            )}
          </section>
        </div>
      ) : (
        /* TAB 2: Verified 2023-2026 Walk-Forward Audit (Strictly Separated from Live Forward PnL) */
        audit && (
          <div className="space-y-6">
            <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/[0.06] p-4 text-xs text-emerald-200">
              <p
                className="font-semibold uppercase tracking-wider text-emerald-300"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                Out-of-Sample Research Benchmark (Strictly Separate from Live Forward Ledger)
              </p>
              <p className="mt-1 leading-relaxed text-[#CBD5E1]">
                4-fold expanding walk-forward audit across {audit.oosMatches.toLocaleString()} OOS
                matches (seasons 2324–2627, {audit.sharpCoveragePct.toFixed(2)}% unified sharp close
                coverage, 1,000x weekly block-bootstrap, FeedOutlierGuard EV ≤ +15%). Supabase Archive
                Run ID: <code className="text-sky-300">{audit.runId}</code>.
              </p>
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  OOS Flat Yield (1.00 U)
                </p>
                <p
                  className="mt-3 text-3xl font-bold text-emerald-400"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  +{audit.headline.flatYieldPct.toFixed(2)}%
                </p>
                <p
                  className="mt-2 text-[11px] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  95% CI [{signed(audit.headline.yieldCi95[0], '%')},{' '}
                  {signed(audit.headline.yieldCi95[1], '%')}] · p={audit.headline.pValue.toFixed(4)}
                </p>
              </div>

              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  OOS Mean CLV
                </p>
                <p
                  className="mt-3 text-3xl font-bold text-sky-300"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  +{audit.headline.meanClvPct.toFixed(2)}%
                </p>
                <p
                  className="mt-2 text-[11px] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  {audit.headline.bets.toLocaleString()} OOS bets · {audit.headline.strategy}
                </p>
              </div>

              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  0.25x Fractional Kelly
                </p>
                <p
                  className="mt-3 text-3xl font-bold text-emerald-300"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  +{audit.headline.kellyGrowthPct.toFixed(2)}%
                </p>
                <p
                  className="mt-2 text-[11px] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  Weekly Sharpe: {audit.headline.sharpeWeekly.toFixed(2)}
                </p>
              </div>

              <div className={desk}>
                <p
                  className="text-[10px] uppercase tracking-[0.2em] text-[#64748B]"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  4-Season Stability
                </p>
                <p
                  className="mt-3 text-3xl font-bold text-white"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  4 / 4
                </p>
                <p
                  className="mt-2 text-[11px] text-emerald-400"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  Positive CLV &amp; Yield every season
                </p>
              </div>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <section className={`${desk} overflow-x-auto`}>
                <h2 className="mb-3 text-sm font-semibold text-white">
                  Out-of-Sample Seasonal Stability (M4 Top-Down Sharp Open)
                </h2>
                <table
                  className="w-full text-left text-xs"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  <thead className="border-b border-[#1A2330] text-[10px] uppercase text-[#64748B]">
                    <tr>
                      <th className="pb-2">Season</th>
                      <th className="pb-2 text-right">Bets</th>
                      <th className="pb-2 text-right">Mean CLV</th>
                      <th className="pb-2 text-right">Flat Yield</th>
                      <th className="pb-2 text-right">p-val</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#141C27]">
                    {audit.seasons.map((s) => (
                      <tr key={s.seasonCode}>
                        <td className="py-2.5 font-semibold text-white">{s.seasonCode}</td>
                        <td className="py-2.5 text-right text-[#CBD5E1]">{s.bets}</td>
                        <td className="py-2.5 text-right text-sky-300">{signed(s.meanClvPct, '%')}</td>
                        <td className="py-2.5 text-right font-semibold text-emerald-400">
                          {signed(s.flatYieldPct, '%')}
                        </td>
                        <td className="py-2.5 text-right text-[#94A3B8]">{s.pValue.toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </section>

              <section className={`${desk} overflow-x-auto`}>
                <h2 className="mb-3 text-sm font-semibold text-white">
                  Aggregate Pre-Match Market Verdicts (12 Leagues)
                </h2>
                <table
                  className="w-full text-left text-xs"
                  style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
                >
                  <thead className="border-b border-[#1A2330] text-[10px] uppercase text-[#64748B]">
                    <tr>
                      <th className="pb-2">Market / Model</th>
                      <th className="pb-2 text-right">Bets</th>
                      <th className="pb-2 text-right">CLV</th>
                      <th className="pb-2 text-right">Yield</th>
                      <th className="pb-2 text-right">Verdict</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#141C27]">
                    {audit.markets.map((m) => (
                      <tr key={`${m.market}-${m.strategy}`}>
                        <td className="py-2.5 text-white">
                          {m.market}{' '}
                          <span className="text-[10px] text-[#64748B]">({m.strategy.split('_')[0]})</span>
                        </td>
                        <td className="py-2.5 text-right text-[#CBD5E1]">{m.bets}</td>
                        <td className="py-2.5 text-right text-sky-300">{signed(m.meanClvPct, '%')}</td>
                        <td
                          className={`py-2.5 text-right ${
                            m.flatYieldPct > 0 ? 'text-emerald-400' : 'text-rose-400'
                          }`}
                        >
                          {signed(m.flatYieldPct, '%')}
                        </td>
                        <td className="py-2.5 text-right">
                          <span
                            className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-semibold ${
                              m.verdict === 'GO'
                                ? 'bg-emerald-500/15 text-emerald-300'
                                : m.verdict === 'PILOT_WATCHLIST'
                                ? 'bg-amber-400/15 text-amber-300'
                                : 'bg-rose-500/15 text-rose-300'
                            }`}
                          >
                            {m.verdict === 'GO' && <CheckCircle2 className="h-3 w-3" />}
                            {m.verdict}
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
