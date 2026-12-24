'use client';

import { formatMarketLabel, formatMarketSide, formatMarketLine } from '@/lib/markets/marketLabels';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { useState } from 'react';
import { Check, Copy, Lock, ShieldCheck, X } from 'lucide-react';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { useEditorial } from './EditorialContext';
import { formatOdds, type OddsFormat } from '@/lib/odds/formatOdds';
import { isPocketPilotWatchlist } from '@/lib/archive/edgePolicyConfig';
import { settle, type Market } from '@/lib/ledger/settlement';
import { formatKickoffWib } from '@/lib/ledger/formatKickoffWib';

function buildSettlementExamples(pick: LedgerPick) {
  const m = pick.market as Market;
  const odds = Number(pick.best_odds);
  const line = pick.line == null ? null : Number(pick.line);
  const side = pick.selection;

  if (m === 'OU' && line !== null) {
    const center = Math.max(0, Math.round(line));
    const totals = Array.from(new Set([Math.max(0, center - 2), Math.max(0, center - 1), center, center + 1, center + 2])).sort(
      (a, b) => a - b
    );
    return totals.map((g) => {
      const r = settle(g, 0, 'OU', line, side, odds);
      return { scenario: `${g} total goal${g === 1 ? '' : 's'}`, status: r.status, pnl: r.pnl };
    });
  }

  if (m === 'AH' && line !== null) {
    const diffs = [-2, -1, 0, 1, 2];
    return diffs.map((d) => {
      const hg = d >= 0 ? d + 1 : 1;
      const ag = d < 0 ? 1 - d : 1;
      const r = settle(hg, ag, 'AH', line, side, odds);
      const label = d > 0 ? `Home wins by ${d} (${hg}–${ag})` : d < 0 ? `Away wins by ${-d} (${hg}–${ag})` : `Draw (${hg}–${ag})`;
      return { scenario: label, status: r.status, pnl: r.pnl };
    });
  }

  if (m === 'ML') {
    const cases: Array<[string, number, number]> = [
      ['Home Win (2–1)', 2, 1],
      ['Draw (1–1)', 1, 1],
      ['Away Win (0–2)', 0, 2],
    ];
    return cases.map(([scenario, hg, ag]) => {
      const r = settle(hg, ag, 'ML', null, side, odds);
      return { scenario, status: r.status, pnl: r.pnl };
    });
  }

  const bttsCases: Array<[string, number, number]> = [
    ['Both Teams Score (1–1)', 1, 1],
    ['Clean Sheet (2–0)', 2, 0],
  ];
  return bttsCases.map(([scenario, hg, ag]) => {
    const r = settle(hg, ag, 'BTTS', null, side, odds);
    return { scenario, status: r.status, pnl: r.pnl };
  });
}

export function PickSealDrawer({
  pick,
  dict,
  onClose,
}: {
  pick: LedgerPick | null;
  dict: EditorialDictionary;
  onClose: () => void;
}) {
  const { oddsFormat, locale } = useEditorial();
  return pick && <PickSealDrawerContent key={pick.pick_id} {...{ pick, dict, onClose, oddsFormat, locale }} />;
}

export function PickSealDrawerContent({ pick, dict, onClose, oddsFormat, locale }: {
  pick: LedgerPick;
  dict: EditorialDictionary;
  onClose: () => void;
  oddsFormat: OddsFormat;
  locale: AppLocale;
}) {
  const [verifyState, setVerifyState] = useState<'idle' | 'ok' | 'fail'>('idle');
  const [copied, setCopied] = useState(false);

  const scenarios = buildSettlementExamples(pick);
  const fairProbPct = (Number(pick.sharp_fair_prob) * 100).toFixed(2);
  const softImpliedPct = (100 / Number(pick.best_odds)).toFixed(2);
  const marketDisplay = formatMarketLabel(pick.market, locale);

  async function verifySha256() {
    if (!pick) return;
    try {
      const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(pick.seal_payload));
      const hex = Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, '0')).join('');
      const beforeKo = Date.parse(pick.sealed_at) < Date.parse(pick.kickoff_utc);
      setVerifyState(hex === pick.seal_hash && beforeKo ? 'ok' : 'fail');
    } catch {
      setVerifyState('fail');
    }
  }

  async function copyHash() {
    if (!pick) return;
    try {
      await navigator.clipboard.writeText(pick.seal_hash);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Ignore
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/45 backdrop-blur-[2px]" onClick={onClose}>
      <aside
        role="dialog"
        aria-modal="true"
        className="relative flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-[var(--border-hairline)] bg-[var(--bg-surface)] p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        aria-label={dict.picks.drawerTitle}
      >
        {(pick.clv_pct != null || pick.clv_evidence?.benchmark_source === 'betfair_exchange_close') && (
          <section className="mb-4 rounded-lg border border-[var(--border-hairline)] p-3 text-xs" aria-label={dict.ledger.provenance}>
            <h3 className="font-semibold">{dict.ledger.provenance}</h3>
            {pick.clv_pct != null ? <p>{dict.ledger.pinTitle}</p> : pick.clv_evidence && <>
              <p>{dict.ledger.bfeTitle}</p><p>{dict.ledger.grossNote}</p>
                  <p><span translate="no" className="notranslate">{pick.clv_evidence.devig_method}</span> · <span translate="no" className="notranslate">{pick.clv_evidence.source_dataset}</span></p>
              <p className="break-all"><span translate="no" className="notranslate">{JSON.stringify(pick.clv_evidence.raw_close_odds)}</span></p>
            </>}
          </section>
        )}
        <div className="flex items-start justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-quant text-[11px] uppercase tracking-[0.18em] text-[var(--accent-terracotta)]">
                <span translate="no" className="notranslate">{pick.league_code}</span> · <span translate="no" className="notranslate">{pick.league_name}</span>
              </p>
              {isPocketPilotWatchlist(pick.league_code, pick.market) && (
                <span
                  data-badge="pilot-track-record"
                  className="rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2 py-0.5 font-quant text-[10px] font-semibold text-[var(--accent-terracotta)]"
                >
                  {pilotTrackRecordLabel(locale)}
                </span>
              )}
            </div>
            <h2 className="font-display mt-1 text-xl font-bold text-[var(--text-primary)]">
              <span translate="no" className="notranslate">{pick.home_team}</span> vs <span translate="no" className="notranslate">{pick.away_team}</span> {pick.final_score && <span title={dict.ledger.finalScore} className="font-mono text-xs tabular-nums">FT {pick.final_score}</span>}
            </h2>
            <p className="font-quant mt-1 text-xs text-[var(--text-secondary)]">
              <time dateTime={pick.kickoff_utc}>{formatKickoffWib(pick.kickoff_utc)}</time>
              {' · '}{pick.regime.replaceAll('_', ' ')}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="rounded-lg border border-[var(--border-hairline)] p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Core Quant Breakdown */}
        <div className="mt-5 grid grid-cols-2 gap-3">
          <div className="bento-subtle p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {marketDisplay}
            </p>
            <p className="font-display mt-1 text-base font-bold text-[var(--text-primary)]">
              {formatMarketSide(pick.selection, locale)} {formatMarketLine(pick.market, pick.line)}
            </p>
            <p className="font-quant mt-0.5 text-[11px] text-[var(--text-secondary)]">Flat Stake: 1.00 U</p>
          </div>

          <div className="rounded-[10px] border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--accent-terracotta)]">
              {dict.picks.colEv}
            </p>
            <p className="font-quant mt-1 text-xl font-semibold text-[var(--quant-positive)]">
              +<span translate="no" className="notranslate">{Number(pick.ev_pct).toFixed(2)}</span>%
            </p>
            <p className="font-quant mt-0.5 text-[11px] text-[var(--text-secondary)]">
              {pick.strategy_tag.replaceAll('_', ' ')}
            </p>
          </div>

          <div className="bento-subtle p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {dict.picks.colSharpFair} ({pick.sharp_source})
            </p>
            <p className="font-quant mt-1 text-lg font-semibold text-[var(--text-primary)]">
              <span translate="no" className="notranslate">{formatOdds(pick.sharp_fair_odds, oddsFormat)}</span>
            </p>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">Fair Prob <span translate="no" className="notranslate">{fairProbPct}</span>%</p>
          </div>

          <div className="bento-subtle p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {dict.picks.colBestSoft} (<span translate="no" className="notranslate">{pick.best_bookmaker}</span>)
            </p>
            <p className="font-quant mt-1 text-lg font-semibold text-[var(--accent-terracotta)]">
              <span translate="no" className="notranslate">{formatOdds(pick.best_odds, oddsFormat)}</span>
            </p>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">Implied <span translate="no" className="notranslate">{softImpliedPct}</span>%</p>
          </div>
        </div>

        {/* 5-Outcome Settlement Matrix */}
        <div className="mt-6">
          <h3 className="font-display text-sm font-bold text-[var(--text-primary)]">
            {dict.picks.drawerOutcomes}
          </h3>
          <div className="mt-2.5 overflow-hidden rounded-xl border border-[var(--border-hairline)]">
            <table className="w-full text-left text-xs">
              <thead className="bg-[var(--bg-subtle)] font-quant text-[10px] uppercase text-[var(--text-secondary)]">
                <tr>
                  <th className="px-3 py-2">Scenario</th>
                  <th className="px-3 py-2">Outcome</th>
                  <th className="px-3 py-2 text-right">1U Net PnL</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-hairline)]">
                {scenarios.map((row) => {
                  const pos = row.pnl > 0;
                  const neg = row.pnl < 0;
                  return (
                    <tr key={row.scenario}>
                      <td className="px-3 py-2 text-[var(--text-primary)]">{row.scenario}</td>
                      <td className="px-3 py-2 font-quant text-[11px] text-[var(--text-secondary)]">
                        {row.status.replaceAll('_', ' ')}
                      </td>
                      <td
                        className="px-3 py-2 text-right font-quant font-semibold"
                        style={{
                          color: pos
                            ? 'var(--quant-positive)'
                            : neg
                            ? 'var(--quant-negative)'
                            : 'var(--quant-warning)',
                        }}
                      >
                        {pos ? '+' : ''}
                        <span translate="no" className="notranslate">{row.pnl.toFixed(2)}</span> U
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Cryptographic Pre-Kickoff Seal Verification */}
        <div className="mt-6 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4">
          <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)]">
            <Lock className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            <span><span translate="no" className="notranslate">SHA-256</span> Pre-Kickoff Seal</span>
          </div>
          <p className="font-quant mt-2 break-all text-[11px] text-[var(--text-primary)]"><span translate="no" className="notranslate">{pick.seal_hash}</span></p>
          <p translate="no" className="notranslate font-quant mt-2 break-all text-[10px] text-[var(--text-secondary)]">
            {pick.seal_payload}
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={verifySha256}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent-terracotta)] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {dict.picks.drawerVerify}
            </button>
            <button
              type="button"
              onClick={copyHash}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--border-strong)]"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-[var(--quant-positive)]" /> : <Copy className="h-3.5 w-3.5" />}
              {dict.picks.drawerCopy}
            </button>
          </div>
          {verifyState === 'ok' && (
            <p className="font-quant mt-2.5 text-[11px] font-medium text-[var(--quant-positive)]">
              ✓ {dict.picks.drawerVerifiedOk}
            </p>
          )}
          {verifyState === 'fail' && (
            <p className="font-quant mt-2.5 text-[11px] font-medium text-[var(--quant-negative)]">
              Hash verification failed or WebCrypto unavailable.
            </p>
          )}
        </div>
      </aside>
    </div>
  );
}
