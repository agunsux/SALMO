'use client';

import { formatMarketLabel, formatMarketSide, formatMarketLine } from '@/lib/markets/marketLabels';
import { useState } from 'react';
import { Check, Copy, Lock, ShieldCheck } from 'lucide-react';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { formatOdds } from '@/lib/odds/formatOdds';
import { settle, type Market } from '@/lib/ledger/settlement';
import { useEditorial } from './EditorialContext';
import { TermTooltip } from './TermTooltip';

function buildSettlementMatrix(pick: LedgerPick) {
  const m = pick.market as Market;
  const odds = Number(pick.best_odds);
  const line = pick.line == null ? null : Number(pick.line);
  const side = pick.selection;

  if (m === 'OU' && line !== null) {
    const center = Math.max(0, Math.round(line));
    const totals = Array.from(
      new Set([Math.max(0, center - 2), Math.max(0, center - 1), center, center + 1, center + 2])
    ).sort((a, b) => a - b);
    return totals.map((g) => {
      const r = settle(g, 0, 'OU', line, side, odds);
      return { scenario: `${g} total goal${g === 1 ? '' : 's'}`, status: r.status, pnl: r.pnl };
    });
  }

  if (m === 'AH' && line !== null) {
    return [-2, -1, 0, 1, 2].map((d) => {
      const hg = d >= 0 ? d + 1 : 1;
      const ag = d < 0 ? 1 - d : 1;
      const r = settle(hg, ag, 'AH', line, side, odds);
      const label =
        d > 0
          ? `Home wins by ${d} (${hg}–${ag})`
          : d < 0
          ? `Away wins by ${-d} (${hg}–${ag})`
          : `Draw (${hg}–${ag})`;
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

export function MatchProofClient({
  pick,
  dict,
  locale = 'en',
}: {
  pick: LedgerPick;
  dict: EditorialDictionary;
  locale?: AppLocale;
}) {
  const { oddsFormat } = useEditorial();
  const [verifyState, setVerifyState] = useState<'idle' | 'ok' | 'fail'>('idle');
  const [copied, setCopied] = useState(false);

  const scenarios = buildSettlementMatrix(pick);
  const fairProbPct = (Number(pick.sharp_fair_prob) * 100).toFixed(2);
  const softImpliedPct = (100 / Number(pick.best_odds)).toFixed(2);
  const marketLabel = formatMarketLabel(pick.market, locale);
  const isSettled = pick.settlement_status !== 'PENDING';

  async function verifySha256() {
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
    try {
      await navigator.clipboard.writeText(pick.seal_hash);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Ignore clipboard errors in non-HTTPS test envs
    }
  }

  return (
    <div className="space-y-6">
      {/* Core 4-Card Quant Grid */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="bento-card p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {dict.matchPage.marketCard}
          </p>
          <p className="font-display mt-2 text-xl font-extrabold text-[var(--text-primary)]">
            {formatMarketSide(pick.selection, locale)} {formatMarketLine(pick.market, pick.line)}
          </p>
          <p className="font-quant mt-1 text-xs text-[var(--text-secondary)]">
            {marketLabel} ·{' '}
            <TermTooltip
              termId="unit-staking"
              locale={locale}
              label="1.00 U Flat Stake"
              glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink}
            />
          </p>
        </div>

        <div className="bento-card border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--accent-terracotta)]">
            <TermTooltip
              termId="ev"
              locale={locale}
              label={dict.matchPage.evCard}
              glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink}
            />
          </p>
          <p className="font-quant mt-2 text-3xl font-bold text-[var(--quant-positive)]">
            +<span translate="no" className="notranslate">{Number(pick.ev_pct).toFixed(2)}</span>%
          </p>
          <p className="font-quant mt-1 text-xs text-[var(--text-secondary)]">
            {pick.strategy_tag.replaceAll('_', ' ')}
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {dict.matchPage.sharpCard} ({pick.sharp_source})
          </p>
          <p className="font-quant mt-2 text-2xl font-bold text-[var(--text-primary)]">
            <span translate="no" className="notranslate">{formatOdds(pick.sharp_fair_odds, oddsFormat)}</span>
          </p>
          <p className="font-quant mt-1 text-xs text-[var(--text-secondary)]">
            De-vigged Fair Prob <span translate="no" className="notranslate">{fairProbPct}</span>%
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {dict.matchPage.bestCard}
          </p>
          <p className="font-quant mt-2 text-2xl font-bold text-[var(--accent-terracotta)]">
            <span translate="no" className="notranslate">{formatOdds(pick.best_odds, oddsFormat)}</span>
          </p>
          <p className="font-quant mt-1 text-xs text-[var(--text-secondary)]">
            <span translate="no" className="notranslate">{pick.best_bookmaker}</span> · Implied <span translate="no" className="notranslate">{softImpliedPct}</span>%
          </p>
        </div>
      </div>

      {/* Settled Official Result + CLV Banner */}
      {isSettled && (
        <section className="bento-card grid gap-4 p-5 sm:grid-cols-3">
          <div>
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {dict.matchPage.settledResultTitle}
            </p>
            <p className="font-display mt-1.5 text-xl font-bold text-[var(--text-primary)]">
              {pick.settlement_status} {pick.final_score && <span title={dict.ledger.finalScore} className="font-mono text-sm tabular-nums">FT {pick.final_score}</span>}
            </p>
          </div>

          <div>
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              1-Unit Net PnL
            </p>
            <p
              className="font-quant mt-1.5 text-xl font-bold"
              style={{
                color:
                  Number(pick.pnl_units ?? 0) > 0
                    ? 'var(--quant-positive)'
                    : Number(pick.pnl_units ?? 0) < 0
                    ? 'var(--quant-negative)'
                    : 'var(--text-primary)',
              }}
            >
              <span translate="no" className="notranslate">{pick.pnl_units == null
                ? '—'
                : `${Number(pick.pnl_units) > 0 ? '+' : ''}${Number(pick.pnl_units).toFixed(2)} U`}</span>
            </p>
          </div>
          <div>
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              Closing Line Value (CLV)
            </p>
            <p className="font-quant mt-1.5 text-xl font-bold text-[var(--text-primary)]">
              <span translate="no" className="notranslate">{pick.clv_pct == null
                ? '—'
                : `${Number(pick.clv_pct) > 0 ? '+' : ''}${Number(pick.clv_pct).toFixed(2)}%`}</span>
            </p>
          </div>
        </section>
      )}

      {/* Multi-Book Line Shopping Snapshot */}
      {pick.offers && pick.offers.length > 0 && (
        <section className="bento-card overflow-x-auto p-5">
          <h2 className="font-display text-base font-bold text-[var(--text-primary)]">
            {dict.matchPage.offersTitle}
          </h2>
          <table className="mt-3 w-full min-w-[540px] text-left font-quant text-xs">
            <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
              <tr>
                <th className="py-2">Bookmaker</th>
                <th className="py-2">Role</th>
                <th className="py-2 text-right">Raw Odds</th>
                <th className="py-2 text-right">Net Odds</th>
                <th className="py-2 text-right">EV %</th>
                <th className="py-2 text-right">Band</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-hairline)]">
              {pick.offers.map((offer) => (
                <tr
                  key={offer.bookmaker_key}
                  className={offer.is_best_price ? 'bg-[var(--accent-terracotta-soft)]' : ''}
                >
                  <td className="py-2.5 font-semibold text-[var(--text-primary)]">
                    <span translate="no" className="notranslate">{offer.bookmaker_label}</span>
                    {offer.is_best_price && (
                      <span className="ml-2 rounded-full bg-[var(--accent-terracotta)] px-2 py-0.5 text-[9px] text-white">
                        BEST
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 text-[var(--text-secondary)]">
                    <span translate="no" className="notranslate">{offer.bookmaker_role.replaceAll('_', ' ')}</span>
                  </td>
                  <td className="py-2.5 text-right"><span translate="no" className="notranslate">{formatOdds(offer.decimal_odds, oddsFormat)}</span></td>
                  <td className="py-2.5 text-right font-semibold"><span translate="no" className="notranslate">{formatOdds(offer.net_odds, oddsFormat)}</span></td>
                  <td className="py-2.5 text-right">
                    <span translate="no" className="notranslate">{offer.ev_pct > 0 ? '+' : ''}</span>
                    <span translate="no" className="notranslate">{Number(offer.ev_pct).toFixed(2)}</span>%
                  </td>
                  <td className="py-2.5 text-right text-[10px]">{offer.execution_band}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      {/* 5-Outcome Settlement Matrix + WebCrypto SHA-256 Verifier */}
      <div className="grid gap-5 lg:grid-cols-2">
        <section className="bento-card p-5">
          <h2 className="font-display text-base font-bold text-[var(--text-primary)]">
            {dict.matchPage.settlementTitle}
          </h2>
          <table className="mt-3 w-full text-left font-quant text-xs">
            <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
              <tr>
                <th className="py-2">Score Scenario</th>
                <th className="py-2">Outcome</th>
                <th className="py-2 text-right">1U Net PnL</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-hairline)]">
              {scenarios.map((row) => (
                <tr key={row.scenario}>
                  <td className="py-2.5 text-[var(--text-primary)]">{row.scenario}</td>
                  <td className="py-2.5 font-semibold">{row.status}</td>
                  <td
                    className="py-2.5 text-right font-semibold"
                    style={{
                      color:
                        row.pnl > 0
                          ? 'var(--quant-positive)'
                          : row.pnl < 0
                          ? 'var(--quant-negative)'
                          : 'var(--text-secondary)',
                    }}
                  >
                    {row.pnl > 0 ? '+' : ''}
                    <span translate="no" className="notranslate">{row.pnl.toFixed(2)}</span> U
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        <section className="bento-card flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-display flex items-center gap-2 text-base font-bold text-[var(--text-primary)]">
                <Lock className="h-4 w-4 text-[var(--accent-terracotta)]" />
                {dict.matchPage.sealTitle}
              </h2>
              <button
                type="button"
                onClick={copyHash}
                className="inline-flex items-center gap-1 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-1 font-quant text-[10px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                {copied ? <Check className="h-3 w-3 text-[var(--quant-positive)]" /> : <Copy className="h-3 w-3" />}
                {copied ? 'Copied' : 'Copy SHA-256'}
              </button>
            </div>

            <div className="mt-3 space-y-2.5 font-quant text-[11px]">
              <div>
                <p className="text-[10px] uppercase text-[var(--text-tertiary)]"><span translate="no" className="notranslate">SHA-256</span> Digest</p>
                <p className="mt-0.5 break-all rounded-lg bg-[var(--bg-subtle)] p-2.5 text-[var(--text-primary)]">
                  <span translate="no" className="notranslate">{pick.seal_hash}</span>
                </p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-[var(--text-tertiary)]">Canonical Pre-Kickoff Payload</p>
                <p translate="no" className="notranslate mt-0.5 break-all rounded-lg bg-[var(--bg-subtle)] p-2.5 text-[10px] text-[var(--text-secondary)]">
                  {pick.seal_payload}
                </p>
              </div>
              <p className="text-[10px] text-[var(--text-secondary)]">
                Sealed UTC: {new Date(pick.sealed_at).toISOString()} · Kickoff UTC:{' '}
                {new Date(pick.kickoff_utc).toISOString()}
              </p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={verifySha256}
              className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-terracotta)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {dict.matchPage.verifyBtn}
            </button>

            {verifyState === 'ok' && (
              <span className="inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--quant-positive)]">
                <Check className="h-4 w-4" />
                {dict.matchPage.verifiedOk}
              </span>
            )}
            {verifyState === 'fail' && (
              <span className="font-quant text-xs font-semibold text-[var(--quant-negative)]">
                {dict.matchPage.verifiedFail}
              </span>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
