'use client';

import { useState } from 'react';
import { Check, Copy, Lock, ShieldCheck, X } from 'lucide-react';
import type { EditorialDictionary } from '@/i18n/locales';
import { formatKickoffWib } from '@/lib/ledger/formatKickoffWib';
import { formatOdds } from '@/lib/odds/formatOdds';
import { formatTennisEvPct, type TennisPick } from '@/lib/tennis/tennisQueries';
import { useEditorial } from '../editorial/EditorialContext';

export function TennisSealDrawer({
  pick,
  dict,
  onClose,
}: {
  pick: TennisPick | null;
  dict: EditorialDictionary;
  onClose: () => void;
}) {
  const { oddsFormat } = useEditorial();
  const [verifyState, setVerifyState] = useState<'idle' | 'ok' | 'fail'>('idle');
  const [copied, setCopied] = useState(false);

  if (!pick) return null;

  const t = dict.tennis;
  const eloPct = (Number(pick.elo_prob) * 100).toFixed(2);
  const sharpPct = (Number(pick.sharp_prob) * 100).toFixed(2);
  const impliedPct = (100 / Number(pick.soft_odds)).toFixed(2);
  const isWarmingUp = pick.elo_status === 'WARMING_UP';

  async function verifySha256() {
    if (!pick) return;
    try {
      const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(pick.seal_payload));
      const hex = Array.from(new Uint8Array(buf), (b) => b.toString(16).padStart(2, '0')).join('');
      const sealedBeforeStart = Date.parse(pick.sealed_at) < Date.parse(pick.starts_at);
      const quotedBeforeStart = Date.parse(pick.quoted_at) < Date.parse(pick.starts_at);
      setVerifyState(hex === pick.seal_hash && sealedBeforeStart && quotedBeforeStart ? 'ok' : 'fail');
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
      // Ignore clipboard write errors in restricted contexts
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/45 backdrop-blur-[2px]"
      onClick={onClose}
      data-testid="tennis-seal-drawer-backdrop"
    >
      <aside
        role="dialog"
        aria-modal="true"
        aria-label={t.drawerTitle}
        className="relative flex h-full w-full max-w-lg flex-col overflow-y-auto border-l border-[var(--border-hairline)] bg-[var(--bg-surface)] p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2 py-0.5 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--accent-terracotta)]">
                {t.betaBadge}
              </span>
              <span className="font-quant text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                {pick.tour} · {pick.surface} · Bo{pick.best_of}
              </span>
            </div>
            <h2 className="font-display mt-2 text-xl font-bold text-[var(--text-primary)]">
              <span translate="no" className="notranslate">{pick.player_a}</span> <span className="font-normal text-[var(--text-tertiary)]">vs</span> <span translate="no" className="notranslate">{pick.player_b}</span>
            </h2>
            <p className="font-quant mt-1 text-xs text-[var(--text-secondary)]">
              {pick.tournament_name} · <time dateTime={pick.starts_at}>{formatKickoffWib(pick.starts_at)}</time>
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

        {/* Core Quant Metrics */}
        <div className="mt-5 grid grid-cols-2 gap-3">
          <div className="bento-subtle p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              Match Winner (h2h)
            </p>
            <p className="font-display mt-1 text-base font-bold text-[var(--text-primary)]">
              {pick.selection}
            </p>
            <p className="font-quant mt-0.5 text-[11px] text-[var(--text-secondary)]">Flat Stake: 1.00 U</p>
          </div>

          <div className="rounded-[10px] border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--accent-terracotta)]">
              {t.colEv}
            </p>
            <p className="font-quant mt-1 text-xl font-semibold text-[var(--quant-positive)]">
              <span translate="no" className="notranslate">{formatTennisEvPct(pick.ev_pct, 2)}</span>
            </p>
            <p className="font-quant mt-0.5 text-[11px] text-[var(--text-secondary)]">
              {pick.model_version}
            </p>
          </div>

          <div className="bento-subtle p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {t.colSharpFair} ({pick.sharp_book})
            </p>
            <p className="font-quant mt-1 text-lg font-semibold text-[var(--text-primary)]">
              <span translate="no" className="notranslate">{formatOdds(pick.sharp_fair_odds, oddsFormat)}</span>
            </p>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">Power De-Vig {sharpPct}%</p>
          </div>

          <div className="bento-subtle p-3.5">
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {t.colBestSoft} (<span translate="no" className="notranslate">{pick.soft_book}</span>)
            </p>
            <p className="font-quant mt-1 text-lg font-semibold text-[var(--accent-terracotta)]">
              <span translate="no" className="notranslate">{formatOdds(pick.soft_odds, oddsFormat)}</span>
            </p>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">Implied {impliedPct}%</p>
          </div>
        </div>

        {/* Organic Cold-Start Elo & Retirement Guard */}
        <div className="mt-5 space-y-3 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              {t.drawerEloCompare}
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 font-quant text-[10px] font-bold uppercase ${
                isWarmingUp
                  ? 'border border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--quant-warning)]'
                  : 'bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]'
              }`}
            >
              {isWarmingUp ? t.eloWarmingBadge : t.eloActiveBadge}
            </span>
          </div>
          <div className="grid grid-cols-2 gap-3 font-quant text-xs">
            <div>
              <p className="text-[10px] text-[var(--text-tertiary)]">Plain Overall Elo</p>
              <p className="font-semibold text-[var(--text-primary)]">{eloPct}%</p>
              <p className="text-[10px] text-[var(--text-secondary)]">
                Matches: <span translate="no" className="notranslate">{pick.player_a_matches}</span> vs <span translate="no" className="notranslate">{pick.player_b_matches}</span>
              </p>
            </div>
            <div>
              <p className="text-[10px] text-[var(--text-tertiary)]">{t.drawerRule}</p>
              <p className="font-semibold text-[var(--text-primary)]">{pick.retirement_rule}</p>
              <p className="text-[10px] text-[var(--text-secondary)]">Pinnacle-aligned</p>
            </div>
          </div>
          <p className="text-[11px] leading-relaxed text-[var(--text-secondary)]">
            {isWarmingUp ? t.eloWarmingNote : t.eloActiveNote}
          </p>
        </div>

        {/* SHA-256 Seal Verification */}
        <div className="mt-5 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4">
          <div className="flex items-center gap-2 text-xs font-semibold text-[var(--text-primary)]">
            <Lock className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            <span><span translate="no" className="notranslate">SHA-256</span> Pre-Match Seal</span>
          </div>
          <p className="font-quant mt-2 break-all text-[11px] text-[var(--text-primary)]"><span translate="no" className="notranslate">{pick.seal_hash}</span></p>
          <p className="font-quant mt-2 break-all text-[10px] text-[var(--text-secondary)]">
            <span translate="no" className="notranslate">{pick.seal_payload}</span>
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={verifySha256}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--accent-terracotta)] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              {t.drawerVerify}
            </button>
            <button
              type="button"
              onClick={copyHash}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--border-strong)]"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-[var(--quant-positive)]" /> : <Copy className="h-3.5 w-3.5" />}
              {t.drawerCopy}
            </button>
          </div>
          {verifyState === 'ok' && (
            <p className="font-quant mt-2.5 text-[11px] font-medium text-[var(--quant-positive)]">
              ✓ {t.drawerVerifiedOk}
            </p>
          )}
          {verifyState === 'fail' && (
            <p className="font-quant mt-2.5 text-[11px] font-medium text-[var(--quant-negative)]">
              {t.drawerVerifiedFail}
            </p>
          )}
        </div>
      </aside>
    </div>
  );
}
