"""
SALMO / HandicapLab — Executive Research Report & TypeScript Edge Policy Exporter (Phase 6).

Generates:
  1. `docs/research/SALMO_WALKFORWARD_EDGE_AUDIT_2021_2027.md`
  2. `docs/research/artifacts/salmo_walkforward_edge_audit_2021_2027.json`
  3. `src/lib/archive/edgePolicyConfig.ts`
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from pipelines.archive.config import DEFAULT_CACHE_DIR, REPO_ROOT
from pipelines.archive.db import fetch_archive_verification_report, get_connection
from pipelines.quant.backtest import run_full_walkforward_audit
from pipelines.quant.data_loader import load_canonical_dataframe, persist_backtest_run

logger = logging.getLogger("salmo.quant.report")


def _fmt(v: Any, digits: int = 4, suffix: str = "") -> str:
    if v is None:
        return "N/A"
    try:
        fv = float(v)
        if fv != fv:  # NaN
            return "N/A"
        return f"{fv:.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return str(v)


def _fmt_signed(v: Any, digits: int = 2, suffix: str = "%") -> str:
    if v is None:
        return "N/A"
    try:
        fv = float(v)
        if fv != fv:
            return "N/A"
        sign = "+" if fv > 0 else ""
        return f"{sign}{fv:.{digits}f}{suffix}"
    except (TypeError, ValueError):
        return str(v)


def render_markdown_report(
    archive_report: Dict[str, Any],
    audit: Dict[str, Any],
    backtest_run_id: str,
) -> str:
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    s1 = audit["split1_primary_holdout"]
    s2 = audit["split2_expanding_walkforward"]

    lines: List[str] = []
    lines.append("# SALMO / HandicapLab — Walk-Forward Positive-Edge Discovery & 4-Market Quant Audit (2021–2027)")
    lines.append("")
    lines.append(f"**Generated:** {now_iso}  ")
    lines.append(f"**Supabase Archive Run ID:** `{backtest_run_id}`  ")
    lines.append("**Methodology:** Zero Look-Ahead (`LeakageGuard`), Batch-by-Date Causal Features, 1,000x Weekly Block-Bootstrap, Strict Anti-P-Hacking Holdout (`2526`–`2627`) + 4-Fold Expanding Walk-Forward (`2324`–`2627`).")
    lines.append("")
    lines.append("---")
    lines.append("")

    # 1. Archive Health & Sharp Coverage
    lines.append("## 1. Live Supabase Archive Health & Sharp-Benchmark Coverage")
    lines.append("")
    lines.append(f"- **Canonical Historical Matches (`2122`–`2627`, 12 Leagues):** `{archive_report['total_canonical_matches']:,}`")
    lines.append(f"- **Pinnacle Closing Coverage (Legacy `2122`–Jan 2026):** `{archive_report['pinnacle_close_matches']:,}` (`{archive_report['pinnacle_close_pct']:.2f}%`)")
    lines.append(
        f"- **Unified Sharp Closing Coverage (`Pinnacle -> Betfair Exchange -> Closing Market Avg`):** "
        f"`{archive_report['sharp_close_matches']:,} / {archive_report['total_canonical_matches']:,}` "
        f"(**`{archive_report['sharp_close_pct']:.2f}%`**)"
    )
    lines.append(f"- **Sharp Close Source Breakdown:** `{archive_report.get('sharp_close_source_breakdown', {})}`")
    lines.append(f"- **Unresolved Team Aliases:** `{archive_report['unmapped_alias_count']}`")
    lines.append(
        f"- **Supabase Free-Tier Footprint (`pg_total_relation_size`):** "
        f"**`{archive_report['archive_schema_mb']:.2f} MB` / `500 MB`** (`{archive_report['free_tier_utilization_pct']:.2f}%`)"
    )
    lines.append("")

    # 2. Model Zoo Comparison (Expanding Walk-Forward + Primary Holdout)
    lines.append("## 2. Model Zoo Probabilistic Comparison (Expanding Walk-Forward OOS: `2324`–`2627`, N = " + f"{s2['total_oos_matches']:,})")
    lines.append("")
    lines.append("| Model | ML Brier | ML LogLoss | ML ECE | ML BSS | AH Brier | AH ECE | AH BSS | OU2.5 Brier | OU2.5 ECE | OU2.5 BSS | BTTS Brier | BTTS ECE | Dist Sanity |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")

    for mname, mdata in s2["probabilistic_metrics"].items():
        sanity = "PASS" if mdata["distribution_sanity"]["all_invariants_passed"] else "FAIL"
        lines.append(
            f"| `{mname}` | "
            f"{_fmt(mdata['ML']['brier'])} | {_fmt(mdata['ML']['log_loss'])} | {_fmt(mdata['ML']['ece'])} | {_fmt_signed(mdata['ML']['bss_vs_sharp_close'], 4, '')} | "
            f"{_fmt(mdata['AH']['brier'])} | {_fmt(mdata['AH']['ece'])} | {_fmt_signed(mdata['AH']['bss_vs_sharp_close'], 4, '')} | "
            f"{_fmt(mdata['OU25']['brier'])} | {_fmt(mdata['OU25']['ece'])} | {_fmt_signed(mdata['OU25']['bss_vs_sharp_close'], 4, '')} | "
            f"{_fmt(mdata['BTTS']['brier'])} | {_fmt(mdata['BTTS']['ece'])} | {sanity} |"
        )
    lines.append("")

    # BTTS Ablation note
    m2_ab = s2["probabilistic_metrics"].get("M2_Enhanced_DC_Elo_ProxyXG", {}).get("BTTS_ablation")
    if m2_ab:
        lines.append("### BTTS Decomposition & Post-Hoc Calibration Impact (OOS)")
        lines.append(
            f"- Score-Matrix BTTS Raw: Brier `{m2_ab['matrix_raw_brier']:.5f}`, ECE `{m2_ab['matrix_raw_ece']:.5f}`"
        )
        lines.append(
            f"- Dedicated BTTS Decomposition Raw: Brier `{m2_ab['decomp_raw_brier']:.5f}`, ECE `{m2_ab['decomp_raw_ece']:.5f}`"
        )
        lines.append(
            f"- Beta-Calibrated BTTS (M2 Final): Brier **`{m2_ab['calibrated_brier']:.5f}`**, ECE **`{m2_ab['calibrated_ece']:.5f}`**"
        )
        lines.append(
            "- *Note on BTTS Execution:* Football-Data.co.uk does not archive bookmaker BTTS odds; BTTS is evaluated strictly on proper scoring rules & calibration (no fabricated odds). Live BTTS ROI/CLV validation requires OddsPapi BTTS feeds."
        )
        lines.append("")

    # Primary Holdout Table (2526-2627 Untouched)
    lines.append(f"### Untouched Primary Holdout (`2526`–`2627`, N = {s1['meta']['test_n']:,}, Trained `2122`–`2324`, Calibrated `2425`)")
    lines.append("")
    lines.append("| Model | ML Brier | ML ECE | AH Brier | AH ECE | OU2.5 Brier | OU2.5 ECE | BTTS Brier | BTTS ECE |")
    lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for mname, mdata in s1["probabilistic_metrics"].items():
        lines.append(
            f"| `{mname}` | {_fmt(mdata['ML']['brier'])} | {_fmt(mdata['ML']['ece'])} | "
            f"{_fmt(mdata['AH']['brier'])} | {_fmt(mdata['AH']['ece'])} | "
            f"{_fmt(mdata['OU25']['brier'])} | {_fmt(mdata['OU25']['ece'])} | "
            f"{_fmt(mdata['BTTS']['brier'])} | {_fmt(mdata['BTTS']['ece'])} |"
        )
    lines.append("")

    # 3. Execution Venue Comparison
    lines.append("## 3. Execution Venue Comparison (Expanding Walk-Forward OOS, EV Threshold `>= +2.0%`)")
    lines.append("")
    lines.append("| Strategy | Execution Venue | Bets | Mean CLV | CLV 95% CI | Flat Yield | Yield 95% CI | p-val (Yield>0) | 0.25x Kelly Growth | Max DD (Units) | Sharpe |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for r in s2["venue_comparison_tau_2pct"]:
        clv_ci = f"[{_fmt_signed(r['clv_ci_95'][0])}, {_fmt_signed(r['clv_ci_95'][1])}]"
        y_ci = f"[{_fmt_signed(r['yield_ci_95'][0])}, {_fmt_signed(r['yield_ci_95'][1])}]"
        lines.append(
            f"| `{r['strategy']}` | `{r['venue']}` | {r['bets']:,} | {_fmt_signed(r['mean_clv_pct'])} | {clv_ci} | "
            f"{_fmt_signed(r['flat_yield_pct'])} | {y_ci} | {r['yield_p_value']:.4f} | "
            f"{_fmt_signed(r['kelly_growth_pct'])} | {r['flat_max_dd_units']:.2f}u | {r['sharpe_weekly']:.2f} |"
        )
    lines.append("")

    # Holdout execution summary
    lines.append("### 3.1 Primary Holdout (`2526`–`2627` Untouched OOS) Execution Check (`EV in [+2%, +15%]`, FeedOutlierGuard Active)")
    lines.append("")
    lines.append("| Strategy | Venue | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-value | 0.25x Kelly |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
    for r in s1["execution_summary"]:
        y_ci = f"[{_fmt_signed(r['yield_ci_95'][0])}, {_fmt_signed(r['yield_ci_95'][1])}]"
        lines.append(
            f"| `{r['strategy']}` | `{r['venue']}` | {r['bets']:,} | {_fmt_signed(r['mean_clv_pct'])} | "
            f"{_fmt_signed(r['flat_yield_pct'])} | {y_ci} | {r['yield_p_value']:.4f} | {_fmt_signed(r['kelly_growth_pct'])} |"
        )
    lines.append("")

    # Seasonal stability table
    if s2.get("seasonal_stability"):
        lines.append("### 3.2 Out-of-Sample Seasonal Stability (`2324`–`2627`, `EV in [+2%, +15%]`)")
        lines.append("")
        lines.append("| Strategy / Scope | Season | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val |")
        lines.append("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |")
        for skey, srows in s2["seasonal_stability"].items():
            for r in srows:
                y_ci = f"[{_fmt_signed(r['yield_ci_95'][0])}, {_fmt_signed(r['yield_ci_95'][1])}]"
                lines.append(
                    f"| `{skey}` | `{r['season_code']}` | {r['bets']:,} | {_fmt_signed(r['mean_clv_pct'])} | "
                    f"{_fmt_signed(r['flat_yield_pct'])} | {y_ci} | {r['yield_p_value']:.4f} |"
                )
        lines.append("")
        lines.append(
            "> **Microstructure & Execution Caveat:** `market_max_open` represents the best available soft-book opening quote across multi-book aggregators (line-shopping ceiling), whereas `bet365_open` represents a single sharp-ish retail bookmaker. Live execution via a single soft book (`22Bet`) will realistically fall between `bet365_open` and `market_max_open`; capturing the full `+EV` requires multi-book soft-line shopping plus strict `FeedOutlierGuard` (`EV <= +15%`) protection against stale/palped lines."
        )
        lines.append("")

    # 4. EV Threshold Sweep for Key Executable Strategies
    lines.append("## 4. EV Threshold Sweep (`1%`–`7%`) on Soft Multi-Book Execution (`market_max_open`)")
    lines.append("")
    for key in [
        "M2_Enhanced_DC_Elo_ProxyXG@market_max_open",
        "M3_Hybrid_MarketBlend@market_max_open",
        "M4_TopDown_SharpOpen@market_max_open",
        "M4_TopDown_SharpOpen@bet365_open",
    ]:
        if key not in s2["ev_threshold_sweeps"]:
            continue
        lines.append(f"### `{key}`")
        lines.append("| EV Cutoff | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val | 0.25x Kelly |")
        lines.append("| :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
        for row in s2["ev_threshold_sweeps"][key]:
            y_ci = f"[{_fmt_signed(row['yield_ci_95'][0])}, {_fmt_signed(row['yield_ci_95'][1])}]"
            lines.append(
                f"| `+{row['ev_threshold_pct']:.0f}%` | {row['bets']:,} | {_fmt_signed(row['mean_clv_pct'])} | "
                f"{_fmt_signed(row['flat_yield_pct'])} | {y_ci} | {row['yield_p_value']:.4f} | {_fmt_signed(row['kelly_growth_pct'])} |"
            )
        lines.append("")

    # 5. Market Regime Breakdown
    lines.append("## 5. Market Regime Breakdown (`EARLY_SEASON` vs `MID_SEASON` vs `LATE_SEASON`, Fixed `EV >= +2.0%`)")
    lines.append("")
    lines.append("| Strategy | Regime | Bets | Mean CLV | Flat Yield | Yield 95% CI | p-val |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: |")
    for skey, rmap in s2["regime_breakdown"].items():
        for reg in ("EARLY_SEASON", "MID_SEASON", "LATE_SEASON"):
            r = rmap[reg]
            y_ci = f"[{_fmt_signed(r['yield_ci_95'][0])}, {_fmt_signed(r['yield_ci_95'][1])}]"
            lines.append(
                f"| `{skey}` | `{reg}` | {r['bets']:,} | {_fmt_signed(r['mean_clv_pct'])} | "
                f"{_fmt_signed(r['flat_yield_pct'])} | {y_ci} | {r['yield_p_value']:.4f} |"
            )
    lines.append("")

    # 6. Go / No-Go League x Market Matrix
    pockets = s2["league_market_pockets"]
    all_league_pockets = [p for p in pockets if p["scope"] == "ALL_LEAGUES"]
    prematch_specific_pockets = [
        p
        for p in pockets
        if p["scope"] == "LEAGUE_MARKET"
        and p["strategy"] != "M4_TopDown_SharpClose"
        and p["bets"] >= 40
    ][:25]
    oracle_specific_pockets = [
        p
        for p in pockets
        if p["scope"] == "LEAGUE_MARKET"
        and p["strategy"] == "M4_TopDown_SharpClose"
        and p["bets"] >= 100
    ][:15]

    lines.append("## 6. Empirical Go / No-Go Deployment Matrix")
    lines.append("")
    lines.append("**Strict Promotion Criteria (`GO`):** `Bets >= 200` AND `Mean CLV > +1.5%` AND `ECE < 0.05` AND `Bootstrap p < 0.05` AND `95% Yield CI Low > 0%` (with `FeedOutlierGuard` cap `EV <= +15%`).")
    lines.append("")
    lines.append("### 6.1 Aggregate Market-Level Matrix (`ALL` 12 Leagues)")
    lines.append("")
    lines.append("| Strategy | Venue | Market | Bets | Sample | Mean CLV | Flat Yield | Yield 95% CI | p-val | ECE | Verdict |")
    lines.append("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for p in all_league_pockets:
        y_ci = f"[{_fmt_signed(p['yield_ci_95'][0])}, {_fmt_signed(p['yield_ci_95'][1])}]"
        lines.append(
            f"| `{p['strategy']}` | `{p['venue']}` | `{p['market']}` | {p['bets']:,} | {p['sample_flag']} | "
            f"{_fmt_signed(p['mean_clv_pct'])} | {_fmt_signed(p['flat_yield_pct'])} | {y_ci} | "
            f"{p['yield_p_value']:.4f} | {_fmt(p['model_ece'])} | **{p['verdict']}** |"
        )
    lines.append("")

    lines.append("### 6.2A Pre-Match Executable League × Market Pockets (Zero Closing-Line Oracle, `N >= 40`)")
    lines.append("")
    lines.append("| League | Market | Strategy | Venue | Bets | Sample | Mean CLV | Flat Yield | Yield 95% CI | p-val | Verdict |")
    lines.append("| :---: | :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for p in prematch_specific_pockets:
        y_ci = f"[{_fmt_signed(p['yield_ci_95'][0])}, {_fmt_signed(p['yield_ci_95'][1])}]"
        lines.append(
            f"| `{p['league_code']}` | `{p['market']}` | `{p['strategy']}` | `{p['venue']}` | {p['bets']:,} | {p['sample_flag']} | "
            f"{_fmt_signed(p['mean_clv_pct'])} | {_fmt_signed(p['flat_yield_pct'])} | {y_ci} | "
            f"{p['yield_p_value']:.4f} | **{p['verdict']}** |"
        )
    lines.append("")

    lines.append("### 6.2B Theoretical Closing-Line Oracle Ceiling (`M4_TopDown_SharpClose @ market_max_close`, `N >= 100`)")
    lines.append("")
    lines.append("| League | Market | Bets | Sample | Mean CLV | Flat Yield | Yield 95% CI | p-val | Verdict |")
    lines.append("| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for p in oracle_specific_pockets:
        y_ci = f"[{_fmt_signed(p['yield_ci_95'][0])}, {_fmt_signed(p['yield_ci_95'][1])}]"
        lines.append(
            f"| `{p['league_code']}` | `{p['market']}` | {p['bets']:,} | {p['sample_flag']} | "
            f"{_fmt_signed(p['mean_clv_pct'])} | {_fmt_signed(p['flat_yield_pct'])} | {y_ci} | "
            f"{p['yield_p_value']:.4f} | **{p['verdict']}** |"
        )
    lines.append("")

    # 7. Learned Hybrid Blend Weights & Actionable Production Plan
    lines.append("## 7. Learned Hybrid Blend Weights (`val = 2425` Primary Split) & Production Recommendations")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(s1["meta"]["m3_blend_weights"], indent=2))
    lines.append("```")
    lines.append("")
    lines.append("### Actionable Next Steps for OddsPapi (`Pinnacle + 22Bet`) & API-Football (`T-55m Lineups`)")
    lines.append("1. **Prioritize Soft-Book Execution & Line Shopping:** Any statistically significant edge must be captured against soft/retail books (`22Bet`, `Bet365`, regional books) rather than crossing Pinnacle/Betfair closing lines directly.")
    lines.append("2. **Deploy Hybrid Market-Blended Pricing (`M3`) + Top-Down Disparity Monitor (`M4`):** Keep low model weight $w$ in hyper-efficient Top-5 leagues and `EARLY_SEASON`; reserve higher $w$ for `MID_SEASON` and Tier 2 leagues where lineups/fatigue/proxy-xG signals move slower.")
    lines.append("3. **Add API-Football T-55m Starting-XI Shock Features:** Pre-match box-score history alone cannot see late injury/rotation shocks; adding T-55m confirmed lineup strength delta is the cleanest orthogonal alpha layer for beating opening-to-closing movement.")
    lines.append("4. **Enforce Strict Disablement of `NO-GO / DISABLE` Pockets:** Load `src/lib/archive/edgePolicyConfig.ts` into Salmo's `DecisionEngine` so negative-EV markets/leagues stay quarantined as `RESEARCH_ONLY` until live forward paper-trading passes `N >= 200`, `CLV > +1.5%`, and `p < 0.05`.")
    lines.append("")

    return "\n".join(lines)


def generate_ts_edge_policy(audit: Dict[str, Any]) -> str:
    """Export empirical Go/No-Go policy, learned blend weights, and guardrails to TypeScript."""
    s1 = audit["split1_primary_holdout"]
    s2 = audit["split2_expanding_walkforward"]

    # Select executable pre-match pockets (exclude closing-oracle TopDown_SharpClose from live policy!)
    executable_pockets = [
        p
        for p in s2["league_market_pockets"]
        if p["scope"] == "LEAGUE_MARKET"
        and p["venue"] in {"market_max_open", "bet365_open"}
        and p["strategy"] != "M4_TopDown_SharpClose"
    ]
    executable_agg = [
        p
        for p in s2["league_market_pockets"]
        if p["scope"] == "ALL_LEAGUES"
        and p["venue"] in {"market_max_open", "bet365_open"}
        and p["strategy"] != "M4_TopDown_SharpClose"
    ]

    # Pick best executable strategy per (league_code, market), preferring powered/meaningful samples (>= 30 bets)
    best_by_lm: Dict[str, Dict[str, Any]] = {}
    verdict_rank = {"GO": 0, "PILOT_WATCHLIST": 1, "NO-GO / DISABLE": 2}
    for p in executable_pockets:
        key = f"{p['league_code']}:{p['market']}"
        cur = best_by_lm.get(key)
        p_score = (
            verdict_rank.get(p["verdict"], 3),
            0 if int(p["bets"]) >= 30 else 1,
            -(p["mean_clv_pct"] if p["mean_clv_pct"] is not None else -999.0),
            -int(p["bets"]),
        )
        if cur is None or p_score < cur["_rank"]:
            best_by_lm[key] = {**p, "_rank": p_score}

    best_by_agg: Dict[str, Dict[str, Any]] = {}
    for p in executable_agg:
        mkt = str(p["market"])
        cur = best_by_agg.get(mkt)
        p_score = (
            verdict_rank.get(p["verdict"], 3),
            0 if int(p["bets"]) >= 200 else 1,
            -(p["mean_clv_pct"] if p["mean_clv_pct"] is not None else -999.0),
        )
        if cur is None or p_score < cur["_rank"]:
            best_by_agg[mkt] = {**p, "_rank": p_score}

    def _to_policy_dict(p: Dict[str, Any]) -> Dict[str, Any]:
        status_ts = (
            "GO"
            if p["verdict"] == "GO"
            else ("PILOT_WATCHLIST" if p["verdict"] == "PILOT_WATCHLIST" else "DISABLED")
        )
        return {
            "leagueCode": p["league_code"],
            "market": p["market"],
            "status": status_ts,
            "recommendedStrategy": p["strategy"],
            "recommendedVenue": p["venue"],
            "minEvPct": p["ev_threshold_pct"],
            "oosBets": p["bets"],
            "oosMeanClvPct": p["mean_clv_pct"],
            "oosFlatYieldPct": p["flat_yield_pct"],
            "oosYieldPValue": p["yield_p_value"],
        }

    agg_policies_clean = [_to_policy_dict(best_by_agg[k]) for k in sorted(best_by_agg.keys())]
    policies_clean = [_to_policy_dict(best_by_lm[k]) for k in sorted(best_by_lm.keys())]

    blend_weights = s1["meta"]["m3_blend_weights"]
    generated_at = datetime.now(timezone.utc).isoformat()

    ts_code = f"""// src/lib/archive/edgePolicyConfig.ts
// AUTO-GENERATED BY pipelines/quant/report_generator.py
// Empirical Walk-Forward Edge Policy & Hybrid Blend Weights (2021-2027 Supabase Archive)
// Generated UTC: {generated_at}

export type EdgePolicyStatus = 'GO' | 'PILOT_WATCHLIST' | 'DISABLED';

export type ArchiveBacktestMarket = 'ML' | 'AH' | 'OU25' | 'BTTS';

export type MarketRegime = 'EARLY_SEASON' | 'MID_SEASON' | 'LATE_SEASON';

export interface LeagueMarketEdgePolicy {{
  leagueCode: string;
  market: ArchiveBacktestMarket;
  status: EdgePolicyStatus;
  recommendedStrategy: string;
  recommendedVenue: string;
  minEvPct: number;
  oosBets: number;
  oosMeanClvPct: number | null;
  oosFlatYieldPct: number;
  oosYieldPValue: number;
}}

export interface EdgePolicyGuardrails {{
  minDecimalOdds: number;
  maxDecimalOdds: number;
  maxExecutableEvPct: number;
  minConfidenceScore: number;
  minPoweredSampleSize: number;
  maxCalibrationEce: number;
  regimeEvSurchargePct: Record<MarketRegime, number>;
  bttsMode: 'RESEARCH_ONLY';
}}

export const EDGE_POLICY_GENERATED_AT_UTC = {json.dumps(generated_at)};

export const EDGE_POLICY_GUARDRAILS: EdgePolicyGuardrails = {{
  minDecimalOdds: 1.45,
  maxDecimalOdds: 4.5,
  maxExecutableEvPct: 15.0,
  minConfidenceScore: 0.65,
  minPoweredSampleSize: 200,
  maxCalibrationEce: 0.05,
  regimeEvSurchargePct: {{
    EARLY_SEASON: 1.5,
    MID_SEASON: 0.0,
    LATE_SEASON: 1.5,
  }},
  bttsMode: 'RESEARCH_ONLY',
}};

/**
 * Learned Log-Linear Opinion Pool blend weights w_(tier, market, regime)
 * optimized strictly on validation season 2425 (zero holdout leakage).
 * P_blend propto P_model^w * P_sharp_open^(1 - w)
 */
export const HYBRID_BLEND_WEIGHTS: Record<string, number> = {json.dumps(blend_weights, indent=2)};

/**
 * Portfolio-level (ALL 12 leagues pooled) pre-match executable market verdicts.
 * Zero closing-line oracle policies are ever included in production configs.
 */
export const AGGREGATE_MARKET_EDGE_POLICIES: LeagueMarketEdgePolicy[] = {json.dumps(agg_policies_clean, indent=2)};

/**
 * Empirically audited League x Market deployment allowlist from 4-fold expanding
 * walk-forward backtest (seasons 2324-2627, 1,000x weekly block-bootstrap, EV <= +15% guard).
 * Any pocket not marked 'GO' MUST remain gated / research-only in production.
 */
export const LEAGUE_MARKET_EDGE_POLICIES: LeagueMarketEdgePolicy[] = {json.dumps(policies_clean, indent=2)};

export function getEdgePolicy(
  leagueCode: string,
  market: ArchiveBacktestMarket
): LeagueMarketEdgePolicy | undefined {{
  const lg = leagueCode.trim().toUpperCase();
  if (lg === 'ALL') {{
    return AGGREGATE_MARKET_EDGE_POLICIES.find((p) => p.market === market);
  }}
  return LEAGUE_MARKET_EDGE_POLICIES.find((p) => p.leagueCode === lg && p.market === market);
}}

export function isPocketProductionEligible(
  leagueCode: string,
  market: ArchiveBacktestMarket
): boolean {{
  if (market === 'BTTS') return false;
  const policy = getEdgePolicy(leagueCode, market);
  return policy?.status === 'GO';
}}
"""
    return ts_code


def main() -> int:
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv(override=False)
    except ImportError:
        pass

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    logger.info("Loading live canonical archive from Supabase PostgreSQL...")
    cache_file = DEFAULT_CACHE_DIR / "quant_canonical_snapshot.parquet"
    raw_df = load_canonical_dataframe(cache_path=cache_file, use_cache=False)
    if raw_df.empty:
        raise RuntimeError("archive.matches_canonical is empty; run Phase 1 backfill first.")

    with get_connection() as conn:
        archive_report = fetch_archive_verification_report(conn)

    audit = run_full_walkforward_audit(raw_df, n_boot=1000, seed=42)

    # Persist concise summary into archive.backtest_runs (isolated from public schema!)
    compact_payload = {
        "archive_summary": {
            "total_canonical_matches": archive_report["total_canonical_matches"],
            "sharp_close_pct": archive_report["sharp_close_pct"],
            "archive_schema_mb": archive_report["archive_schema_mb"],
            "unmapped_alias_count": archive_report["unmapped_alias_count"],
        },
        "split1_probabilistic": audit["split1_primary_holdout"]["probabilistic_metrics"],
        "split2_probabilistic": audit["split2_expanding_walkforward"]["probabilistic_metrics"],
        "split2_venue_comparison": audit["split2_expanding_walkforward"]["venue_comparison_tau_2pct"],
        "go_pockets_count": sum(
            1 for p in audit["split2_expanding_walkforward"]["league_market_pockets"] if p["verdict"] == "GO"
        ),
        "pilot_pockets_count": sum(
            1 for p in audit["split2_expanding_walkforward"]["league_market_pockets"] if p["verdict"] == "PILOT_WATCHLIST"
        ),
    }
    run_id = persist_backtest_run(
        experiment_name="SALMO_WALKFORWARD_EDGE_AUDIT_2021_2027",
        split_type="HOLDOUT_2526_2627_AND_EXPANDING_2324_2627",
        train_seasons=["2122", "2223", "2324", "2425"],
        val_seasons=["2223", "2324", "2425", "2526"],
        test_seasons=["2324", "2425", "2526", "2627"],
        total_matches=len(raw_df),
        summary_payload=compact_payload,
    )
    logger.info("Persisted experiment summary to archive.backtest_runs: run_id=%s", run_id)

    # Write Markdown Report
    md_path = REPO_ROOT / "docs" / "research" / "SALMO_WALKFORWARD_EDGE_AUDIT_2021_2027.md"
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_text = render_markdown_report(archive_report, audit, run_id)
    md_path.write_text(md_text, encoding="utf-8")

    # Write JSON Artifact
    json_path = REPO_ROOT / "docs" / "research" / "artifacts" / "salmo_walkforward_edge_audit_2021_2027.json"
    json_path.parent.mkdir(parents=True, exist_ok=True)
    full_artifact = {
        "backtest_run_id": run_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "archive_health": archive_report,
        "audit": audit,
    }
    json_path.write_text(json.dumps(full_artifact, indent=2, default=str), encoding="utf-8")

    # Write TypeScript Edge Policy Config
    ts_path = REPO_ROOT / "src" / "lib" / "archive" / "edgePolicyConfig.ts"
    ts_path.write_text(generate_ts_edge_policy(audit), encoding="utf-8")

    logger.info("Wrote report: %s", md_path)
    logger.info("Wrote artifact: %s", json_path)
    logger.info("Wrote TS policy: %s", ts_path)
    print(f"WALKFORWARD_AUDIT_COMPLETE run_id={run_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
