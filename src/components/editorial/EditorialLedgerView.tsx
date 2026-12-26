'use client';

import { formatMarketLabel } from '@/lib/markets/marketLabels';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { useState } from 'react';
import Link from 'next/link';
import { Activity, BarChart3, CheckCircle2, ShieldCheck, X } from 'lucide-react';
import type {
  ClvBenchmarkSummary,
  EquityPoint,
  LedgerKpi,
  LedgerPick,
  WalkForwardAuditPreview,
} from '@/lib/ledger/ledgerQueries';
import { buildMatchSlug } from '@/lib/ledger/matchSlug';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { formatOdds } from '@/lib/odds/formatOdds';
import { isPocketPilotWatchlist } from '@/lib/archive/edgePolicyConfig';
import { useEditorial } from './EditorialContext';
import { ForwardTrackRecord } from './ForwardTrackRecord';
import { LeadCaptureCard } from './LeadCaptureCard';
import { SettledLedgerRows } from '../ledger/SettledLedgerRows';
import { TermTooltip } from './TermTooltip';
import { ThirdPartyMirrorsStrip } from './ThirdPartyMirrorsStrip';
import { MONETIZATION_ENABLED } from '@/config/entitlements';
import { ClvFirstSummary } from './ClvFirstSummary';
import type { RoiUncertainty } from '@/lib/ledger/uncertainty';

function fmtSigned(v: number | null | undefined, digits = 2, suffix = ''): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  const n = Number(v);
  return `${n > 0 ? '+' : ''}${n.toFixed(digits)}${suffix}`;
}

function fmtUnsigned(v: number | null | undefined, digits = 2, suffix = ''): string {
  if (v === null || v === undefined || Number.isNaN(Number(v))) return '—';
  return `${Number(v).toFixed(digits)}${suffix}`;
}

export function EditorialLedgerView({
  locale,
  dict,
  overall,
  byMarket,
  byLeague,
  curve,
  settledRows,
  auditPreview,
  clvBenchmarks,
  roiUncertainty,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  overall: LedgerKpi;
  byMarket: LedgerKpi[];
  byLeague: LedgerKpi[];
  curve: EquityPoint[];
  settledRows: LedgerPick[];
  auditPreview: WalkForwardAuditPreview | null;
  clvBenchmarks: ClvBenchmarkSummary | null;
  roiUncertainty?: RoiUncertainty;
}) {
  const { oddsFormat, pricing } = useEditorial();
  const [tab, setTab] = useState<'LIVE' | 'AUDIT'>('LIVE');
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  const [stickyDismissed, setStickyDismissed] = useState(false);

  const roi = overall.roi_yield_pct == null ? null : Number(overall.roi_yield_pct);
  const netU = Number(overall.net_profit_units ?? 0);

  // Interactive SVG Equity Curve (Terracotta Line + Warm Hairline Grid)
  const pointsData = [
    { label: 'Start', pnl: 0, equity: 0 },
    ...curve.map((pt, idx) => ({
      label: `Bet #${idx + 1}`,
      pnl: Number(pt.pnl_units),
      equity: Number(pt.equity_units),
    })),
  ];
  const minVal = Math.min(0, ...pointsData.map((p) => p.equity));
  const maxVal = Math.max(1, ...pointsData.map((p) => p.equity));
  const span = Math.max(1, maxVal - minVal);
  const W = 760;
  const H = 220;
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

  return (
    <div className="space-y-6">
      {/* Unmistakable Sport Scope Switcher (Football Ledger vs isolated Tennis Beta) */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-4 py-2.5">
        <div className="inline-flex flex-wrap items-center gap-1 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-1 font-quant text-xs" aria-label="Sport scope switcher">
          <Link
            href={`/${locale}/ledger`}
            aria-current="page"
            className="rounded-full bg-[var(--accent-terracotta)] px-3.5 py-1 font-semibold text-white shadow-sm"
          >
            {dict.phase11c.footballLedgerActive}
          </Link>
          <Link
            href={`/${locale}/tennis/ledger`}
            className="rounded-full px-3.5 py-1 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
          >
            {dict.phase11c.tennisBetaLink}
          </Link>
        </div>
        <p className="text-xs text-[var(--text-secondary)]">{dict.phase11c.footballScopeNote}</p>
      </div>

      <ClvFirstSummary benchmarks={clvBenchmarks} uncertainty={roiUncertainty} dict={dict} />
      {/* Honest Two-Tab Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex flex-wrap rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          <button
            type="button"
            onClick={() => setTab('LIVE')}
            className={`inline-flex items-center gap-2 rounded-full px-4 py-1.5 transition-colors ${
              tab === 'LIVE'
                ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
          >
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            <span>{dict.ledger.tabLive}</span>
            <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 text-[10px]">
              {overall.total_settled_bets}
            </span>
          </button>

          {auditPreview && (
            <button
              type="button"
              onClick={() => setTab('AUDIT')}
              className={`inline-flex items-center gap-2 rounded-full px-4 py-1.5 transition-colors ${
                tab === 'AUDIT'
                  ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                  : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              <BarChart3 className="h-3.5 w-3.5 text-[var(--quant-positive)]" />
              <span>
                {dict.ledger.tabAudit} ({auditPreview.headlineStrategy.bets.toLocaleString()} · +
                <span translate="no" className="notranslate">{auditPreview.headlineStrategy.flatYieldPct.toFixed(2)}</span>%)
              </span>
            </button>
          )}
        </div>
      </div>

      {tab === 'LIVE' ? (
        <>
          {/* Bento KPI Hero Row */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="bento-card p-5">
              <div className="flex items-center justify-between">
                <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                  {dict.ledger.kpiRoi}
                </p>
                <span className="rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 font-quant text-[10px] text-[var(--text-secondary)]">
                  {dict.ledger.kpiTarget}
                </span>
              </div>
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
                <span translate="no" className="notranslate">{roi === null ? '—' : fmtSigned(roi, 2, '%')}</span>
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                {overall.total_settled_bets > 0
                  ? `${overall.total_staked_units} U staked (1.00 U flat)`
                  : dict.ledger.curveEmptyTitle}
              </p>
              {roiUncertainty?.ci95 && (
                <p className="mt-1.5 font-quant text-[10px] leading-snug text-[var(--text-tertiary)]">
                  {dict.phase11c.ci95Label}: <span translate="no" className="notranslate">{fmtSigned(roiUncertainty.ci95[0], 1, '%')} … {fmtSigned(roiUncertainty.ci95[1], 1, '%')}</span>
                  {roiUncertainty.n < 200 ? ` · ${dict.phase11c.highVarianceAt.replace('{n}', String(roiUncertainty.n))}` : ''}
                </p>
              )}
            </div>

            <div className="bento-card p-5">
              <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                {dict.ledger.kpiNetUnits}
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
                Win Rate: <span translate="no" className="notranslate">{overall.win_rate_pct == null ? '—' : `${Number(overall.win_rate_pct).toFixed(1)}%`}</span>
              </p>
            </div>

            <div className="bento-card p-5">
              <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                {dict.ledger.kpiRecord}
              </p>
              <p className="font-quant mt-2.5 text-3xl font-bold text-[var(--text-primary)]">
                {overall.total_settled_bets}{' '}
                <span className="text-base font-normal text-[var(--text-tertiary)]">/</span>{' '}
                <span className="text-[var(--accent-terracotta)]">{overall.pending_bets}</span>
              </p>
              <p className="font-quant mt-1 text-[11px] text-[var(--text-secondary)]">
                <TermTooltip
                  termId="five-outcome"
                  locale={locale}
                  label={`W ${overall.wins} · HW ${overall.half_wins} · P ${overall.pushes} · HL ${overall.half_losses} · L ${overall.losses}`}
                  glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink}
                />
              </p>
            </div>

            <div className="bento-card p-5">
              <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                <TermTooltip
                  termId="clv"
                  locale={locale}
                  label={dict.ledger.kpiClv}
                  glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink}
                />
              </p>
              <p className="font-quant mt-2.5 text-3xl font-bold text-[var(--text-primary)]">
                <span translate="no" className="notranslate">{fmtSigned(overall.mean_clv_pct, 2, '%')}</span>{' '}
                <span className="text-base font-normal text-[var(--text-tertiary)]">/</span>{' '}
                <span translate="no" className="notranslate">{formatOdds(overall.avg_odds, oddsFormat)}</span>
              </p>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                <strong>PIN</strong> · Pinnacle no-vig close · n = <span translate="no" className="notranslate">{overall.clv_matched_count ?? '—'}</span>/{overall.total_settled_bets} matched
              </p>
              <div className="mt-3 border-t border-[var(--border-hairline)] pt-3 text-xs text-[var(--text-secondary)]">
                <p><strong>BFE</strong> {dict.ledger.bfeSecondary}: <span translate="no" className="notranslate">{fmtSigned(clvBenchmarks?.secondary_bfe_clv.mean_clv_pct, 2, '%')}</span> | {clvBenchmarks?.secondary_bfe_clv.matched_count ?? 0}/{clvBenchmarks?.secondary_bfe_clv.settled_count ?? overall.total_settled_bets} | {dict.ledger.beatClose}: <span translate="no" className="notranslate">{fmtUnsigned(clvBenchmarks?.secondary_bfe_clv.beat_close_pct, 2, '%')}</span></p>
                <p className="mt-1">{dict.ledger.sharpCoverage}: {clvBenchmarks?.sharp_clv_coverage.covered_count ?? 0}/{clvBenchmarks?.sharp_clv_coverage.settled_count ?? overall.total_settled_bets} ({dict.phase11c.uniquePicksNote})</p>
              </div>
            </div>
          </div>

          <ThirdPartyMirrorsStrip variant="ledger" copy={dict.thirdPartyMirrors} />

          {/* Latest Research Note (Football Efficiency & MCP Fair Pricing) */}
          <aside className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#303339] bg-[#1C1E21] px-4 py-3 text-[#ecfff3]">
            <div className="min-w-0 flex-1 space-y-0.5">
              <p className="font-quant text-[10px] font-semibold uppercase tracking-[0.18em] text-[#a8d9c1]">
                {dict.ledger.researchNoteEyebrow}
              </p>
              <p className="font-display text-sm font-bold leading-snug text-[#ecfff3]">
                {dict.ledger.researchNoteTitle}
              </p>
              <p className="text-xs leading-relaxed text-[#c4ddd2]">
                {dict.ledger.researchNoteSummary}
              </p>
            </div>
            <Link
              href={`/${locale}/blog/unified-prediction-market-apis-mcp-fair-pricing`}
              className="shrink-0 whitespace-nowrap rounded-full border border-[#3F434A] bg-[#24272B] px-3.5 py-1.5 font-quant text-xs font-semibold text-[#ecfff3] transition-colors hover:border-[var(--accent-terracotta)] hover:text-white"
            >
              {dict.ledger.researchNoteCta}
            </Link>
          </aside>

          {/* Cumulative 1-Unit Equity Curve (Terracotta Stroke + Hover Tooltip) */}
          <section className="bento-card p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
                {dict.ledger.curveTitle}
              </h2>
              {hovered && (
                <div className="rounded-full bg-[var(--bg-subtle)] px-3 py-1 font-quant text-xs text-[var(--text-primary)]">
                  {hovered.label} · PnL <span translate="no" className="notranslate">{fmtSigned(hovered.pnl, 2, ' U')}</span> · Cum <span translate="no" className="notranslate">{fmtSigned(hovered.equity, 2, ' U')}</span>
                </div>
              )}
            </div>

            {curve.length > 0 ? (
              <div className="mt-4 overflow-x-auto">
                <svg viewBox={`0 0 ${W} ${H}`} className="w-full min-w-[520px]" role="img" aria-label="Equity curve">
                  <defs>
                    <linearGradient id="terracottaArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="var(--accent-terracotta)" stopOpacity="0.22" />
                      <stop offset="100%" stopColor="var(--accent-terracotta)" stopOpacity="0" />
                    </linearGradient>
                  </defs>
                  <line
                    x1={padX}
                    x2={W - padX}
                    y1={zeroY}
                    y2={zeroY}
                    stroke="var(--border-strong)"
                    strokeDasharray="4 4"
                  />
                  {areaD && <path d={areaD} fill="url(#terracottaArea)" />}
                  <path
                    d={pathD}
                    fill="none"
                    stroke="var(--accent-terracotta)"
                    strokeWidth="2.5"
                    strokeLinejoin="round"
                  />
                  {pointsData.map((pt, i) => (
                    <circle
                      key={pt.label}
                      cx={toX(i)}
                      cy={toY(pt.equity)}
                      r={hoverIdx === i ? 5.5 : 3.5}
                      fill="var(--accent-terracotta)"
                      className="cursor-pointer transition-all"
                      onMouseEnter={() => setHoverIdx(i)}
                      onMouseLeave={() => setHoverIdx(null)}
                    />
                  ))}
                </svg>
              </div>
            ) : (
              <div className="mt-4 rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] p-8 text-center">
                <Activity className="mx-auto h-6 w-6 text-[var(--accent-terracotta)]" />
                <p className="font-display mt-3 text-sm font-bold text-[var(--text-primary)]">
                  {dict.ledger.curveEmptyTitle}
                </p>
                <p className="mx-auto mt-1.5 max-w-xl text-xs text-[var(--text-secondary)]">
                  {dict.ledger.curveEmptyDesc}
                </p>
                {auditPreview && (
                  <button
                    type="button"
                    onClick={() => setTab('AUDIT')}
                    className="mt-4 rounded-full bg-[var(--accent-terracotta)] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
                  >
                    {dict.ledger.tabAudit} →
                  </button>
                )}
              </div>
            )}
          </section>

          {/* Inline Weekly Audited Ledger Proof Lead Capture */}
          <LeadCaptureCard locale={locale} dict={dict} sourcePath={`/${locale}/ledger`} intent="weekly_digest" compact />

          {/* Market & League Breakdown */}
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="bento-card overflow-x-auto p-5">
              <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
                {dict.ledger.breakdownMarket}
              </h3>
              {byMarket.length ? (
                <table className="mt-3 w-full text-left font-quant text-xs">
                  <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
                    <tr>
                      <th className="py-2">Market</th>
                      <th className="py-2 text-right">Settled</th>
                      <th className="py-2 text-right">Pending</th>
                      <th className="py-2 text-right">Net U</th>
                      <th className="py-2 text-right">Yield %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {byMarket.map((m) => (
                      <tr key={m.market ?? 'm'}>
                        <td className="py-2.5 pr-3 font-semibold leading-snug text-[var(--text-primary)]">{formatMarketLabel(m.market, locale)}</td>
                        <td className="py-2.5 text-right">{m.total_settled_bets}</td>
                        <td className="py-2.5 text-right text-[var(--accent-terracotta)]">{m.pending_bets}</td>
                        <td className="py-2.5 text-right"><span translate="no" className="notranslate">{fmtSigned(m.net_profit_units, 2)}</span></td>
                        <td className="py-2.5 text-right font-semibold"><span translate="no" className="notranslate">{fmtSigned(m.roi_yield_pct, 2, '%')}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="mt-3 text-xs text-[var(--text-secondary)]">
                  Populates automatically as sealed picks settle post-kickoff.
                </p>
              )}
            </div>

            <div className="bento-card overflow-x-auto p-5">
              <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
                {dict.ledger.breakdownLeague}
              </h3>
              {byLeague.length ? (
                <table className="mt-3 w-full text-left font-quant text-xs">
                  <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
                    <tr>
                      <th className="py-2">League</th>
                      <th className="py-2 text-right">Settled</th>
                      <th className="py-2 text-right">Pending</th>
                      <th className="py-2 text-right">Net U</th>
                      <th className="py-2 text-right">Yield %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {byLeague.map((l) => (
                      <tr key={l.league_code ?? 'l'}>
                        <td className="py-2.5 font-semibold text-[var(--accent-terracotta)]">
                          <span translate="no" className="notranslate">{l.league_code}</span>{' '}
                          <ForwardTrackRecord
                            locale={locale}
                            leagueCode={l.league_code ?? undefined}
                            settled={l.total_settled_bets - l.voids}
                          />
                        </td>
                        <td className="py-2.5 text-right">{l.total_settled_bets}</td>
                        <td className="py-2.5 text-right">{l.pending_bets}</td>
                        <td className="py-2.5 text-right"><span translate="no" className="notranslate">{fmtSigned(l.net_profit_units, 2)}</span></td>
                        <td className="py-2.5 text-right font-semibold"><span translate="no" className="notranslate">{fmtSigned(l.roi_yield_pct, 2, '%')}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="mt-3 text-xs text-[var(--text-secondary)]">
                  Populates automatically across all 10 active leagues as matches finish.
                </p>
              )}
            </div>
          </div>

          {/* Transparent Settled & Sealed Pending Ledger Table */}
          <section className="bento-card min-w-0 p-4 sm:p-5">
            <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
              {dict.ledger.tableTitle} ({settledRows.length} Settled)
            </h3>
            <SettledLedgerRows rows={settledRows} locale={locale} dict={dict} oddsFormat={oddsFormat} />
          </section>
        </>
      ) : (
        auditPreview && (
          <div className="space-y-6">
            <div className="rounded-xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] p-4 text-xs text-[var(--text-primary)]">
              <strong>Verified Out-of-Sample Walk-Forward Audit (Separated from Live Forward PnL)</strong> —{' '}
              {auditPreview.totalOosMatches.toLocaleString()} OOS matches (`2324`–`2627`),{' '}
              <span translate="no" className="notranslate">{auditPreview.sharpCloseCoveragePct.toFixed(2)}</span>% unified sharp-close coverage, 1,000x weekly
              block-bootstrap. Supabase Run ID:{' '}
              <code className="font-quant text-[var(--accent-terracotta)]">{auditPreview.backtestRunId}</code>.
            </div>

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <div className="bento-card p-5">
                <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">OOS Flat Yield</p>
                <p className="font-quant mt-2 text-3xl font-bold text-[var(--quant-positive)]">
                  +<span translate="no" className="notranslate">{auditPreview.headlineStrategy.flatYieldPct.toFixed(2)}</span>%
                </p>
                <p className="font-quant mt-1 text-[11px] text-[var(--text-secondary)]">
                  p = <span translate="no" className="notranslate">{auditPreview.headlineStrategy.pValue.toFixed(4)}</span>
                </p>
              </div>
              <div className="bento-card p-5">
                <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Audited Bets</p>
                <p className="font-quant mt-2 text-3xl font-bold text-[var(--text-primary)]">
                  {auditPreview.headlineStrategy.bets.toLocaleString()}
                </p>
                <p className="font-quant mt-1 text-[11px] text-[var(--quant-positive)]">
                  Mean CLV +<span translate="no" className="notranslate">{auditPreview.headlineStrategy.meanClvPct.toFixed(2)}</span>%
                </p>
              </div>
              <div className="bento-card p-5">
                <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">0.25x Kelly Growth</p>
                <p className="font-quant mt-2 text-3xl font-bold text-[var(--quant-positive)]">
                  +<span translate="no" className="notranslate">{auditPreview.headlineStrategy.kellyGrowthPct.toFixed(2)}</span>%
                </p>
                <p className="font-quant mt-1 text-[11px] text-[var(--text-secondary)]">
                  Sharpe <span translate="no" className="notranslate">{auditPreview.headlineStrategy.sharpeWeekly.toFixed(2)}</span>
                </p>
              </div>
              <div className="bento-card p-5">
                <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">4-Season Stability</p>
                <p className="font-quant mt-2 text-3xl font-bold text-[var(--quant-positive)]">4 / 4</p>
                <p className="mt-1 text-xs text-[var(--text-secondary)]">Positive yield every season</p>
              </div>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <div className="bento-card overflow-x-auto p-5">
                <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
                  4-Season OOS Breakdown (`2324`–`2627`)
                </h3>
                <table className="mt-3 w-full text-left font-quant text-xs">
                  <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
                    <tr>
                      <th className="py-2">Season</th>
                      <th className="py-2 text-right">Bets</th>
                      <th className="py-2 text-right">Mean CLV</th>
                      <th className="py-2 text-right">Flat Yield</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {auditPreview.seasons.map((s) => (
                      <tr key={s.seasonCode}>
                        <td className="py-2.5 font-semibold">{s.seasonCode}</td>
                        <td className="py-2.5 text-right">{s.bets}</td>
                        <td className="py-2.5 text-right"><span translate="no" className="notranslate">{fmtSigned(s.meanClvPct, 2, '%')}</span></td>
                        <td className="py-2.5 text-right font-semibold text-[var(--quant-positive)]">
                          <span translate="no" className="notranslate">{fmtSigned(s.flatYieldPct, 2, '%')}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="bento-card overflow-x-auto p-5">
                <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
                  Empirical Go / No-Go Matrix (`market_max_open`)
                </h3>
                <table className="mt-3 w-full text-left font-quant text-xs">
                  <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
                    <tr>
                      <th className="py-2">Market</th>
                      <th className="py-2 text-right">Bets</th>
                      <th className="py-2 text-right">Yield</th>
                      <th className="py-2 text-right">Verdict</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {auditPreview.marketVerdicts.map((v) => (
                      <tr key={`${v.strategy}:${v.market}`}>
                        <td className="py-2.5 font-semibold">
                          {v.strategy === 'M4_TopDown_SharpOpen' ? 'M4 Open' : 'M3 Hybrid'} · {formatMarketLabel(v.market, locale)}
                        </td>
                        <td className="py-2.5 text-right">{v.bets}</td>
                        <td className="py-2.5 text-right font-semibold"><span translate="no" className="notranslate">{fmtSigned(v.flatYieldPct, 2, '%')}</span></td>
                        <td className="py-2.5 text-right">
                          <span className="inline-flex items-center gap-1 rounded-full bg-[var(--bg-subtle)] px-2 py-0.5 text-[10px] font-semibold">
                            {v.verdict === 'GO' && <CheckCircle2 className="h-3 w-3 text-[var(--quant-positive)]" />}
                            {v.verdict}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )
      )}

      {/* Subtle Dismissible Bottom Sticky CTA Bar */}
      {!stickyDismissed && (
        <div className="lg:sticky lg:bottom-4 z-30 mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-5 py-3 shadow-lg backdrop-blur">
          <p className="text-xs font-medium text-[var(--text-primary)]">
            {MONETIZATION_ENABLED ? dict.ledger.stickyCta : dict.ledger.validationCta}
            {MONETIZATION_ENABLED && <> ·{' '}
            <strong className="font-quant text-[var(--accent-terracotta)]">
              {pricing.proPassLocalDisplay}
            </strong>
            </>}
          </p>
          <div className="flex items-center gap-2">
            <Link
              href={`/${locale}/${MONETIZATION_ENABLED ? 'pricing' : 'picks'}`}
              className="whitespace-nowrap rounded-full bg-[var(--accent-terracotta)] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
            >
              {MONETIZATION_ENABLED ? dict.pricing.proCta : dict.ledger.freeInspect}
            </Link>
            <button
              type="button"
              onClick={() => setStickyDismissed(true)}
              aria-label="Dismiss banner"
              className="rounded-full p-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

    </div>
  );
}
