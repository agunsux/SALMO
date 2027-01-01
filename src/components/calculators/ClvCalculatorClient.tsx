'use client';

import { useMemo, useState } from 'react';
import { TrendingUp } from 'lucide-react';
import { calculateClv } from '@/lib/calculators/quantMath';

export function ClvCalculatorClient() {
  const [mode, setMode] = useState<'direct' | '2way' | '3way'>('direct');
  const [takenOdds, setTakenOdds] = useState('2.15');
  const [fairClose, setFairClose] = useState('2.02');
  const [m1, setM1] = useState('1.95');
  const [m2, setM2] = useState('1.95');
  const [m3, setM3] = useState('3.85');
  const [targetIndex, setTargetIndex] = useState(0);
  const [devigMethod, setDevigMethod] = useState<'shin' | 'power'>('shin');

  const result = useMemo(() => {
    const taken = Number(takenOdds);
    if (mode === 'direct') {
      return calculateClv({ takenOdds: taken, closingFairOdds: Number(fairClose) });
    }
    const marketOdds = mode === '2way' ? [Number(m1), Number(m2)] : [Number(m1), Number(m2), Number(m3)];
    return calculateClv({
      takenOdds: taken,
      closingMarketOdds: marketOdds,
      targetIndex,
      devigMethod,
    });
  }, [mode, takenOdds, fairClose, m1, m2, m3, targetIndex, devigMethod]);

  return (
    <section className="bento-card space-y-6 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]">
            <TrendingUp className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
              Closing Line Value (CLV)
            </h2>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">
              CLV % = (Taken Odds / Closing Fair Odds) - 1
            </p>
          </div>
        </div>

        <div className="inline-flex flex-wrap rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          {([
            ['direct', 'Fair Odds'],
            ['2way', '2-Way Close'],
            ['3way', '3-Way Close'],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => {
                setMode(key);
                setTargetIndex(0);
              }}
              className={`rounded-full px-3 py-1 transition-colors ${
                mode === key
                  ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                  : 'text-[var(--text-secondary)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <label className="block">
          <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--accent-terracotta)]">
            Taken Decimal Odds
          </span>
          <input
            type="number"
            step="0.01"
            min="1.02"
            value={takenOdds}
            onChange={(e) => setTakenOdds(e.target.value)}
            className="mt-1 w-full rounded-lg border border-[var(--accent-terracotta-border)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm font-semibold text-[var(--text-primary)]"
          />
        </label>

        {mode === 'direct' ? (
          <label className="block">
            <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              Closing Fair Odds
            </span>
            <input
              type="number"
              step="0.01"
              min="1.02"
              value={fairClose}
              onChange={(e) => setFairClose(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
        ) : (
          <>
            <label className="block">
              <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
                Close {mode === '2way' ? 'Side A' : 'Home (1)'}
              </span>
              <input
                type="number"
                step="0.01"
                min="1.02"
                value={m1}
                onChange={(e) => setM1(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
              />
            </label>
            <label className="block">
              <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
                Close {mode === '2way' ? 'Side B' : 'Draw (X)'}
              </span>
              <input
                type="number"
                step="0.01"
                min="1.02"
                value={m2}
                onChange={(e) => setM2(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
              />
            </label>
            {mode === '3way' && (
              <label className="block">
                <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
                  Close Away (2)
                </span>
                <input
                  type="number"
                  step="0.01"
                  min="1.02"
                  value={m3}
                  onChange={(e) => setM3(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
                />
              </label>
            )}
          </>
        )}
      </div>

      {mode !== 'direct' && (
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block">
            <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              Target Selection
            </span>
            <select
              value={targetIndex}
              onChange={(e) => setTargetIndex(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            >
              <option value={0}>{mode === '2way' ? 'Side A' : 'Home (1)'}</option>
              <option value={1}>{mode === '2way' ? 'Side B' : 'Draw (X)'}</option>
              {mode === '3way' && <option value={2}>Away (2)</option>}
            </select>
          </label>
          <label className="block">
            <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              De-Vig Method
            </span>
            <select
              value={devigMethod}
              onChange={(e) => setDevigMethod(e.target.value as 'shin' | 'power')}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            >
              <option value="shin">Shin (Insider Parameter z*)</option>
              <option value="power">Power Method (Exponent k*)</option>
            </select>
          </label>
        </div>
      )}

      {result.valid ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">CLV %</p>
              <p
                translate="no"
                className="notranslate font-quant mt-1 text-2xl font-bold"
                style={{
                  color:
                    result.clvPct > 0
                      ? 'var(--quant-positive)'
                      : result.clvPct < 0
                      ? 'var(--quant-negative)'
                      : 'var(--text-primary)',
                }}
              >
                {result.clvPct > 0 ? '+' : ''}
                {result.clvPct.toFixed(2)}%
              </p>
            </div>
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Prob Edge</p>
              <p translate="no" className="notranslate font-quant mt-1 text-2xl font-bold text-[var(--text-primary)]">
                {result.probEdgePp > 0 ? '+' : ''}
                {result.probEdgePp.toFixed(2)} pp
              </p>
            </div>
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Close Fair Odds</p>
              <p translate="no" className="notranslate font-quant mt-1 text-2xl font-bold text-[var(--text-primary)]">
                {result.closingFairOdds.toFixed(3)}
              </p>
            </div>
            <div className="bento-subtle p-4">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Close Fair Prob</p>
              <p translate="no" className="notranslate font-quant mt-1 text-2xl font-bold text-[var(--text-primary)]">
                {(result.closingFairProb * 100).toFixed(2)}%
              </p>
            </div>
          </div>

          <p className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-4 py-3 text-xs leading-relaxed text-[var(--text-secondary)]">
            {result.interpretation}
            {result.overroundPct !== null ? ` Benchmark overround removed: ${result.overroundPct.toFixed(2)}% (${result.devigMethodUsed}).` : ''}
          </p>
        </div>
      ) : (
        <p className="font-quant text-xs text-[var(--quant-negative)]">{result.error}</p>
      )}
    </section>
  );
}
