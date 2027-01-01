'use client';

import { useMemo, useState } from 'react';
import { Calculator } from 'lucide-react';
import { devigAllMethods } from '@/lib/calculators/quantMath';

export function NoVigCalculatorClient() {
  const [marketType, setMarketType] = useState<'3way' | '2way'>('3way');
  const [o1, setO1] = useState('2.10');
  const [o2, setO2] = useState('3.45');
  const [o3, setO3] = useState('3.85');

  const result = useMemo(() => {
    const odds = marketType === '2way' ? [Number(o1), Number(o2)] : [Number(o1), Number(o2), Number(o3)];
    return devigAllMethods(odds);
  }, [marketType, o1, o2, o3]);

  const labels = marketType === '2way' ? ['Side A', 'Side B'] : ['Home (1)', 'Draw (X)', 'Away (2)'];

  return (
    <section className="bento-card space-y-6 p-5 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]">
            <Calculator className="h-4 w-4" aria-hidden="true" />
          </div>
          <div>
            <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
              Multiplicative vs Power vs Shin (z*)
            </h2>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">
              Side-by-side fair probability normalization (100% client-side)
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          <button
            type="button"
            onClick={() => {
              setMarketType('2way');
              setO1('1.92');
              setO2('1.98');
            }}
            className={`rounded-full px-3.5 py-1 ${
              marketType === '2way'
                ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                : 'text-[var(--text-secondary)]'
            }`}
          >
            2-Way (AH / Binary)
          </button>
          <button
            type="button"
            onClick={() => {
              setMarketType('3way');
              setO1('2.10');
              setO2('3.45');
              setO3('3.85');
            }}
            className={`rounded-full px-3.5 py-1 ${
              marketType === '3way'
                ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm'
                : 'text-[var(--text-secondary)]'
            }`}
          >
            3-Way (1X2 ML)
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <label className="block">
          <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
            {labels[0]} Odds
          </span>
          <input
            type="number"
            step="0.01"
            min="1.02"
            value={o1}
            onChange={(e) => setO1(e.target.value)}
            className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
          />
        </label>
        <label className="block">
          <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
            {labels[1]} Odds
          </span>
          <input
            type="number"
            step="0.01"
            min="1.02"
            value={o2}
            onChange={(e) => setO2(e.target.value)}
            className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
          />
        </label>
        {marketType === '3way' && (
          <label className="block">
            <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {labels[2]} Odds
            </span>
            <input
              type="number"
              step="0.01"
              min="1.02"
              value={o3}
              onChange={(e) => setO3(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
        )}
      </div>

      {result.valid ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div className="bento-subtle p-3.5">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Overround / Vig</p>
              <p translate="no" className="notranslate font-quant mt-1 text-xl font-bold text-[var(--text-primary)]">
                {result.overroundPct.toFixed(2)}%
              </p>
            </div>
            <div className="bento-subtle p-3.5">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Power Exponent (k*)</p>
              <p translate="no" className="notranslate font-quant mt-1 text-xl font-bold text-[var(--text-primary)]">
                {(result.power.exponentK ?? 1).toFixed(4)}
              </p>
            </div>
            <div className="bento-subtle p-3.5 col-span-2 sm:col-span-1">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Shin Insider (z*)</p>
              <p translate="no" className="notranslate font-quant mt-1 text-xl font-bold text-[var(--accent-terracotta)]">
                {(result.shin.shinZ ?? 0).toFixed(5)}
              </p>
            </div>
          </div>

          <div className="overflow-x-auto rounded-xl border border-[var(--border-hairline)]">
            <table className="w-full min-w-[520px] text-left text-xs">
              <thead className="bg-[var(--bg-subtle)] font-quant uppercase tracking-wider text-[var(--text-secondary)]">
                <tr>
                  <th scope="col" className="px-4 py-3">Outcome</th>
                  <th scope="col" className="px-4 py-3">Multiplicative</th>
                  <th scope="col" className="px-4 py-3">Power (k*)</th>
                  <th scope="col" className="px-4 py-3">Shin (z*)</th>
                </tr>
              </thead>
              <tbody>
                {labels.map((label, idx) => (
                  <tr key={label} className="border-t border-[var(--border-hairline)]">
                    <td className="px-4 py-3 font-semibold text-[var(--text-primary)]">{label}</td>
                    <td translate="no" className="notranslate px-4 py-3 font-quant text-[var(--text-secondary)]">
                      {(result.multiplicative.fairProbs[idx] * 100).toFixed(2)}% ({result.multiplicative.fairOdds[idx].toFixed(3)})
                    </td>
                    <td translate="no" className="notranslate px-4 py-3 font-quant text-[var(--text-secondary)]">
                      {(result.power.fairProbs[idx] * 100).toFixed(2)}% ({result.power.fairOdds[idx].toFixed(3)})
                    </td>
                    <td translate="no" className="notranslate px-4 py-3 font-quant font-semibold text-[var(--quant-positive)]">
                      {(result.shin.fairProbs[idx] * 100).toFixed(2)}% ({result.shin.fairOdds[idx].toFixed(3)})
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <p className="font-quant text-xs text-[var(--quant-negative)]">{result.error}</p>
      )}
    </section>
  );
}
