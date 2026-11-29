/**
 * Pure TypeScript 2-way Power & 3-way Shin De-Vig and +EV Calculators.
 * Exact mathematical parity with Python `pipelines/scanner/pricing.py` & `pipelines/archive/transform/devig.py`.
 */

export interface DevigResult {
  fairProbs: number[];
  fairOdds: number[];
  overroundPct: number;
  method: 'power' | 'shin';
}

export function devigPower(odds: number[]): DevigResult {
  if (odds.length < 2 || odds.some((o) => !Number.isFinite(o) || o <= 1.0)) {
    throw new Error('All decimal odds must be finite numbers > 1.00');
  }
  const impliedSum = odds.reduce((acc, o) => acc + 1 / o, 0);
  const overroundPct = (impliedSum - 1) * 100;

  if (impliedSum <= 1.0 + 1e-12) {
    const raw = odds.map((o) => 1 / o);
    const total = raw.reduce((a, b) => a + b, 0);
    const fairProbs = raw.map((p) => p / total);
    return {
      fairProbs,
      fairOdds: fairProbs.map((p) => 1 / p),
      overroundPct,
      method: 'power',
    };
  }

  let lo = 0.0;
  let hi = 64.0;
  for (let i = 0; i < 65; i++) {
    const mid = (lo + hi) / 2;
    const s = odds.reduce((acc, o) => acc + Math.pow(o, -mid), 0);
    if (s > 1.0) lo = mid;
    else hi = mid;
  }
  const raw = odds.map((o) => Math.pow(o, -hi));
  const total = raw.reduce((a, b) => a + b, 0);
  const fairProbs = raw.map((p) => p / total);
  return {
    fairProbs,
    fairOdds: fairProbs.map((p) => 1 / p),
    overroundPct,
    method: 'power',
  };
}

export function devigShin3Way(odds: [number, number, number]): DevigResult {
  if (odds.some((o) => !Number.isFinite(o) || o <= 1.0)) {
    throw new Error('All 3-way decimal odds must be finite numbers > 1.00');
  }
  const q = odds.map((o) => 1 / o);
  const s = q.reduce((a, b) => a + b, 0);
  const overroundPct = (s - 1) * 100;
  if (s <= 1.0 + 1e-9) {
    const fairProbs = q.map((qi) => qi / s);
    return {
      fairProbs,
      fairOdds: fairProbs.map((p) => 1 / p),
      overroundPct,
      method: 'shin',
    };
  }

  const shinProbs = (z: number) =>
    q.map((qi) => {
      const disc = z * z + (4 * (1 - z) * qi * qi) / s;
      return (Math.sqrt(Math.max(disc, 0)) - z) / (2 * (1 - z));
    });

  let lo = 0.0;
  let hi = 0.5;
  for (let i = 0; i < 60; i++) {
    const mid = 0.5 * (lo + hi);
    const sum = shinProbs(mid).reduce((a, b) => a + b, 0);
    if (sum > 1.0) lo = mid;
    else hi = mid;
  }
  const raw = shinProbs(0.5 * (lo + hi));
  const total = raw.reduce((a, b) => a + b, 0);
  if (total <= 0 || raw.some((p) => p <= 0)) {
    return devigPower(odds);
  }
  const fairProbs = raw.map((p) => p / total);
  return {
    fairProbs,
    fairOdds: fairProbs.map((p) => 1 / p),
    overroundPct,
    method: 'shin',
  };
}

export function calculateEvPct(fairProb: number, softDecimalOdds: number): number {
  if (!Number.isFinite(fairProb) || fairProb <= 0 || fairProb >= 1) {
    throw new Error('Fair probability must be in (0, 1)');
  }
  if (!Number.isFinite(softDecimalOdds) || softDecimalOdds <= 1.0) {
    throw new Error('Soft decimal odds must be > 1.00');
  }
  return (fairProb * softDecimalOdds - 1.0) * 100.0;
}

export function kellyQuarterStakePct(fairProb: number, softDecimalOdds: number, capPct = 3.0): number {
  const b = softDecimalOdds - 1.0;
  if (b <= 0) return 0;
  const fullKelly = (fairProb * b - (1 - fairProb)) / b;
  if (fullKelly <= 0) return 0;
  return Math.min(capPct, fullKelly * 0.25 * 100);
}
