/**
 * Pure deterministic quantitative math utilities for SALMO SEO calculators.
 * Zero DB calls, zero external API calls, safe validation guards for all inputs.
 * Parity aligned with `pipelines/archive/transform/devig.py` (Shin 3-way & Power 2/3-way).
 */

export const MIN_VALID_DECIMAL_ODDS = 1.01;

export type DevigMethod = 'multiplicative' | 'power' | 'shin';

export interface DevigOutcome {
  valid: true;
  method: DevigMethod;
  overround: number;
  overroundPct: number;
  fairProbs: number[];
  fairOdds: number[];
  exponentK?: number;
  shinZ?: number;
  fallbackUsed?: boolean;
}

export interface InvalidMathResult {
  valid: false;
  error: string;
}

export type DevigResponse = DevigOutcome | InvalidMathResult;

function validateOddsList(odds: number[]): InvalidMathResult | null {
  if (!Array.isArray(odds) || (odds.length !== 2 && odds.length !== 3)) {
    return { valid: false, error: 'Provide exactly 2 or 3 decimal odds values.' };
  }
  for (const o of odds) {
    if (typeof o !== 'number' || !Number.isFinite(o) || o < MIN_VALID_DECIMAL_ODDS) {
      return {
        valid: false,
        error: `All decimal odds must be finite numbers >= ${MIN_VALID_DECIMAL_ODDS.toFixed(2)}.`,
      };
    }
  }
  return null;
}

export function devigMultiplicative(odds: number[]): DevigResponse {
  const err = validateOddsList(odds);
  if (err) return err;

  const q = odds.map((o) => 1 / o);
  const s = q.reduce((a, b) => a + b, 0);
  const fairProbs = q.map((qi) => qi / s);
  return {
    valid: true,
    method: 'multiplicative',
    overround: s,
    overroundPct: (s - 1) * 100,
    fairProbs,
    fairOdds: fairProbs.map((p) => 1 / p),
  };
}

export function devigPower(odds: number[]): DevigResponse {
  const err = validateOddsList(odds);
  if (err) return err;

  const q = odds.map((o) => 1 / o);
  const s = q.reduce((a, b) => a + b, 0);
  const overroundPct = (s - 1) * 100;

  if (Math.abs(s - 1) <= 1e-12) {
    return {
      valid: true,
      method: 'power',
      overround: s,
      overroundPct,
      fairProbs: q,
      fairOdds: q.map((p) => 1 / p),
      exponentK: 1.0,
    };
  }

  const obj = (k: number) => q.reduce((acc, qi) => acc + Math.pow(qi, k), 0) - 1;
  let lo = 1e-6;
  let hi = 2.0;
  while (obj(hi) > 0 && hi < 1e6) {
    hi *= 2;
  }
  if (obj(lo) < 0 || obj(hi) > 0) {
    const mult = devigMultiplicative(odds);
    if (!mult.valid) return mult;
    return { ...mult, method: 'power', exponentK: 1.0, fallbackUsed: true };
  }

  for (let i = 0; i < 100; i++) {
    const mid = 0.5 * (lo + hi);
    const fm = obj(mid);
    if (Math.abs(fm) <= 1e-12 || hi - lo <= 1e-12) {
      lo = hi = mid;
      break;
    }
    if (fm > 0) lo = mid;
    else hi = mid;
  }

  const kStar = 0.5 * (lo + hi);
  const raw = q.map((qi) => Math.pow(qi, kStar));
  const total = raw.reduce((a, b) => a + b, 0);
  const fairProbs = raw.map((p) => p / total);
  return {
    valid: true,
    method: 'power',
    overround: s,
    overroundPct,
    fairProbs,
    fairOdds: fairProbs.map((p) => 1 / p),
    exponentK: kStar,
  };
}

export function devigShin(odds: number[]): DevigResponse {
  const err = validateOddsList(odds);
  if (err) return err;

  const q = odds.map((o) => 1 / o);
  const s = q.reduce((a, b) => a + b, 0);
  const overroundPct = (s - 1) * 100;

  // Zero-vig or slight arbitrage: Shin z >= 0 is undefined; fall back to Power
  if (s <= 1.0 + 1e-12) {
    const pwr = devigPower(odds);
    if (!pwr.valid) return pwr;
    return {
      ...pwr,
      method: 'shin',
      shinZ: 0.0,
      fallbackUsed: true,
    };
  }

  const shinProbs = (z: number) => {
    const denom = 2 * (1 - z);
    return q.map((qi) => {
      const disc = z * z + (4 * (1 - z) * qi * qi) / s;
      return (Math.sqrt(Math.max(disc, 0)) - z) / denom;
    });
  };
  const shinObj = (z: number) => shinProbs(z).reduce((a, b) => a + b, 0) - 1;

  let lo = 0.0;
  let hi = 1.0 - 1e-9;
  const fLo = shinObj(lo);
  const fHi = shinObj(hi);
  if (!Number.isFinite(fLo) || !Number.isFinite(fHi) || fLo * fHi > 0) {
    const pwr = devigPower(odds);
    if (!pwr.valid) return pwr;
    return { ...pwr, method: 'shin', shinZ: 0.0, fallbackUsed: true };
  }

  for (let i = 0; i < 120; i++) {
    const mid = 0.5 * (lo + hi);
    const fm = shinObj(mid);
    if (Math.abs(fm) <= 1e-12 || hi - lo <= 1e-12) {
      lo = hi = mid;
      break;
    }
    if (fm > 0) lo = mid;
    else hi = mid;
  }

  const zStar = 0.5 * (lo + hi);
  const raw = shinProbs(zStar);
  const total = raw.reduce((a, b) => a + b, 0);
  if (!Number.isFinite(total) || total <= 0 || raw.some((p) => !Number.isFinite(p) || p <= 0)) {
    const pwr = devigPower(odds);
    if (!pwr.valid) return pwr;
    return { ...pwr, method: 'shin', shinZ: 0.0, fallbackUsed: true };
  }

  const fairProbs = raw.map((p) => p / total);
  return {
    valid: true,
    method: 'shin',
    overround: s,
    overroundPct,
    fairProbs,
    fairOdds: fairProbs.map((p) => 1 / p),
    shinZ: zStar,
  };
}

export function devigAllMethods(odds: number[]) {
  const multiplicative = devigMultiplicative(odds);
  const power = devigPower(odds);
  const shin = devigShin(odds);
  if (!multiplicative.valid) return { valid: false as const, error: multiplicative.error };
  if (!power.valid) return { valid: false as const, error: power.error };
  if (!shin.valid) return { valid: false as const, error: shin.error };
  return {
    valid: true as const,
    overround: multiplicative.overround,
    overroundPct: multiplicative.overroundPct,
    multiplicative,
    power,
    shin,
  };
}

export interface ClvInput {
  takenOdds: number;
  closingFairOdds?: number;
  closingMarketOdds?: number[];
  targetIndex?: number;
  devigMethod?: 'power' | 'shin';
}

export interface ClvSuccess {
  valid: true;
  takenOdds: number;
  closingFairOdds: number;
  closingFairProb: number;
  takenImpliedProb: number;
  clvPct: number;
  probEdgePp: number;
  devigMethodUsed: 'direct_fair' | 'power' | 'shin';
  overroundPct: number | null;
  interpretation: string;
}

export function calculateClv(input: ClvInput): ClvSuccess | InvalidMathResult {
  const { takenOdds, closingFairOdds, closingMarketOdds, targetIndex = 0, devigMethod = 'shin' } = input;
  if (typeof takenOdds !== 'number' || !Number.isFinite(takenOdds) || takenOdds < MIN_VALID_DECIMAL_ODDS) {
    return { valid: false, error: `Taken decimal odds must be >= ${MIN_VALID_DECIMAL_ODDS.toFixed(2)}.` };
  }

  let fairOdds: number;
  let devigMethodUsed: 'direct_fair' | 'power' | 'shin' = 'direct_fair';
  let overroundPct: number | null = null;

  if (closingMarketOdds && closingMarketOdds.length > 0) {
    const devigRes = devigMethod === 'power' ? devigPower(closingMarketOdds) : devigShin(closingMarketOdds);
    if (!devigRes.valid) return devigRes;
    const idx = Math.max(0, Math.min(targetIndex, devigRes.fairOdds.length - 1));
    fairOdds = devigRes.fairOdds[idx];
    devigMethodUsed = devigMethod;
    overroundPct = devigRes.overroundPct;
  } else {
    if (
      typeof closingFairOdds !== 'number' ||
      !Number.isFinite(closingFairOdds) ||
      closingFairOdds < MIN_VALID_DECIMAL_ODDS
    ) {
      return {
        valid: false,
        error: `Closing fair decimal odds must be >= ${MIN_VALID_DECIMAL_ODDS.toFixed(2)}.`,
      };
    }
    fairOdds = closingFairOdds;
  }

  const closingFairProb = 1 / fairOdds;
  const takenImpliedProb = 1 / takenOdds;
  const clvPct = (takenOdds / fairOdds - 1) * 100;
  const probEdgePp = (closingFairProb - takenImpliedProb) * 100;

  let interpretation: string;
  if (clvPct >= 2.0) {
    interpretation = 'Strong positive CLV: taken price meaningfully beat the closing fair benchmark.';
  } else if (clvPct > 0) {
    interpretation = 'Modest positive CLV: price beat the closing fair line before variance.';
  } else if (Math.abs(clvPct) < 1e-6) {
    interpretation = 'Neutral CLV: taken price matched the closing fair benchmark exactly.';
  } else {
    interpretation = 'Negative CLV: taken price was worse than the closing fair benchmark.';
  }

  return {
    valid: true,
    takenOdds,
    closingFairOdds: fairOdds,
    closingFairProb,
    takenImpliedProb,
    clvPct,
    probEdgePp,
    devigMethodUsed,
    overroundPct,
    interpretation,
  };
}

export interface Kelly5OutcomeInput {
  decimalOdds: number;
  pFullWin: number;
  pHalfWin?: number;
  pPush?: number;
  pHalfLoss?: number;
  pFullLoss?: number;
  bankroll?: number;
  maxCapPct?: number;
}

export interface Kelly5OutcomeSuccess {
  valid: true;
  decimalOdds: number;
  probabilities: {
    fullWin: number;
    halfWin: number;
    push: number;
    halfLoss: number;
    fullLoss: number;
  };
  effectiveWinWeight: number;
  effectiveLossWeight: number;
  activeStakeRatio: number;
  pushAdjustedFairOdds: number | null;
  trueEvRatio: number;
  trueEvPct: number;
  fullKellyPct: number;
  halfKellyPct: number;
  quarterKellyPct: number;
  recommendedStakePct: number;
  estimatedStake: number;
  recommendedStake: number;
  returnStdDev: number;
  expectedLogGrowthPct: number;
  drawdown50ProbPct: {
    full: number;
    half: number;
    quarter: number;
  };
}

export function calculateExactKelly5Outcome(
  input: Kelly5OutcomeInput
): Kelly5OutcomeSuccess | InvalidMathResult {
  const {
    decimalOdds,
    pFullWin,
    pHalfWin = 0,
    pPush = 0,
    pHalfLoss = 0,
    pFullLoss,
    bankroll = 1000,
    maxCapPct = 3.0,
  } = input;

  if (typeof decimalOdds !== 'number' || !Number.isFinite(decimalOdds) || decimalOdds < MIN_VALID_DECIMAL_ODDS) {
    return { valid: false, error: `Decimal odds must be >= ${MIN_VALID_DECIMAL_ODDS.toFixed(2)}.` };
  }
  if (!Number.isFinite(bankroll) || bankroll < 0) {
    return { valid: false, error: 'Bankroll must be a non-negative number.' };
  }
  if (!Number.isFinite(maxCapPct) || maxCapPct <= 0 || maxCapPct > 100) {
    return { valid: false, error: 'Max cap percentage must be in (0, 100].' };
  }

  const computedFullLoss =
    pFullLoss !== undefined ? pFullLoss : 1 - (pFullWin + pHalfWin + pPush + pHalfLoss);
  const probs = [pFullWin, pHalfWin, pPush, pHalfLoss, computedFullLoss];
  if (probs.some((p) => typeof p !== 'number' || !Number.isFinite(p) || p < -1e-9)) {
    return { valid: false, error: 'All outcome probabilities must be finite and non-negative.' };
  }
  const normalizedProbs = probs.map((p) => Math.max(0, p));
  const sumP = normalizedProbs.reduce((a, b) => a + b, 0);
  if (Math.abs(sumP - 1.0) > 1e-3) {
    return {
      valid: false,
      error: `Outcome probabilities must sum to 1.00 (currently ${sumP.toFixed(4)}).`,
    };
  }
  const [pfw, phw, pp, phl, pfl] = normalizedProbs.map((p) => p / sumP);

  const b = decimalOdds - 1;
  const returns = [b, 0.5 * b, 0, -0.5, -1];
  const W = pfw + 0.5 * phw;
  const L = pfl + 0.5 * phl;
  const R = W + L;
  const pushAdjustedFairOdds = W > 0 ? R / W : null;
  const trueEvRatio = W * b - L;
  const trueEvPct = trueEvRatio * 100;

  const meanReturn = trueEvRatio;
  const variance = [pfw, phw, pp, phl, pfl].reduce(
    (acc, p, idx) => acc + p * Math.pow(returns[idx] - meanReturn, 2),
    0
  );
  const returnStdDev = Math.sqrt(Math.max(0, variance));

  let fullKelly = 0;
  let expectedLogGrowth = 0;

  if (trueEvRatio > 1e-12 && (pfl > 0 || phl > 0)) {
    const derivative = (f: number) =>
      [pfw, phw, pp, phl, pfl].reduce(
        (acc, p, idx) => acc + (p * returns[idx]) / (1 + f * returns[idx]),
        0
      );

    // Upper bound ensures (1 + f * minReturn) > 0
    const minReturn = pfl > 0 ? -1 : -0.5;
    const maxFeasible = -1 / minReturn - 1e-9;
    let lo = 0;
    let hi = Math.min(0.999999, maxFeasible);

    if (derivative(hi) >= 0) {
      fullKelly = hi;
    } else {
      for (let i = 0; i < 100; i++) {
        const mid = 0.5 * (lo + hi);
        const df = derivative(mid);
        if (Math.abs(df) <= 1e-12 || hi - lo <= 1e-12) {
          lo = hi = mid;
          break;
        }
        if (df > 0) lo = mid;
        else hi = mid;
      }
      fullKelly = 0.5 * (lo + hi);
    }

    expectedLogGrowth = [pfw, phw, pp, phl, pfl].reduce(
      (acc, p, idx) => (p > 0 ? acc + p * Math.log(Math.max(1e-12, 1 + fullKelly * returns[idx])) : acc),
      0
    );
  }

  const fullKellyPct = fullKelly * 100;
  const halfKellyPct = fullKellyPct * 0.5;
  const quarterKellyPct = fullKellyPct * 0.25;
  const recommendedStakePct = Math.min(maxCapPct, quarterKellyPct);
  const estimatedStake = (bankroll * quarterKellyPct) / 100;
  const recommendedStake = (bankroll * recommendedStakePct) / 100;

  // Continuous-time Kelly drawdown probability approximation P(drop to X) = X^(2/c - 1)
  const ddProb = (fractionMultiplier: number) => {
    if (fullKelly <= 0) return 0;
    const exponent = 2 / fractionMultiplier - 1;
    return Math.pow(0.5, exponent) * 100;
  };

  return {
    valid: true,
    decimalOdds,
    probabilities: {
      fullWin: pfw,
      halfWin: phw,
      push: pp,
      halfLoss: phl,
      fullLoss: pfl,
    },
    effectiveWinWeight: W,
    effectiveLossWeight: L,
    activeStakeRatio: R,
    pushAdjustedFairOdds,
    trueEvRatio,
    trueEvPct,
    fullKellyPct,
    halfKellyPct,
    quarterKellyPct,
    recommendedStakePct,
    estimatedStake,
    recommendedStake,
    returnStdDev,
    expectedLogGrowthPct: expectedLogGrowth * 100,
    drawdown50ProbPct: {
      full: ddProb(1.0),
      half: ddProb(0.5),
      quarter: ddProb(0.25),
    },
  };
}
