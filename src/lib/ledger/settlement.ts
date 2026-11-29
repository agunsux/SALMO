export type Market = 'ML' | 'AH' | 'OU' | 'BTTS';
export type Outcome = 'WIN' | 'HALF_WIN' | 'PUSH' | 'HALF_LOSS' | 'LOSS' | 'VOID';

export function pnlUnits(result: Outcome, odds: number): number {
  if (!Number.isFinite(odds) || odds <= 1) throw new Error('Invalid odds');
  return { WIN: odds - 1, HALF_WIN: (odds - 1) / 2, PUSH: 0, VOID: 0, HALF_LOSS: -.5, LOSS: -1 }[result];
}

export function settle(home: number, away: number, market: Market, line: number | null, side: string, odds: number) {
  if (![home, away].every(n => Number.isSafeInteger(n) && n >= 0)) throw new Error('Invalid score');
  const sides = { ML: ['HOME', 'DRAW', 'AWAY'], AH: ['HOME', 'AWAY'], OU: ['OVER', 'UNDER'], BTTS: ['YES', 'NO'] };
  if (!sides[market].includes(side)) throw new Error('Invalid selection');
  let status: Outcome;
  if (market === 'ML') status = side === (home > away ? 'HOME' : away > home ? 'AWAY' : 'DRAW') ? 'WIN' : 'LOSS';
  else if (market === 'BTTS') status = (home > 0 && away > 0) === (side === 'YES') ? 'WIN' : 'LOSS';
  else {
    const q = (line ?? NaN) * 4;
    if (!Number.isSafeInteger(q) || (market === 'OU' && (q < 2 || q > 18))) throw new Error('Invalid Asian line');
    const diff = market === 'OU' ? (4 * (home + away) - q) * (side === 'OVER' ? 1 : -1)
      : 4 * (home - away) * (side === 'HOME' ? 1 : -1) + q;
    const offset = Math.abs(q % 2);
    status = (['LOSS', 'HALF_LOSS', 'PUSH', 'HALF_WIN', 'WIN'] as const)[2 + Math.sign(diff - offset) + Math.sign(diff + offset)];
  }
  return { status, pnl: pnlUnits(status, odds) };
}

export const settleAsianTotal = (h: number, a: number, l: number, s: string, o: number) => settle(h, a, 'OU', l, s, o);
export const settleAsianHandicap = (h: number, a: number, l: number, s: string, o: number) => settle(h, a, 'AH', l, s, o);
export const settleMoneyline = (h: number, a: number, s: string, o: number) => settle(h, a, 'ML', null, s, o);
export const settleBtts = (h: number, a: number, s: string, o: number) => settle(h, a, 'BTTS', null, s, o);

export function exactEv(probabilities: Partial<Record<Outcome, number>>, odds: number): number {
  return (Object.entries(probabilities) as [Outcome, number][]).reduce((ev, [s, p]) => ev + p * pnlUnits(s, odds), 0);
}