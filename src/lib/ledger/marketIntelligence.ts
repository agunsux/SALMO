import type { LedgerPick } from './ledgerQueries';

export interface MarketDriftRow {
  pick_id: string;
  league_code: string;
  match_label: string;
  final_score?: string | null;
  selection: string;
  kickoff_utc: string;
  settled_at: string | null;
  opening_fair_odds: number;
  opening_fair_prob: number;
  closing_fair_odds: number | null;
  closing_sharp_prob: number | null;
  drift_pct_pts: number | null;
  clv_pct: number | null;
  direction: 'steamed' | 'drifted' | 'flat';
}

export interface WeeklySettlementRecap {
  window_days: number;
  settled_count: number;
  wins: number;
  losses: number;
  voids: number;
  net_pnl_units: number;
  win_rate_pct: number;
  mean_clv_pct: number | null;
  by_league: Array<{
    league_code: string;
    settled_count: number;
    net_pnl_units: number;
    mean_clv_pct: number | null;
  }>;
}

export interface MiniKellyResult {
  evPct: number;
  fullKellyPct: number;
  fractionPct: number;
  recommendedStake: number;
  isPositiveEv: boolean;
}

export interface NoSignalCopy {
  badge: string;
  title: string;
  subtitle: string;
  filterNote: string;
  driftTitle: string;
  driftSubtitle: string;
  driftEmpty: string;
  recapTitle: string;
  recapSubtitle: string;
  recapEmpty: string;
  kellyTitle: string;
  kellySubtitle: string;
  kellyBankrollLabel: string;
  kellyProbLabel: string;
  kellyOddsLabel: string;
  kellyFractionLabel: string;
  kellyStakeLabel: string;
  kellyEvLabel: string;
  kellyNoBet: string;
  kellyToolsCta: string;
  steamedLabel: string;
  driftedLabel: string;
  flatLabel: string;
}

export function getNoSignalCopy(locale: string): NoSignalCopy {
  if (locale === 'id') {
    return {
      badge: 'DISIPLIN BANKROLL • SCANNER AKTIF',
      title: 'Tidak Ada Sinyal +EV Hari Ini — Disiplin Melindungi Bankroll',
      subtitle:
        'Scanner SALMO terus memantau odds pembukaan vs probabilitas tajam setiap hari. Kami tidak memaksakan pick saat nilai pasar di bawah ambang batas edge — menahan diri dari taruhan -EV adalah bagian inti keunggulan jangka panjang.',
      filterNote: 'Filter Anda tidak menemukan sinyal aktif — menampilkan ringkasan pasar terkini sebagai konteks.',
      driftTitle: 'Pergerakan Pasar Terkini (Opening vs Closing Sharp)',
      driftSubtitle: 'Sumber: public.salmo_picks_ledger (terbaru)',
      driftEmpty: 'Belum ada data closing sharp terbaru pada arsip.',
      recapTitle: 'Rekapitulasi Penyelesaian 7 Hari Terakhir',
      recapSubtitle: '1-unit flat audit dari ledger publik',
      recapEmpty: 'Belum ada pick selesai dalam 7 hari terakhir.',
      kellyTitle: 'Kalkulator Mini Bankroll & Fractional Kelly',
      kellySubtitle: 'Uji ukuran taruhan aman saat menunggu sinyal +EV berikutnya.',
      kellyBankrollLabel: 'Bankroll',
      kellyProbLabel: 'Win Prob (%)',
      kellyOddsLabel: 'Decimal Odds',
      kellyFractionLabel: 'Fraksi Kelly',
      kellyStakeLabel: 'Rekomendasi Stake',
      kellyEvLabel: 'Expected Value',
      kellyNoBet: 'Jangan Pasang (0.00 — Non +EV)',
      kellyToolsCta: 'Buka Kalkulator Devig & Kelly Lengkap →',
      steamedLabel: 'Steam (Sharp turun)',
      driftedLabel: 'Drift (Sharp naik)',
      flatLabel: 'Stabil',
    };
  }

  return {
    badge: 'BANKROLL DISCIPLINE • SCANNER ARMED',
    title: 'No +EV Edge Today — Discipline Protects Bankroll',
    subtitle:
      'SALMO only publishes bets when calibrated Dixon-Coles probabilities beat sharp benchmark prices after vig removal. Passing on negative-EV slates preserves capital for verified edges.',
    filterNote: 'No active matches match your current filter — showing recent sharp market intelligence instead.',
    driftTitle: 'Recent Market Drift (Opening Fair vs Closing Sharp)',
    driftSubtitle: 'Source: public.salmo_picks_ledger (latest sealed)',
    driftEmpty: 'No recent closing sharp line data recorded yet.',
    recapTitle: '7-Day Settled Ledger Recap',
    recapSubtitle: 'Flat 1-unit verified public ledger',
    recapEmpty: 'No picks settled inside the last 7 days.',
    kellyTitle: 'Mini Bankroll & Fractional Kelly Sizing',
    kellySubtitle: 'Stress-test position sizing while waiting for the next +EV edge.',
    kellyBankrollLabel: 'Bankroll',
    kellyProbLabel: 'Win Prob (%)',
    kellyOddsLabel: 'Decimal Odds',
    kellyFractionLabel: 'Kelly Fraction',
    kellyStakeLabel: 'Suggested Stake',
    kellyEvLabel: 'Expected Value',
    kellyNoBet: 'Pass (0.00 — No +EV Edge)',
    kellyToolsCta: 'Open Full Devig & Kelly Lab →',
    steamedLabel: 'Steamed',
    driftedLabel: 'Drifted',
    flatLabel: 'Flat',
  };
}

export function extractRecentMarketDrift(
  rows: ReadonlyArray<
    Pick<
      LedgerPick,
      | 'pick_id'
      | 'league_code'
      | 'final_score'
      | 'home_team'
      | 'away_team'
      | 'selection'
      | 'kickoff_utc'
      | 'settled_at'
      | 'sharp_fair_odds'
      | 'closing_sharp_prob'
      | 'clv_pct'
    >
  >,
  limit = 5
): MarketDriftRow[] {
  const candidates = rows.filter(
    r =>
      Number.isFinite(Number(r.sharp_fair_odds)) &&
      Number(r.sharp_fair_odds) > 1 &&
      (r.closing_sharp_prob !== null || r.clv_pct !== null)
  );

  const source = candidates.length > 0 ? candidates : rows.filter(r => Number(r.sharp_fair_odds) > 1);

  return source
    .slice()
    .sort((a, b) => {
      const tb = Date.parse(b.settled_at || b.kickoff_utc || '') || 0;
      const ta = Date.parse(a.settled_at || a.kickoff_utc || '') || 0;
      return tb - ta;
    })
    .slice(0, limit)
    .map(r => {
      const openOdds = Number(r.sharp_fair_odds);
      const openProb = openOdds > 1 ? 1 / openOdds : 0;
      const closeProb =
        r.closing_sharp_prob !== null && r.closing_sharp_prob !== undefined && Number(r.closing_sharp_prob) > 0
          ? Number(r.closing_sharp_prob)
          : null;
      const closeOdds = closeProb && closeProb > 0 ? Number((1 / closeProb).toFixed(2)) : null;
      const driftPctPts = closeProb !== null ? Number(((closeProb - openProb) * 100).toFixed(2)) : null;
      const clvPct =
        r.clv_pct !== null && r.clv_pct !== undefined && Number.isFinite(Number(r.clv_pct))
          ? Number(Number(r.clv_pct).toFixed(2))
          : null;

      let direction: MarketDriftRow['direction'] = 'flat';
      if (driftPctPts !== null) {
        if (driftPctPts >= 0.5) direction = 'steamed';
        else if (driftPctPts <= -0.5) direction = 'drifted';
      } else if (clvPct !== null) {
        if (clvPct >= 0.5) direction = 'steamed';
        else if (clvPct <= -0.5) direction = 'drifted';
      }

      return {
        pick_id: r.pick_id,
        league_code: r.league_code,
        final_score: r.final_score,
        match_label: `${r.home_team} vs ${r.away_team}`,
        selection: r.selection,
        kickoff_utc: r.kickoff_utc,
        settled_at: r.settled_at,
        opening_fair_odds: Number(openOdds.toFixed(2)),
        opening_fair_prob: Number((openProb * 100).toFixed(1)),
        closing_fair_odds: closeOdds,
        closing_sharp_prob: closeProb !== null ? Number((closeProb * 100).toFixed(1)) : null,
        drift_pct_pts: driftPctPts,
        clv_pct: clvPct,
        direction,
      };
    });
}

export function computeWeeklySettlementRecap(
  rows: ReadonlyArray<
    Pick<LedgerPick, 'league_code' | 'settlement_status' | 'settled_at' | 'kickoff_utc' | 'pnl_units' | 'clv_pct'>
  >,
  nowMs = Date.now(),
  windowDays = 7
): WeeklySettlementRecap {
  const cutoffMs = nowMs - windowDays * 86_400_000;
  const recent = rows.filter(r => {
    if (r.settlement_status === 'PENDING') return false;
    const ts = Date.parse(r.settled_at || r.kickoff_utc || '');
    return Number.isFinite(ts) && ts >= cutoffMs && ts <= nowMs + 86_400_000;
  });

  let wins = 0;
  let losses = 0;
  let voids = 0;
  let netPnl = 0;
  const clvs: number[] = [];
  const byLeagueMap = new Map<
    string,
    { settled_count: number; net_pnl_units: number; clvs: number[] }
  >();

  for (const r of recent) {
    const status = String(r.settlement_status || '').toUpperCase();
    const pnl = Number(r.pnl_units ?? 0);
    if (status.includes('VOID') || status.includes('PUSH')) {
      voids += 1;
    } else if (pnl > 0) {
      wins += 1;
    } else if (pnl < 0) {
      losses += 1;
    } else {
      voids += 1;
    }
    netPnl += pnl;

    const entry = byLeagueMap.get(r.league_code) ?? {
      settled_count: 0,
      net_pnl_units: 0,
      clvs: [],
    };
    entry.settled_count += 1;
    entry.net_pnl_units += pnl;

    if (r.clv_pct !== null && r.clv_pct !== undefined && Number.isFinite(Number(r.clv_pct))) {
      const c = Number(r.clv_pct);
      clvs.push(c);
      entry.clvs.push(c);
    }
    byLeagueMap.set(r.league_code, entry);
  }

  const graded = wins + losses;
  const meanClvPct =
    clvs.length > 0 ? Number((clvs.reduce((a, b) => a + b, 0) / clvs.length).toFixed(2)) : null;

  const byLeague = Array.from(byLeagueMap.entries())
    .map(([league_code, v]) => ({
      league_code,
      settled_count: v.settled_count,
      net_pnl_units: Number(v.net_pnl_units.toFixed(2)),
      mean_clv_pct:
        v.clvs.length > 0
          ? Number((v.clvs.reduce((a, b) => a + b, 0) / v.clvs.length).toFixed(2))
          : null,
    }))
    .sort((a, b) => b.net_pnl_units - a.net_pnl_units);

  return {
    window_days: windowDays,
    settled_count: recent.length,
    wins,
    losses,
    voids,
    net_pnl_units: Number(netPnl.toFixed(2)),
    win_rate_pct: graded > 0 ? Number(((wins / graded) * 100).toFixed(1)) : 0,
    mean_clv_pct: meanClvPct,
    by_league: byLeague,
  };
}

export function computeMiniKelly(params: {
  bankroll: number;
  winProbPct: number;
  decimalOdds: number;
  kellyFraction: number;
  maxCapPct?: number;
}): MiniKellyResult {
  const bankroll = Math.max(0, Number(params.bankroll) || 0);
  const p = Math.min(0.99, Math.max(0.01, (Number(params.winProbPct) || 0) / 100));
  const odds = Number(params.decimalOdds) || 0;
  const kellyFraction = Math.min(1, Math.max(0.05, Number(params.kellyFraction) || 0.25));
  const maxCapPct = params.maxCapPct ?? 5;

  if (odds <= 1.01) {
    return {
      evPct: -100,
      fullKellyPct: 0,
      fractionPct: 0,
      recommendedStake: 0,
      isPositiveEv: false,
    };
  }

  const ev = p * odds - 1;
  const fullKelly = ev > 0 ? ev / (odds - 1) : 0;
  const rawFractionPct = fullKelly * kellyFraction * 100;
  const cappedFractionPct = Math.min(maxCapPct, Math.max(0, rawFractionPct));
  const recommendedStake = bankroll * (cappedFractionPct / 100);

  return {
    evPct: Number((ev * 100).toFixed(2)),
    fullKellyPct: Number((fullKelly * 100).toFixed(2)),
    fractionPct: Number(cappedFractionPct.toFixed(2)),
    recommendedStake: Number(recommendedStake.toFixed(2)),
    isPositiveEv: ev > 0,
  };
}
