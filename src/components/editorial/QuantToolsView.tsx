'use client';

import { formatMarketLabel } from '@/lib/markets/marketLabels';
import { useMemo, useState } from 'react';
import { Calculator, Scale } from 'lucide-react';
import type { EditorialDictionary } from '@/i18n/locales';
import { calculateEvPct, devigPower, devigShin3Way, kellyQuarterStakePct } from '@/lib/odds/devig';
import { formatOdds } from '@/lib/odds/formatOdds';
import { settleAsianHandicap, settleAsianTotal } from '@/lib/ledger/settlement';
import { useEditorial } from './EditorialContext';

const ASIAN_TOTAL_LINES = [0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0, 3.25, 3.5, 3.75, 4.0, 4.25];
const ASIAN_HCP_LINES = [-2.0, -1.75, -1.5, -1.25, -1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5];

export function QuantToolsView({ dict }: { dict: EditorialDictionary }) {
  const { oddsFormat, locale } = useEditorial();

  // Tool 1: De-Vig & +EV State
  const [ways, setWays] = useState<'2way' | '3way'>('2way');
  const [o1, setO1] = useState('1.92');
  const [o2, setO2] = useState('1.98');
  const [o3, setO3] = useState('4.20');
  const [softOdds, setSoftOdds] = useState('2.05');
  const [targetSide, setTargetSide] = useState<number>(0);

  const devigCalc = useMemo(() => {
    try {
      const a = Number(o1);
      const b = Number(o2);
      const c = Number(o3);
      const s = Number(softOdds);
      const res = ways === '2way' ? devigPower([a, b]) : devigShin3Way([a, b, c]);
      const idx = Math.min(targetSide, res.fairProbs.length - 1);
      const pFair = res.fairProbs[idx];
      const ev = calculateEvPct(pFair, s);
      const kelly = kellyQuarterStakePct(pFair, s, 3.0);
      return { res, pFair, ev, kelly, error: null };
    } catch (err) {
      return { res: null, pFair: 0, ev: 0, kelly: 0, error: (err as Error).message };
    }
  }, [ways, o1, o2, o3, softOdds, targetSide]);

  // Tool 2: 5-Outcome Asian Settlement Simulator State
  const [asianMarket, setAsianMarket] = useState<'OU' | 'AH'>('OU');
  const [asianLine, setAsianLine] = useState<number>(2.25);
  const [asianSide, setAsianSide] = useState<string>('OVER');
  const [homeGoals, setHomeGoals] = useState<number>(2);
  const [awayGoals, setAwayGoals] = useState<number>(0);
  const [simOdds, setSimOdds] = useState<string>('1.96');

  const simResult = useMemo(() => {
    try {
      const o = Number(simOdds);
      if (asianMarket === 'OU') {
        return settleAsianTotal(homeGoals, awayGoals, asianLine, asianSide, o);
      }
      return settleAsianHandicap(homeGoals, awayGoals, asianLine, asianSide, o);
    } catch {
      return null;
    }
  }, [asianMarket, asianLine, asianSide, homeGoals, awayGoals, simOdds]);

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {/* Tool 1: De-Vig Fair Odds & +EV Calculator */}
      <section className="bento-card p-6">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]">
            <Calculator className="h-4 w-4" />
          </div>
          <div>
            <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
              {dict.tools.devigTitle}
            </h2>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">
              {ways === '2way' ? `2-Way Power Method (${formatMarketLabel('AH', locale)} / ${formatMarketLabel('OU', locale)})` : `3-Way Shin Method (${formatMarketLabel('ML', locale)})`}
            </p>
          </div>
        </div>

        <div className="mt-5 inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          <button
            type="button"
            onClick={() => {
              setWays('2way');
              setTargetSide(0);
            }}
            className={`rounded-full px-3.5 py-1 ${
              ways === '2way' ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm' : 'text-[var(--text-secondary)]'
            }`}
          >
            2-Way (Power)
          </button>
          <button
            type="button"
            onClick={() => setWays('3way')}
            className={`rounded-full px-3.5 py-1 ${
              ways === '3way' ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm' : 'text-[var(--text-secondary)]'
            }`}
          >
            3-Way (Shin)
          </button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
          <label className="block">
            <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">
              Sharp {ways === '2way' ? 'Side A' : 'Home (1)'}
            </span>
            <input
              type="number"
              step="0.01"
              value={o1}
              onChange={(e) => setO1(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
          <label className="block">
            <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">
              Sharp {ways === '2way' ? 'Side B' : 'Draw (X)'}
            </span>
            <input
              type="number"
              step="0.01"
              value={o2}
              onChange={(e) => setO2(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
          {ways === '3way' && (
            <label className="block">
              <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Sharp Away (2)</span>
              <input
                type="number"
                step="0.01"
                value={o3}
                onChange={(e) => setO3(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
              />
            </label>
          )}
        </div>

        <div className="mt-3 grid grid-cols-2 gap-3">
          <label className="block">
            <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Target Side</span>
            <select
              value={targetSide}
              onChange={(e) => setTargetSide(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            >
              <option value={0}>{ways === '2way' ? 'Side A (Over / Home)' : 'Home (1)'}</option>
              <option value={1}>{ways === '2way' ? 'Side B (Under / Away)' : 'Draw (X)'}</option>
              {ways === '3way' && <option value={2}>Away (2)</option>}
            </select>
          </label>
          <label className="block">
            <span className="font-quant text-[10px] uppercase text-[var(--accent-terracotta)]">
              Best Soft Bookmaker Odds
            </span>
            <input
              type="number"
              step="0.01"
              value={softOdds}
              onChange={(e) => setSoftOdds(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--accent-terracotta-border)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm font-semibold text-[var(--text-primary)]"
            />
          </label>
        </div>

        {devigCalc.res ? (
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="bento-subtle p-3">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Fair Odds</p>
              <p className="font-quant mt-1 text-base font-bold text-[var(--text-primary)]">
                <span translate="no" className="notranslate">{formatOdds(1 / devigCalc.pFair, oddsFormat)}</span>
              </p>
              <p className="font-quant text-[10px] text-[var(--text-secondary)]">
                <span translate="no" className="notranslate">{(devigCalc.pFair * 100).toFixed(2)}</span>%
              </p>
            </div>
            <div className="bento-subtle p-3">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Sharp Vig</p>
              <p className="font-quant mt-1 text-base font-bold text-[var(--text-primary)]">
                <span translate="no" className="notranslate">{devigCalc.res.overroundPct.toFixed(2)}</span>%
              </p>
            </div>
            <div className="bento-subtle p-3">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Expected EV</p>
              <p
                className="font-quant mt-1 text-base font-bold"
                style={{ color: devigCalc.ev > 0 ? 'var(--quant-positive)' : 'var(--quant-negative)' }}
              >
                {devigCalc.ev > 0 ? '+' : ''}
                <span translate="no" className="notranslate">{devigCalc.ev.toFixed(2)}</span>%
              </p>
            </div>
            <div className="bento-subtle p-3">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">0.25x Kelly</p>
              <p className="font-quant mt-1 text-base font-bold text-[var(--accent-terracotta)]">
                <span translate="no" className="notranslate">{devigCalc.kelly.toFixed(2)}</span>%
              </p>
            </div>
          </div>
        ) : (
          <p className="mt-4 font-quant text-xs text-[var(--quant-negative)]">{devigCalc.error}</p>
        )}
      </section>

      {/* Tool 2: Asian Handicap & Asian Totals 5-Outcome Settlement Simulator */}
      <section className="bento-card p-6">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]">
            <Scale className="h-4 w-4" />
          </div>
          <div>
            <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
              {dict.tools.asianTitle}
            </h2>
            <p className="font-quant text-[11px] text-[var(--text-secondary)]">
              Exact Win / Half-Win / Push / Half-Loss / Loss (1.00 U Flat)
            </p>
          </div>
        </div>

        <div className="mt-5 inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          <button
            type="button"
            onClick={() => {
              setAsianMarket('OU');
              setAsianLine(2.25);
              setAsianSide('OVER');
            }}
            className={`rounded-full px-3.5 py-1 ${
              asianMarket === 'OU' ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm' : 'text-[var(--text-secondary)]'
            }`}
          >
            {formatMarketLabel('OU', locale)} (0.75–4.25)
          </button>
          <button
            type="button"
            onClick={() => {
              setAsianMarket('AH');
              setAsianLine(-0.75);
              setAsianSide('HOME');
            }}
            className={`rounded-full px-3.5 py-1 ${
              asianMarket === 'AH' ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm' : 'text-[var(--text-secondary)]'
            }`}
          >
            {formatMarketLabel('AH', locale)} (-2.0..+1.5)
          </button>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-3">
          <label className="block">
            <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Line</span>
            <select
              value={asianLine}
              onChange={(e) => setAsianLine(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            >
              {(asianMarket === 'OU' ? ASIAN_TOTAL_LINES : ASIAN_HCP_LINES).map((l) => (
                <option key={l} value={l}>
                  {asianMarket === 'AH' && l > 0 ? `+${l}` : l}
                </option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Selection</span>
            <select
              value={asianSide}
              onChange={(e) => setAsianSide(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            >
              {asianMarket === 'OU' ? (
                <>
                  <option value="OVER">OVER</option>
                  <option value="UNDER">UNDER</option>
                </>
              ) : (
                <>
                  <option value="HOME">HOME</option>
                  <option value="AWAY">AWAY</option>
                </>
              )}
            </select>
          </label>
          <label className="block">
            <span className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">Decimal Odds</span>
            <input
              type="number"
              step="0.01"
              value={simOdds}
              onChange={(e) => setSimOdds(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-2 font-quant text-sm text-[var(--text-primary)]"
            />
          </label>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-4">
          <label className="block">
            <span className="flex justify-between font-quant text-[11px] text-[var(--text-secondary)]">
              <span>Home Goals</span>
              <strong className="text-[var(--text-primary)]">{homeGoals}</strong>
            </span>
            <input
              type="range"
              min={0}
              max={6}
              value={homeGoals}
              onChange={(e) => setHomeGoals(Number(e.target.value))}
              className="mt-1 w-full accent-[var(--accent-terracotta)]"
            />
          </label>
          <label className="block">
            <span className="flex justify-between font-quant text-[11px] text-[var(--text-secondary)]">
              <span>Away Goals</span>
              <strong className="text-[var(--text-primary)]">{awayGoals}</strong>
            </span>
            <input
              type="range"
              min={0}
              max={6}
              value={awayGoals}
              onChange={(e) => setAwayGoals(Number(e.target.value))}
              className="mt-1 w-full accent-[var(--accent-terracotta)]"
            />
          </label>
        </div>

        {simResult && (
          <div className="mt-5 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4">
            <div>
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">
                Simulated Full-Time Score: {homeGoals} – {awayGoals} (Total {homeGoals + awayGoals})
              </p>
              <p className="font-display mt-1 text-xl font-extrabold text-[var(--text-primary)]">
                {simResult.status.replaceAll('_', ' ')}
              </p>
            </div>
            <div className="text-right">
              <p className="font-quant text-[10px] uppercase text-[var(--text-secondary)]">1.00 U Net PnL</p>
              <p
                className="font-quant mt-1 text-2xl font-bold"
                style={{
                  color:
                    simResult.pnl > 0
                      ? 'var(--quant-positive)'
                      : simResult.pnl < 0
                      ? 'var(--quant-negative)'
                      : 'var(--quant-warning)',
                }}
              >
                {simResult.pnl > 0 ? '+' : ''}
                <span translate="no" className="notranslate">{simResult.pnl.toFixed(2)}</span> U
              </p>
            </div>
          </div>
        )}

        <p className="font-quant mt-4 text-[11px] text-[var(--text-tertiary)]">{dict.tools.computeNote}</p>
      </section>
    </div>
  );
}
