'use client';

import { useMemo, useState } from 'react';
import { Scale } from 'lucide-react';
import { calculateExactKelly5Outcome } from '@/lib/calculators/quantMath';

export function KellyCalculatorClient() {
  const [mode, setMode] = useState<'ah5' | 'ml2'>('ah5');
  const [decimalOdds, setDecimalOdds] = useState('2.02');
  const [bankroll, setBankroll] = useState('1000');
  const [pFullWin, setPFullWin] = useState('0.40');
  const [pHalfWin, setPHalfWin] = useState('0.18');
  const [pPush, setPPush] = useState('0.00');
  const [pHalfLoss, setPHalfLoss] = useState('0.14');

  const result = useMemo(() => {
    const fw = Number(pFullWin);
    const hw = mode === 'ah5' ? Number(pHalfWin) : 0;
    const pu = mode === 'ah5' ? Number(pPush) : 0;
    const hl = mode === 'ah5' ? Number(pHalfLoss) : 0;
    return calculateExactKelly5Outcome({
      decimalOdds: Number(decimalOdds),
      pFullWin: fw,
      pHalfWin: hw,
      pPush: pu,
      pHalfLoss: hl,
      bankroll: Number(bankroll),
      maxCapPct: 3.0,
    });
  }, [mode, decimalOdds, bankroll, pFullWin, pHalfWin, pPush, pHalfLoss]);

  return (
    <section className="bento-card space-y-6 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]">
            <Scale className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
              Exact 5-Outcome Fractional Kelly
            </h2>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">
              Maximizes E[ln(1 + f · r_i)] across Win / Half-Win / Push / Half-Loss / Loss
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          <button
            type="button"
            onClick={() => {
              setMode('ah5');
              setPFullWin('0.40');
              setPHalfWin('0.18');
              setPPush('0.00');
              setPHalfLoss('0.14');
            }}
            className={`rounded-full px-3.5 py-1 ${
              mode === 'ah5'
                ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                : 'text-[var(--text-secondary)]'
            }`}
          >
            5-Outcome AH
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('ml2');
              setPFullWin('0.53');
            }}
            className={`rounded-full px-3.5 py-1 ${
              mode === 'ml2'
                ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                : 'text-[var(--text-secondary)]'
            }`}
          >
            2-Outcome ML
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
        <label className="block">
          <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--accent-terracotta)]">
            Decimal Odds
          </span>
          <input
            type="number"
            step="0.01"
            min="1.02"
            value={decimalOdds}
            onChange={(e) => setDecimalOdds(e.target.value)}
            className="mt-1 w-full rounded-lg border border-[var(--accent-terracotta-border)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm font-semibold text-[var(--text-primary)]"
          />
        </label>
        <label className="block">
          <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
            Bankroll (Units / $)
          </span>
          <input
            type="number"
            step="50"
            min="0"
            value={bankroll}
            onChange={(e) => setBankroll(e.target.value)}
            className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
          />
        </label>
        <label className="block col-span-2 sm:col-span-1">
          <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
            p(Full Win)
          </span>
          <input
            type="number"
            step="0.01"
            min="0"
            max="1"
            value={pFullWin}
            onChange={(e) => setPFullWin(e.target.value)}
            className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
          />
        </label>
      </div>

      {mode === 'ah5' && (
        <div className="grid grid-cols-3 gap-3">
          <label className="block">
            <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              p(Half Win)
            </span>
            <input
              type="number"
              step="0.01"
              min="0"
              max="1"
              value={pHalfWin}
              onChange={(e) => setPHalfWin(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
          <label className="block">
            <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              p(Push)
            </span>
            <input
              type="number"
              step="0.01"
              min="0"
              max="1"
              value={pPush}
              onChange={(e) => setPPush(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
          <label className="block">
            <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              p(Half Loss)
            </span>
            <input
              type="number"
              step="0.01"
              min="0"
              max="1"
              value={pHalfLoss}
              onChange={(e) => setPHalfLoss(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
        </div>
      )}

      {result.valid ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">True EV %</p>
              <p
                translate="no"
                className="notranslate font-quant mt-1 text-2xl font-bold"
                style={{
                  color: result.trueEvPct > 0 ? 'var(--quant-positive)' : 'var(--quant-negative)',
                }}
              >
                {result.trueEvPct > 0 ? '+' : ''}
                {result.trueEvPct.toFixed(2)}%
              </p>
            </div>
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Full Kelly</p>
              <p translate="no" className="notranslate font-quant mt-1 text-2xl font-bold text-[var(--text-primary)]">
                {result.fullKellyPct.toFixed(2)}%
              </p>
            </div>
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Half Kelly</p>
              <p translate="no" className="notranslate font-quant mt-1 text-2xl font-bold text-[var(--text-primary)]">
                {result.halfKellyPct.toFixed(2)}%
              </p>
            </div>
            <div className="bento-subtle p-4 border border-[var(--accent-terracotta-border)]">
              <p className="font-quant text-[10px] uppercase text-[var(--accent-terracotta)]">0.25x Kelly (Rec.)</p>
              <p translate="no" className="notranslate font-quant mt-1 text-2xl font-bold text-[var(--accent-terracotta)]">
                {result.quarterKellyPct.toFixed(2)}%
              </p>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-3 text-xs">
            <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">Active Ratio &amp; Fair Odds</p>
              <p translate="no" className="notranslate mt-1 font-quant text-sm font-semibold text-[var(--text-primary)]">
                R = {result.activeStakeRatio.toFixed(3)} · Fair {result.pushAdjustedFairOdds ? result.pushAdjustedFairOdds.toFixed(3) : '—'}
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">Estimated Stake (0.25x / Cap 3%)</p>
              <p translate="no" className="notranslate mt-1 font-quant text-sm font-semibold text-[var(--text-primary)]">
                {result.estimatedStake.toFixed(2)} (Capped: {result.recommendedStake.toFixed(2)})
              </p>
            </div>
            <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-tertiary)]">Est. 50% Drawdown Risk</p>
              <p translate="no" className="notranslate mt-1 font-quant text-sm font-semibold text-[var(--text-primary)]">
                Full {result.drawdown50ProbPct.full.toFixed(0)}% · Half {result.drawdown50ProbPct.half.toFixed(1)}% · 0.25x {result.drawdown50ProbPct.quarter.toFixed(2)}%
              </p>
            </div>
          </div>

          <p className="font-quant text-[11px] text-[var(--text-tertiary)]">
            Implied Full Loss prob: {(result.probabilities.fullLoss * 100).toFixed(2)}% · Return StdDev:{' '}
            {result.returnStdDev.toFixed(3)} U. Educational risk-sizing analytics only — zero wagering advice.
          </p>
        </div>
      ) : (
        <p className="font-quant text-xs text-[var(--quant-negative)]">{result.error}</p>
      )}
    </section>
  );
}
