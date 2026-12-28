"""
SALMO Phase 11J — Offline Read-Only LOMO & Realism Audit for Sharp Matrix v2.

Zero paid API credits. Strictly READ ONLY against `public.salmo_shadow_ev_candidates`.
Computes:
  1. Leave-One-Market-Out (LOMO) accuracy in percentage points (MAE, P90, Max) for:
     - AH held out (fit on ML + OU)
     - OU held out (fit on ML + AH)
     - BTTS held out (fit on ML + OU + AH — independent by construction)
     Plus Leave-One-Line-Out (LOLO) diagnostics for alternate AH/OU lines and
     Empirical Equivalence Discrepancy checks (AH -0.5 <-> ML, AH +0.5 <-> 1X/X2,
     AH 0.0 <-> DNB, Synthetic Draw).
  2. Clean candidate counts per tier (EQUIVALENCE, DIRECT_SHARP, MATRIX_DERIVED)
     and per market (ML, AH, OU, BTTS), comparing:
     - Strict `sharp_source == 'pinnacle'` mode
     - Sensitivity mode including `pinnacle+30` and pre-11G legacy NULL rows
  3. Pinnacle-implied (lam_home, lam_away) vs Phase 11G archive (lam_home, lam_away).
  4. Objective Auto-Gate verdict:
     - BRANCH_A_SHADOW_ROLLOUT iff AH & OU LOMO MAE <= 1.20 pp AND clean signals > 0
     - BRANCH_B_STICK_TO_ML otherwise.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from dotenv import load_dotenv

from pipelines.archive.db import get_connection
from pipelines.scanner.sharp_matrix_v2 import (
    EQUIV_DIRECT_MAX_RMSE,
    EQUIV_DIRECT_MIN_EV_PCT,
    MATRIX_DERIVED_MAX_RMSE,
    MATRIX_DERIVED_MIN_EV_PCT,
    MAX_FEED_EV_PCT,
    TIER_DIRECT_SHARP,
    TIER_EQUIVALENCE,
    TIER_MATRIX_DERIVED,
    FitTarget,
    anchor_five_outcome_dist,
    derive_equivalence_benchmarks,
    fit_sharp_matrix,
    five_outcome_distribution,
    five_outcome_kelly_fraction,
    is_allowed_sharp_source,
    is_blocked_exchange,
    is_stale_soft_outlier,
    league_rho,
)
from pipelines.scanner.team_dedupe import fixtures_match_for_dedupe

DEFAULT_SINCE = "2026-12-26T00:00:00Z"
LOMO_MAE_GATE_PP = 1.20


def _load_env() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    for path in (repo_root / ".env", repo_root / ".env.local"):
        if path.is_file():
            load_dotenv(path, override=False)


def _error_stats(abs_errors_pp: List[float], signed_errors_pp: Optional[List[float]] = None) -> Dict[str, Any]:
    if not abs_errors_pp:
        return {"n": 0, "mae_pp": None, "p90_pp": None, "max_pp": None, "bias_pp": None}
    arr = np.asarray(abs_errors_pp, dtype=np.float64)
    out: Dict[str, Any] = {
        "n": int(arr.size),
        "mae_pp": round(float(np.mean(arr)), 4),
        "p90_pp": round(float(np.percentile(arr, 90)), 4),
        "max_pp": round(float(np.max(arr)), 4),
    }
    if signed_errors_pp:
        out["bias_pp"] = round(float(np.mean(np.asarray(signed_errors_pp, dtype=np.float64))), 4)
    return out


def fetch_shadow_rows(conn, since_iso: str) -> List[Dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute(
            """
            SELECT
                candidate_id::text,
                observed_at,
                fixture_key,
                league_code,
                home_team,
                away_team,
                kickoff_utc,
                market,
                selection,
                line::float,
                line_key,
                provider,
                sharp_fair_odds::float,
                sharp_prob::float,
                model_prob::float,
                model_prob_source,
                best_soft_odds::float,
                soft_median_odds::float,
                soft_book_count,
                ev_vs_sharp_pct::float,
                sharp_source,
                best_bookmaker,
                lam_home::float,
                lam_away::float
            FROM public.salmo_shadow_ev_candidates
            WHERE observed_at >= %s
            ORDER BY observed_at, fixture_key, market, line NULLS FIRST, selection
            """,
            (since_iso,),
        )
        cols = [d.name for d in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]


def _extract_canonical_targets(rows: List[Dict[str, Any]]) -> Tuple[List[FitTarget], Dict[str, float], Dict[float, float], Dict[float, float], Optional[float]]:
    """
    Collapse shadow rows for one (fixture_key, observed_at) snapshot into:
      - ml_probs: {'HOME': p, 'DRAW': p, 'AWAY': p}
      - ou_over: {line: p_over}
      - ah_home: {home_line: p_home}
      - btts_yes: float | None
      - fit_targets: list of FitTarget (ML + OU + AH; BTTS excluded)
    """
    ml_probs: Dict[str, float] = {}
    ou_acc: Dict[float, List[float]] = defaultdict(list)
    ah_acc: Dict[float, List[float]] = defaultdict(list)
    btts_acc: List[float] = []

    for r in rows:
        mkt = r["market"]
        sel = r["selection"]
        p = float(r["sharp_prob"])
        line = r["line"]
        if mkt == "ML":
            ml_probs[sel] = p
        elif mkt == "OU" and line is not None:
            lv = round(float(line), 2)
            ou_acc[lv].append(p if sel == "OVER" else 1.0 - p)
        elif mkt == "AH" and line is not None:
            lv = round(float(line), 2)
            if sel == "HOME":
                ah_acc[lv].append(p)
            else:
                ah_acc[round(-lv, 2)].append(1.0 - p)
        elif mkt == "BTTS":
            btts_acc.append(p if sel == "YES" else 1.0 - p)

    ou_over = {k: float(np.mean(v)) for k, v in sorted(ou_acc.items())}
    ah_home = {k: float(np.mean(v)) for k, v in sorted(ah_acc.items())}
    btts_yes = float(np.mean(btts_acc)) if btts_acc else None

    targets: List[FitTarget] = []
    if len(ml_probs) == 3:
        for sel in ("HOME", "DRAW", "AWAY"):
            targets.append(FitTarget("ML", sel, None, ml_probs[sel]))
    for lv, p_ov in ou_over.items():
        targets.append(FitTarget("OU", "OVER", lv, p_ov))
    for hv, p_ah in ah_home.items():
        targets.append(FitTarget("AH", "HOME", hv, p_ah))

    return targets, ml_probs, ou_over, ah_home, btts_yes


def _evaluate_candidate_cohort(
    grouped: Dict[Tuple[str, datetime], List[Dict[str, Any]]],
    *,
    strict_pinnacle: bool,
    allow_legacy_null: bool,
    archive_lambda_lookup: Dict[str, Tuple[float, float]],
) -> Dict[str, Any]:
    funnel: Counter = Counter()
    by_tier: Counter = Counter()
    by_market: Counter = Counter()
    by_tier_market: Counter = Counter()
    sample_signals: List[Dict[str, Any]] = []

    for (fkey, obs_at), rows in sorted(grouped.items()):
        # Filter rows by sharp_source policy first
        eligible_rows = [
            r for r in rows
            if is_allowed_sharp_source(
                r["sharp_source"],
                strict_pinnacle=strict_pinnacle,
                allow_legacy_null=allow_legacy_null,
            )
        ]
        funnel["rows_total"] += len(rows)
        funnel["rows_after_sharp_source"] += len(eligible_rows)
        if not eligible_rows:
            continue

        league_code = eligible_rows[0]["league_code"]
        targets, ml_probs, ou_over, ah_home, _ = _extract_canonical_targets(eligible_rows)
        fit = fit_sharp_matrix(targets, league_code=league_code) if len(targets) >= 3 else None
        equiv_map = derive_equivalence_benchmarks(
            ml_probs=ml_probs if len(ml_probs) == 3 else None,
            ah_home_probs=ah_home if ah_home else None,
        )
        arch_lh, arch_la = archive_lambda_lookup.get(fkey, (None, None))
        if arch_lh is None:
            for r in eligible_rows:
                if r["lam_home"] is not None and r["lam_away"] is not None:
                    arch_lh, arch_la = r["lam_home"], r["lam_away"]
                    break

        for r in eligible_rows:
            if is_blocked_exchange(r["best_bookmaker"]):
                funnel["rejected_exchange"] += 1
                continue
            if is_stale_soft_outlier(r["best_soft_odds"], r["soft_median_odds"], r["soft_book_count"]):
                funnel["rejected_stale_outlier"] += 1
                continue
            funnel["rows_after_realism_precheck"] += 1

            mkt = r["market"]
            sel = r["selection"]
            line = r["line"]
            signed_line = None if line is None else round(float(line), 2)
            soft_odds = float(r["best_soft_odds"])

            if mkt == "BTTS":
                if fit is None or not fit.converged:
                    continue
                dist = five_outcome_distribution(fit.matrix, "BTTS", None, sel)
                fair_prob = dist.fair_cover_prob
                tier = TIER_MATRIX_DERIVED
                pricing_source = "sharp_matrix_v2_btts"
                rmse = fit.fit_rmse
            else:
                direct_prob = float(r["sharp_prob"])
                equiv = equiv_map.get((mkt, sel, signed_line))
                if fit is not None and fit.converged:
                    mat_dist = five_outcome_distribution(fit.matrix, mkt, signed_line, sel)
                    rmse = fit.fit_rmse
                else:
                    mat_dist = None
                    rmse = None

                if equiv is not None and equiv[0] <= direct_prob + 1e-12:
                    eq_prob, eq_r, eq_src = equiv
                    fair_prob = eq_prob
                    tier = TIER_EQUIVALENCE
                    pricing_source = eq_src
                    if mkt == "AH" and signed_line == 0.0:
                        dist = anchor_five_outcome_dist(
                            five_outcome_distribution(fit.matrix, "AH", 0.0, sel)
                            if (fit is not None and fit.converged)
                            else FiveOutcomeDist_dnb(eq_prob, eq_r),
                            eq_prob,
                        )
                    else:
                        dist = FiveOutcomeDist_binary(eq_prob)
                else:
                    fair_prob = direct_prob
                    tier = TIER_DIRECT_SHARP
                    pricing_source = f"direct_{r['sharp_source'] or 'legacy_pin'}"
                    if mat_dist is not None:
                        dist = anchor_five_outcome_dist(mat_dist, fair_prob)
                    else:
                        dist = FiveOutcomeDist_binary(fair_prob)

            true_ev_pct = 100.0 * dist.true_ev(soft_odds)
            naive_ev_pct = 100.0 * dist.naive_ev(soft_odds)

            if true_ev_pct > MAX_FEED_EV_PCT or naive_ev_pct > MAX_FEED_EV_PCT:
                funnel["rejected_feed_error_gt15"] += 1
                continue

            if tier in (TIER_EQUIVALENCE, TIER_DIRECT_SHARP):
                if rmse is not None and rmse > EQUIV_DIRECT_MAX_RMSE:
                    funnel["rejected_rmse"] += 1
                    continue
                if true_ev_pct < EQUIV_DIRECT_MIN_EV_PCT:
                    continue
            else:
                if rmse is None or rmse > MATRIX_DERIVED_MAX_RMSE:
                    funnel["rejected_rmse"] += 1
                    continue
                if true_ev_pct < MATRIX_DERIVED_MIN_EV_PCT:
                    continue

            q_kelly = 100.0 * five_outcome_kelly_fraction(dist, soft_odds, kelly_scale=0.25)
            by_tier[tier] += 1
            by_market[mkt] += 1
            by_tier_market[f"{tier}:{mkt}"] += 1
            sample_signals.append(
                {
                    "league": league_code,
                    "match": f"{r['home_team']} vs {r['away_team']}",
                    "kickoff_utc": r["kickoff_utc"].isoformat(),
                    "provider": r["provider"],
                    "market": mkt,
                    "selection": sel,
                    "line": signed_line,
                    "tier": tier,
                    "pricing_source": pricing_source,
                    "sharp_source": r["sharp_source"],
                    "best_bookmaker": r["best_bookmaker"],
                    "best_soft_odds": round(soft_odds, 4),
                    "soft_median_odds": round(float(r["soft_median_odds"]), 4) if r["soft_median_odds"] is not None else None,
                    "soft_book_count": int(r["soft_book_count"]),
                    "fair_odds": round(1.0 / fair_prob, 4),
                    "active_stake_r": round(float(dist.active_stake_r), 4),
                    "true_ev_pct": round(float(true_ev_pct), 2),
                    "naive_ev_pct": round(float(naive_ev_pct), 2),
                    "quarter_kelly_pct": round(float(q_kelly), 3),
                    "fit_rmse": round(float(rmse), 5) if rmse is not None else None,
                    "implied_lh": round(float(fit.lam_home), 4) if fit is not None else None,
                    "implied_la": round(float(fit.lam_away), 4) if fit is not None else None,
                    "archive_lh": round(float(arch_lh), 4) if arch_lh is not None else None,
                    "archive_la": round(float(arch_la), 4) if arch_la is not None else None,
                }
            )

    sample_signals.sort(key=lambda s: s["true_ev_pct"], reverse=True)
    return {
        "total_clean_signals": len(sample_signals),
        "by_tier": dict(sorted(by_tier.items())),
        "by_market": dict(sorted(by_market.items())),
        "by_tier_market": dict(sorted(by_tier_market.items())),
        "funnel": dict(sorted(funnel.items())),
        "signals": sample_signals,
    }


def FiveOutcomeDist_binary(p: float):
    from pipelines.scanner.sharp_matrix_v2 import FiveOutcomeDist

    return FiveOutcomeDist(p, 0.0, 0.0, 0.0, 1.0 - p)


def FiveOutcomeDist_dnb(p: float, r: float):
    from pipelines.scanner.sharp_matrix_v2 import FiveOutcomeDist

    return FiveOutcomeDist(p * r, 0.0, max(0.0, 1.0 - r), 0.0, (1.0 - p) * r)


def run_audit(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    grouped: Dict[Tuple[str, datetime], List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        grouped[(r["fixture_key"], r["observed_at"])].append(r)

    # Build Phase 11G archive lambda lookup from any rows carrying lam_home/lam_away
    toa_archive_records: List[Tuple[str, datetime, str, str, float, float]] = []
    for (fkey, _), frows in grouped.items():
        r0 = frows[0]
        if r0["lam_home"] is not None and r0["lam_away"] is not None:
            toa_archive_records.append(
                (r0["league_code"], r0["kickoff_utc"], r0["home_team"], r0["away_team"], r0["lam_home"], r0["lam_away"])
            )

    archive_lambda_lookup: Dict[str, Tuple[float, float]] = {}
    for (fkey, _), frows in grouped.items():
        r0 = frows[0]
        if r0["lam_home"] is not None and r0["lam_away"] is not None:
            archive_lambda_lookup[fkey] = (r0["lam_home"], r0["lam_away"])
            continue
        for lg, ko, h, a, lh, la in toa_archive_records:
            if fixtures_match_for_dedupe(
                lg, ko, h, a,
                r0["league_code"], r0["kickoff_utc"], r0["home_team"], r0["away_team"],
                max_kickoff_delta_seconds=14_400.0,
            ):
                archive_lambda_lookup[fkey] = (lh, la)
                break

    # LOMO validation across all multi-market fixtures (ML + OU + AH)
    lomo_ah_abs: List[float] = []
    lomo_ah_signed: List[float] = []
    lomo_ah_by_league: Dict[str, List[float]] = defaultdict(list)

    lomo_ou_abs: List[float] = []
    lomo_ou_signed: List[float] = []
    lomo_ou_by_league: Dict[str, List[float]] = defaultdict(list)
    lomo_ou25_abs: List[float] = []

    lomo_btts_abs: List[float] = []
    lomo_btts_signed: List[float] = []
    lomo_btts_by_league: Dict[str, List[float]] = defaultdict(list)

    # Secondary diagnostic: LOLO (leave-one-line-out) & OU training-set sensitivity
    lolo_ah_abs: List[float] = []
    lolo_ou_abs: List[float] = []
    lomo_ou_ml_only_abs: List[float] = []
    lomo_ou_ml_main_ah_abs: List[float] = []
    ah_signed_by_prob_bin: Dict[str, List[float]] = defaultdict(list)

    # Full-fit RMSE & rho sensitivity (league prior vs static -0.05)
    full_fit_rmses: List[float] = []
    lomo_ah_static_abs: List[float] = []
    lomo_ou_static_abs: List[float] = []
    lomo_btts_static_abs: List[float] = []

    # Empirical equivalence discrepancies
    equiv_checks: Dict[str, List[float]] = defaultdict(list)

    # Implied vs Archive lambda comparison
    lambda_pairs: List[Dict[str, Any]] = []

    n_multimarket_fixtures = 0
    n_btts_fixtures = 0

    for (fkey, obs_at), frows in sorted(grouped.items()):
        league_code = frows[0]["league_code"]
        targets, ml_probs, ou_over, ah_home, btts_yes = _extract_canonical_targets(frows)
        has_ml = len(ml_probs) == 3
        has_ou = len(ou_over) > 0
        has_ah = len(ah_home) > 0
        if not (has_ml and has_ou and has_ah):
            continue
        n_multimarket_fixtures += 1

        # 0. Empirical Equivalence check on real Pinnacle quotes
        if -0.5 in ah_home:
            equiv_checks["ML_HOME_vs_AH_m05"].append(abs(ml_probs["HOME"] - ah_home[-0.5]) * 100.0)
        if 0.5 in ah_home:
            equiv_checks["ML_AWAY_vs_AH_AWAY_m05"].append(abs(ml_probs["AWAY"] - (1.0 - ah_home[0.5])) * 100.0)
            equiv_checks["ML_1X_vs_AH_p05"].append(abs((ml_probs["HOME"] + ml_probs["DRAW"]) - ah_home[0.5]) * 100.0)
        if 0.0 in ah_home:
            p_dnb_h = ml_probs["HOME"] / (ml_probs["HOME"] + ml_probs["AWAY"])
            equiv_checks["ML_DNB_vs_AH_0"].append(abs(p_dnb_h - ah_home[0.0]) * 100.0)
        if 0.5 in ah_home and -0.5 in ah_home:
            p_draw_synth = ah_home[0.5] - ah_home[-0.5]
            equiv_checks["ML_DRAW_vs_SYNTH_DRAW"].append(abs(ml_probs["DRAW"] - p_draw_synth) * 100.0)

        # 1. Full fit (ML + OU + AH, excluding BTTS)
        full_fit = fit_sharp_matrix(targets, league_code=league_code)
        full_fit_static = fit_sharp_matrix(targets, league_code=league_code, rho=-0.05)
        if full_fit and full_fit.converged:
            full_fit_rmses.append(full_fit.fit_rmse * 100.0)
            if btts_yes is not None:
                n_btts_fixtures += 1
                pred_btts = five_outcome_distribution(full_fit.matrix, "BTTS", None, "YES").fair_cover_prob
                err_pp = (pred_btts - btts_yes) * 100.0
                lomo_btts_abs.append(abs(err_pp))
                lomo_btts_signed.append(err_pp)
                lomo_btts_by_league[league_code].append(abs(err_pp))
                if full_fit_static and full_fit_static.converged:
                    pred_btts_s = five_outcome_distribution(full_fit_static.matrix, "BTTS", None, "YES").fair_cover_prob
                    lomo_btts_static_abs.append(abs(pred_btts_s - btts_yes) * 100.0)

            if fkey in archive_lambda_lookup:
                arch_lh, arch_la = archive_lambda_lookup[fkey]
                lambda_pairs.append(
                    {
                        "league": league_code,
                        "match": f"{frows[0]['home_team']} vs {frows[0]['away_team']}",
                        "implied_lh": round(full_fit.lam_home, 4),
                        "implied_la": round(full_fit.lam_away, 4),
                        "archive_lh": round(arch_lh, 4),
                        "archive_la": round(arch_la, 4),
                        "diff_lh": round(full_fit.lam_home - arch_lh, 4),
                        "diff_la": round(full_fit.lam_away - arch_la, 4),
                        "implied_mu": round(full_fit.lam_home + full_fit.lam_away, 4),
                        "archive_mu": round(arch_lh + arch_la, 4),
                        "fit_rmse_pp": round(full_fit.fit_rmse * 100.0, 4),
                    }
                )

        # 2. LOMO AH: fit on ML + OU only, test on ALL AH lines
        ml_ou_targets = [t for t in targets if t.market in ("ML", "OU")]
        fit_no_ah = fit_sharp_matrix(ml_ou_targets, league_code=league_code)
        fit_no_ah_static = fit_sharp_matrix(ml_ou_targets, league_code=league_code, rho=-0.05)
        if fit_no_ah and fit_no_ah.converged:
            for hv, p_pin_ah in ah_home.items():
                pred = five_outcome_distribution(fit_no_ah.matrix, "AH", hv, "HOME").fair_cover_prob
                err = (pred - p_pin_ah) * 100.0
                lomo_ah_abs.append(abs(err))
                lomo_ah_signed.append(err)
                lomo_ah_by_league[league_code].append(abs(err))
                if p_pin_ah < 0.30:
                    pbin = "0.00-0.30"
                elif p_pin_ah < 0.45:
                    pbin = "0.30-0.45"
                elif p_pin_ah <= 0.55:
                    pbin = "0.45-0.55"
                elif p_pin_ah <= 0.70:
                    pbin = "0.55-0.70"
                else:
                    pbin = "0.70-1.00"
                ah_signed_by_prob_bin[pbin].append(err)
                if fit_no_ah_static and fit_no_ah_static.converged:
                    pred_s = five_outcome_distribution(fit_no_ah_static.matrix, "AH", hv, "HOME").fair_cover_prob
                    lomo_ah_static_abs.append(abs(pred_s - p_pin_ah) * 100.0)

        # 3. LOMO OU: fit on ML + AH only, test on ALL OU lines (+ ML-only & ML+Main-AH sensitivity)
        ml_only_targets = [t for t in targets if t.market == "ML"]
        main_ah_line = min(ah_home.keys(), key=lambda h: abs(ah_home[h] - 0.5))
        ml_main_ah_targets = ml_only_targets + [FitTarget("AH", "HOME", main_ah_line, ah_home[main_ah_line])]
        ml_ah_targets = [t for t in targets if t.market in ("ML", "AH")]
        fit_ml_only = fit_sharp_matrix(ml_only_targets, league_code=league_code)
        fit_ml_main_ah = fit_sharp_matrix(ml_main_ah_targets, league_code=league_code)
        fit_no_ou = fit_sharp_matrix(ml_ah_targets, league_code=league_code)
        fit_no_ou_static = fit_sharp_matrix(ml_ah_targets, league_code=league_code, rho=-0.05)
        if fit_no_ou and fit_no_ou.converged:
            for lv, p_pin_ou in ou_over.items():
                pred = five_outcome_distribution(fit_no_ou.matrix, "OU", lv, "OVER").fair_cover_prob
                err = (pred - p_pin_ou) * 100.0
                lomo_ou_abs.append(abs(err))
                lomo_ou_signed.append(err)
                lomo_ou_by_league[league_code].append(abs(err))
                if abs(lv - 2.5) < 1e-6:
                    lomo_ou25_abs.append(abs(err))
                if fit_no_ou_static and fit_no_ou_static.converged:
                    pred_s = five_outcome_distribution(fit_no_ou_static.matrix, "OU", lv, "OVER").fair_cover_prob
                    lomo_ou_static_abs.append(abs(pred_s - p_pin_ou) * 100.0)
                if fit_ml_only and fit_ml_only.converged:
                    pred_m = five_outcome_distribution(fit_ml_only.matrix, "OU", lv, "OVER").fair_cover_prob
                    lomo_ou_ml_only_abs.append(abs(pred_m - p_pin_ou) * 100.0)
                if fit_ml_main_ah and fit_ml_main_ah.converged:
                    pred_ma = five_outcome_distribution(fit_ml_main_ah.matrix, "OU", lv, "OVER").fair_cover_prob
                    lomo_ou_ml_main_ah_abs.append(abs(pred_ma - p_pin_ou) * 100.0)

        # 4. Secondary LOLO diagnostics (hold out 1 line at a time)
        for hv, p_pin_ah in ah_home.items():
            sub_targets = [t for t in targets if not (t.market == "AH" and t.line == hv)]
            f_sub = fit_sharp_matrix(sub_targets, league_code=league_code)
            if f_sub and f_sub.converged:
                pred = five_outcome_distribution(f_sub.matrix, "AH", hv, "HOME").fair_cover_prob
                lolo_ah_abs.append(abs(pred - p_pin_ah) * 100.0)
        for lv, p_pin_ou in ou_over.items():
            sub_targets = [t for t in targets if not (t.market == "OU" and t.line == lv)]
            f_sub = fit_sharp_matrix(sub_targets, league_code=league_code)
            if f_sub and f_sub.converged:
                pred = five_outcome_distribution(f_sub.matrix, "OU", lv, "OVER").fair_cover_prob
                lolo_ou_abs.append(abs(pred - p_pin_ou) * 100.0)

    # Evaluate candidate counts in strict vs sensitivity modes
    strict_pinnacle_only = _evaluate_candidate_cohort(
        grouped,
        strict_pinnacle=True,
        allow_legacy_null=False,
        archive_lambda_lookup=archive_lambda_lookup,
    )
    sensitivity_with_p30_and_legacy = _evaluate_candidate_cohort(
        grouped,
        strict_pinnacle=False,
        allow_legacy_null=True,
        archive_lambda_lookup=archive_lambda_lookup,
    )

    ah_stats = _error_stats(lomo_ah_abs, lomo_ah_signed)
    ou_stats = _error_stats(lomo_ou_abs, lomo_ou_signed)
    btts_stats = _error_stats(lomo_btts_abs, lomo_btts_signed)

    # Lambda comparison summary
    lam_summary: Dict[str, Any] = {"matched_fixtures": len(lambda_pairs)}
    if lambda_pairs:
        ilh = np.array([p["implied_lh"] for p in lambda_pairs])
        ila = np.array([p["implied_la"] for p in lambda_pairs])
        alh = np.array([p["archive_lh"] for p in lambda_pairs])
        ala = np.array([p["archive_la"] for p in lambda_pairs])
        imu = ilh + ila
        amu = alh + ala
        idiff = ilh - ila
        adiff = alh - ala
        lam_summary.update(
            {
                "mae_lh": round(float(np.mean(np.abs(ilh - alh))), 4),
                "mae_la": round(float(np.mean(np.abs(ila - ala))), 4),
                "mae_total_mu": round(float(np.mean(np.abs(imu - amu))), 4),
                "mean_bias_mu_implied_minus_archive": round(float(np.mean(imu - amu)), 4),
                "corr_lh": round(float(np.corrcoef(ilh, alh)[0, 1]), 4) if len(ilh) > 1 else None,
                "corr_la": round(float(np.corrcoef(ila, ala)[0, 1]), 4) if len(ila) > 1 else None,
                "corr_diff": round(float(np.corrcoef(idiff, adiff)[0, 1]), 4) if len(idiff) > 1 else None,
                "corr_mu": round(float(np.corrcoef(imu, amu)[0, 1]), 4) if len(imu) > 1 else None,
                "sample_pairs": lambda_pairs[:10],
            }
        )

    # Objective Auto-Gate evaluation
    ah_mae = ah_stats["mae_pp"]
    ou_mae = ou_stats["mae_pp"]
    lomo_passed = (
        ah_mae is not None
        and ou_mae is not None
        and ah_mae <= LOMO_MAE_GATE_PP
        and ou_mae <= LOMO_MAE_GATE_PP
    )
    # Check clean signals across strict and panen-1 sensitivity
    clean_signals_strict = strict_pinnacle_only["total_clean_signals"]
    clean_signals_sensitivity = sensitivity_with_p30_and_legacy["total_clean_signals"]
    branch = (
        "BRANCH_A_SHADOW_ROLLOUT"
        if (lomo_passed and clean_signals_strict > 0)
        else "BRANCH_B_STICK_TO_ML"
    )

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "total_rows_loaded": len(rows),
        "n_fixture_snapshots": len(grouped),
        "n_multimarket_fixtures": n_multimarket_fixtures,
        "n_btts_fixtures": n_btts_fixtures,
        "full_fit_rmse_pp": _error_stats(full_fit_rmses),
        "lomo": {
            "AH": {
                **ah_stats,
                "by_league_mae_pp": {lg: round(float(np.mean(vals)), 4) for lg, vals in sorted(lomo_ah_by_league.items())},
                "signed_error_by_prob_bin_pp": {
                    b: {
                        "n": len(vals),
                        "mean_signed_pp": round(float(np.mean(vals)), 4),
                        "mae_pp": round(float(np.mean(np.abs(vals))), 4),
                    }
                    for b, vals in sorted(ah_signed_by_prob_bin.items())
                },
                "static_rho_m005_mae_pp": round(float(np.mean(lomo_ah_static_abs)), 4) if lomo_ah_static_abs else None,
            },
            "OU": {
                **ou_stats,
                "ou25_only": _error_stats(lomo_ou25_abs),
                "ml_only_sensitivity": _error_stats(lomo_ou_ml_only_abs),
                "ml_plus_main_ah_sensitivity": _error_stats(lomo_ou_ml_main_ah_abs),
                "by_league_mae_pp": {lg: round(float(np.mean(vals)), 4) for lg, vals in sorted(lomo_ou_by_league.items())},
                "static_rho_m005_mae_pp": round(float(np.mean(lomo_ou_static_abs)), 4) if lomo_ou_static_abs else None,
            },
            "BTTS": {
                **btts_stats,
                "by_league_mae_pp": {lg: round(float(np.mean(vals)), 4) for lg, vals in sorted(lomo_btts_by_league.items())},
                "static_rho_m005_mae_pp": round(float(np.mean(lomo_btts_static_abs)), 4) if lomo_btts_static_abs else None,
            },
        },
        "lolo_secondary": {
            "AH": _error_stats(lolo_ah_abs),
            "OU": _error_stats(lolo_ou_abs),
        },
        "equivalence_empirical_pp": {
            k: _error_stats(v) for k, v in sorted(equiv_checks.items())
        },
        "lambda_vs_archive_phase11g": lam_summary,
        "candidates_strict_pinnacle_only": strict_pinnacle_only,
        "candidates_sensitivity_p30_and_legacy_panen1": sensitivity_with_p30_and_legacy,
        "auto_gate": {
            "lomo_mae_threshold_pp": LOMO_MAE_GATE_PP,
            "ah_lomo_mae_pp": ah_mae,
            "ou_lomo_mae_pp": ou_mae,
            "btts_lomo_mae_pp": btts_stats["mae_pp"],
            "lomo_passed": lomo_passed,
            "clean_signals_strict_pinnacle": clean_signals_strict,
            "clean_signals_sensitivity_all": clean_signals_sensitivity,
            "decision": branch,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only LOMO audit for SALMO Sharp Matrix v2")
    parser.add_argument("--since", default=DEFAULT_SINCE, help="ISO-8601 UTC lower bound on observed_at")
    parser.add_argument("--json-out", default=None, help="Optional path to write full JSON summary")
    args = parser.parse_args()

    _load_env()
    with get_connection() as conn:
        rows = fetch_shadow_rows(conn, args.since)

    report = run_audit(rows)
    text = json.dumps(report, indent=2, sort_keys=False)
    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
