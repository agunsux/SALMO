import { scoreFields } from '@/lib/ledger/finalScore';
import { latestSealedPicks, loadHistoricalAuditPreview, settled, summary, clvBenchmarks } from '@/lib/ledger/ledgerQueries';
import { buildMatchSlug } from '@/lib/ledger/matchSlug';
import { isPublicOpenAccess } from '@/lib/ledger/openAccess';
import { buildValidationGatesStatus, computeRoiConfidence95 } from '@/lib/ledger/statisticalConfidence';
import { SITE_ORIGIN } from '@/lib/seo/metadata';
import { getPublicChainSeal } from '@/lib/ledger/chainSeal';

export const dynamic = 'force-dynamic';

/**
 * GET /api/public/proof
 * Read-only GEO & machine-readable verification feed backed strictly by Supabase + static OOS audit JSON.
 * Consumes 0 external OddsPapi / The Odds API credits.
 */
export async function GET() {
  try {
    const [sum, latest, auditPreview, chain, clv, firstSettled] = await Promise.all([
      summary(),
      latestSealedPicks(10),
      Promise.resolve(loadHistoricalAuditPreview()),
      getPublicChainSeal(),
      clvBenchmarks().catch(() => null),
      settled(0).catch(() => ({ rows: [], count: 0 })),
    ]);
    const settledRows = [...firstSettled.rows];
    let settledComplete = settledRows.length === firstSettled.count;
    if (!settledComplete && firstSettled.count > 0) {
      try {
        for (let page = 1; settledRows.length < firstSettled.count; page++) {
          const next = await settled(page);
          if (!next.rows.length || next.count !== firstSettled.count) break;
          settledRows.push(...next.rows);
        }
        settledComplete = settledRows.length === firstSettled.count;
      } catch {
        settledComplete = false;
      }
    }
    const roiCi = computeRoiConfidence95(settledComplete ? settledRows : []);
    const gates = buildValidationGatesStatus({
      settledCount: Number(sum.overall.total_settled_bets ?? 0),
      pinMeanClvPct: clv?.primary_pinnacle_clv.mean_clv_pct ?? null,
      bfeMeanClvPct: clv?.secondary_bfe_clv.mean_clv_pct ?? null,
      pinCiLowPct: clv?.primary_pinnacle_clv.ci_95?.[0] ?? null,
      bfeCiLowPct: clv?.secondary_bfe_clv.ci_95?.[0] ?? null,
      uniqueCoveragePct: clv?.sharp_clv_coverage.coverage_pct ?? null,
    });
    const o = sum.overall;
    const openAccess = isPublicOpenAccess();

    return Response.json(
      {
        platform: 'SALMO',
        site_url: SITE_ORIGIN,
        generated_at_utc: new Date().toISOString(),
        ...(chain?.latest ? { latest_chain_seal: chain.latest } : {}),
        ...(chain ? { chain_seal_audit: chain.audit } : {}),
        compliance: '18+ Quantitative Football Intelligence & Market Efficiency Analytics only. Not a bookmaker.',
        live_forward_ledger: {
          primary_pinnacle_clv: clv?.primary_pinnacle_clv ?? null,
          secondary_bfe_clv: clv?.secondary_bfe_clv ?? null,
          sharp_clv_coverage: clv?.sharp_clv_coverage ?? null,
          staking_model: '1.00 U flat stake',
          settled_bets: Number(o.total_settled_bets ?? 0),
          pending_sealed_bets: Number(o.pending_bets ?? 0),
          record: {
            wins: Number(o.wins ?? 0),
            half_wins: Number(o.half_wins ?? 0),
            pushes: Number(o.pushes ?? 0),
            half_losses: Number(o.half_losses ?? 0),
            losses: Number(o.losses ?? 0),
            voids: Number(o.voids ?? 0),
          },
          roi_yield_pct: o.roi_yield_pct == null ? null : Number(Number(o.roi_yield_pct).toFixed(4)),
          net_profit_units: Number(Number(o.net_profit_units ?? 0).toFixed(4)),
          win_rate_pct: o.win_rate_pct == null ? null : Number(Number(o.win_rate_pct).toFixed(2)),
          mean_clv_pct: o.mean_clv_pct == null ? null : Number(Number(o.mean_clv_pct).toFixed(4)),
          clv_matched_count: o.clv_matched_count ?? null,
          avg_odds: o.avg_odds == null ? null : Number(Number(o.avg_odds).toFixed(4)),
          ledger_url: `${SITE_ORIGIN}/en/ledger`,
        },
        confidence_intervals: {
          roi_95_ci: {
            n: roiCi.n,
            roi_pct: roiCi.roiPct == null ? null : Number(roiCi.roiPct.toFixed(4)),
            standard_error_pct: roiCi.standardErrorPct == null ? null : Number(roiCi.standardErrorPct.toFixed(4)),
            ci_95: roiCi.ci95 ? [Number(roiCi.ci95[0].toFixed(4)), Number(roiCi.ci95[1].toFixed(4))] : null,
          },
          primary_pinnacle_clv_95_ci: {
            n: clv?.primary_pinnacle_clv.matched_count ?? 0,
            mean_clv_pct: clv?.primary_pinnacle_clv.mean_clv_pct == null ? null : Number(clv.primary_pinnacle_clv.mean_clv_pct.toFixed(4)),
            ci_95: clv?.primary_pinnacle_clv.ci_95 ? [Number(clv.primary_pinnacle_clv.ci_95[0].toFixed(4)), Number(clv.primary_pinnacle_clv.ci_95[1].toFixed(4))] : null,
            ci_lower_gt_zero: Boolean(clv?.primary_pinnacle_clv.ci_lower_gt_zero),
          },
          secondary_bfe_clv_95_ci: {
            n: clv?.secondary_bfe_clv.matched_count ?? 0,
            mean_clv_pct: clv?.secondary_bfe_clv.mean_clv_pct == null ? null : Number(clv.secondary_bfe_clv.mean_clv_pct.toFixed(4)),
            ci_95: clv?.secondary_bfe_clv.ci_95 ? [Number(clv.secondary_bfe_clv.ci_95[0].toFixed(4)), Number(clv.secondary_bfe_clv.ci_95[1].toFixed(4))] : null,
            ci_lower_gt_zero: Boolean(clv?.secondary_bfe_clv.ci_lower_gt_zero),
          },
          blended: false,
        },
        validation_gates: gates,
        walk_forward_audit_benchmark: auditPreview
          ? {
              strictly_separated_from_live_pnl: true,
              backtest_run_id: auditPreview.backtestRunId,
              total_oos_matches: auditPreview.totalOosMatches,
              sharp_close_coverage_pct: auditPreview.sharpCloseCoveragePct,
              headline_strategy: auditPreview.headlineStrategy,
            }
          : null,
        methodology: {
          pricing_anchor: 'Pinnacle sharp opening benchmark (Shin 3-way ML, Power 2-way Asian) vs soft retail books',
          ev_guardrails: 'EV in [+2%, +15%] FeedOutlierGuard, odds band [1.45/1.50, 4.50], 2% exchange commission adjustment',
          immutability: 'PostgreSQL BEFORE INSERT/UPDATE/DELETE trigger + SHA-256 pre-kickoff seal (>= 15m before kickoff)',
          settlement: 'Automated H+1 5-outcome settlement (WIN, HALF_WIN, PUSH, HALF_LOSS, LOSS) + zero-quota Pinnacle CLV',
        },
        latest_sealed_hashes: latest.map((p) => ({
          pick_id: p.pick_id,
          league_code: p.league_code,
          match: `${p.home_team} vs ${p.away_team}`,
          kickoff_utc: p.kickoff_utc,
          sealed_at: p.sealed_at,
          market: p.market,
          ...(p.settlement_status === 'PENDING' && !openAccess ? {} : {
            line: p.line == null ? null : Number(p.line),
            selection: p.selection,
            best_odds: Number(p.best_odds),
            best_bookmaker: p.best_bookmaker,
          }),
          ev_pct: Number(p.ev_pct),
          ...scoreFields(p, true),
          settlement_status: p.settlement_status,
          pnl_units: p.pnl_units == null ? null : Number(p.pnl_units),
          clv_pct: p.clv_pct == null ? null : Number(p.clv_pct),
          seal_hash: p.seal_hash,
          proof_url: `${SITE_ORIGIN}/en/match/${buildMatchSlug(p)}`,
        })),
      },
      {
        status: 200,
        headers: {
          'Cache-Control': 'public, s-maxage=300, stale-while-revalidate=600',
          'CDN-Cache-Control': 'public, s-maxage=300, stale-while-revalidate=600',
        },
      }
    );
  } catch {
    return Response.json({ error: 'Public proof feed unavailable' }, { status: 503 });
  }
}
