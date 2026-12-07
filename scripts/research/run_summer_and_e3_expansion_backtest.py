"""
SALMO — Free-Data Expansion Research Backtest (0 Paid API Calls)
Evaluates:
  1. `E3` (England League Two — standard football-data.co.uk `mmz4281/{season}/E3.csv`, full open+close ML/AH/OU25)
  2. Summer / Cross-Calendar Leagues from free `football-data.co.uk/new/{CODE}.csv`:
     - `USA` (MLS)
     - `BRA` (Brazil Serie A)
     - `SWE` (Sweden Allsvenskan)
     - `NOR` (Norway Eliteserien)
     - `DNK` (Denmark Superliga)
  3. Summarizes existing Phase 7B European Tier-2 candidates (`D2`, `SP2`, `F2`, `I2`, `E2`, `G1`, `SC0`)
     from `docs/research/artifacts/salmo_tier2_expansion_backtest.json`.

STRICT INVARIANTS:
  - 0 paid API calls (100% free Football-Data CSVs cached under `data/external/archive_cache/`).
  - ZERO writes to `public.*`, `league_registry.py`, or `edgePolicyConfig.ts` (live stays capped at 10 leagues).
  - Writes ONLY to `docs/research/artifacts/salmo_summer_and_e3_expansion_backtest.json`.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd

_REPO_ROOT = str(Path(__file__).resolve().parents[2])
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from pipelines.archive.config import DEFAULT_CACHE_DIR, DEFAULT_SEASONS, LEAGUE_REGISTRY
from pipelines.archive.sources.football_data import (
    fetch_football_data_csv,
    fetch_football_data_extra_csv,
    parse_football_data_csv,
    parse_football_data_extra_csv,
)
from pipelines.archive.transform.canonicalize import build_canonical_records
from pipelines.archive.transform.team_matcher import TeamMatcher
from pipelines.quant.backtest import (
    classify_pocket_verdict,
    evaluate_probabilistic_metrics,
    run_single_fold,
    simulate_bets,
    summarize_bets,
)
from scripts.research.run_tier2_expansion_backtest import (
    evaluate_single_league_walkforward,
    fit_independent_dixon_coles_mle,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("salmo.free_expansion")

OUTPUT_PATH = Path(_REPO_ROOT) / "docs" / "research" / "artifacts" / "salmo_summer_and_e3_expansion_backtest.json"
PHASE7B_ARTIFACT_PATH = Path(_REPO_ROOT) / "docs" / "research" / "artifacts" / "salmo_tier2_expansion_backtest.json"

EURO_WF_FOLDS: List[Tuple[List[str], List[str], List[str]]] = [
    (["2122"], ["2223"], ["2324"]),
    (["2122", "2223"], ["2324"], ["2425"]),
    (["2122", "2223", "2324"], ["2425"], ["2526"]),
    (["2122", "2223", "2324", "2425"], ["2526"], ["2627"]),
]

CALENDAR_WF_FOLDS: List[Tuple[List[str], List[str], List[str]]] = [
    (["2021"], ["2022"], ["2023"]),
    (["2021", "2022"], ["2023"], ["2024"]),
    (["2021", "2022", "2023"], ["2024"], ["2025"]),
    (["2021", "2022", "2023", "2024"], ["2025"], ["2026"]),
]


def canonical_records_to_quant_df(canonical_rows: Sequence[Dict[str, Any]], raw_fd_rows: Sequence[Dict[str, Any]]) -> pd.DataFrame:
    """Convert in-memory canonical dicts into the exact schema required by `pipelines.quant`."""
    if not canonical_rows:
        return pd.DataFrame()

    raw_index: Dict[Tuple[str, str, Any, str], Dict[str, Any]] = {}
    for fd in raw_fd_rows:
        key = (
            str(fd["league_code"]).upper(),
            str(fd["season_code"]),
            fd["match_date"],
            str(fd.get("home_team_raw") or ""),
        )
        raw_index[key] = fd

    enriched: List[Dict[str, Any]] = []
    for row in canonical_rows:
        spec = LEAGUE_REGISTRY[str(row["league_code"]).upper()]
        fd = raw_index.get(
            (str(row["league_code"]).upper(), str(row["season_code"]), row["match_date"], str(row["home_team_name"])),
            {},
        )
        out = {
            **row,
            "league_name": spec.league_name,
            "country": spec.country,
            "tier": spec.tier,
            "home_corners": fd.get("hc"),
            "away_corners": fd.get("ac"),
            "home_reds": fd.get("hr"),
            "away_reds": fd.get("ar"),
            "home_fouls": fd.get("hf"),
            "away_fouls": fd.get("af"),
        }
        enriched.append(out)

    df = pd.DataFrame(enriched)
    non_numeric = {
        "match_uid",
        "league_code",
        "league_name",
        "country",
        "season_code",
        "match_date",
        "kickoff_utc",
        "home_team_id",
        "away_team_id",
        "home_team_name",
        "away_team_name",
        "outcome_1x2",
        "btts_yes",
        "over_25",
        "has_pinnacle_close",
        "has_sharp_close",
        "has_xg",
        "sharp_open_source_1x2",
        "sharp_open_source_ou25",
        "sharp_open_source_ah",
        "sharp_close_source_1x2",
        "sharp_close_source_ou25",
        "sharp_close_source_ah",
    }
    for col in df.columns:
        if col not in non_numeric:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df["match_date"] = pd.to_datetime(df["match_date"]).dt.date
    df["btts_yes"] = df["btts_yes"].astype(bool)
    df["over_25"] = df["over_25"].astype(bool)
    df["has_pinnacle_close"] = df["has_pinnacle_close"].astype(bool)
    df["has_sharp_close"] = df["has_sharp_close"].astype(bool)
    df["has_xg"] = df["has_xg"].astype(bool)
    df["tier"] = df["tier"].astype(int)
    return df.sort_values(by=["match_date", "league_code", "match_uid"]).reset_index(drop=True)


def evaluate_extra_closing_only_walkforward(
    league_df: pd.DataFrame,
    league_code: str,
    folds: List[Tuple[List[str], List[str], List[str]]],
) -> Dict[str, Any]:
    """
    Evaluate 4-fold expanding walk-forward OOS for `/new/{CODE}.csv` leagues where only closing
    1X2 odds (`PSCH`/`BFECH`/`MaxCH`/`B365CH`) are archived (`opening_odds_available=False`).
    Assesses BOTH M2 bottom-up vs Market Max Close AND M4 Top-Down closing soft-vs-sharp disparity.
    """
    wf_test_parts: List[pd.DataFrame] = []
    wf_pred_parts: Dict[str, List[pd.DataFrame]] = {}
    fold_summaries: List[Dict[str, Any]] = []

    available_seasons = set(league_df["season_code"].astype(str).unique())
    for tr_s, va_s, te_s in folds:
        if not any(s in available_seasons for s in te_s):
            continue
        if not any(s in available_seasons for s in tr_s) or not any(s in available_seasons for s in va_s):
            continue
        t_df, p_map, f_meta = run_single_fold(league_df, tr_s, va_s, te_s)
        if t_df.empty:
            continue
        wf_test_parts.append(t_df)
        for mname, pdf in p_map.items():
            wf_pred_parts.setdefault(mname, []).append(pdf)
        fold_summaries.append(
            {
                "test_season": te_s[0],
                "train_n": f_meta["train_n"],
                "val_n": f_meta["val_n"],
                "test_n": f_meta["test_n"],
            }
        )

    wf_test_df = pd.concat(wf_test_parts, axis=0).reset_index(drop=True)
    wf_preds_map = {m: pd.concat(parts, axis=0).reset_index(drop=True) for m, parts in wf_pred_parts.items()}
    prob_metrics = evaluate_probabilistic_metrics(wf_test_df, wf_preds_map)

    iso_weeks = sorted(
        {(d.isocalendar()[0], d.isocalendar()[1]) for d in pd.to_datetime(wf_test_df["match_date"]).dt.date.tolist()}
    )
    active_oos_weeks = max(1, len(iso_weeks))
    wf_records = wf_test_df.to_dict("records")
    wf_pred_records = {k: v.to_dict("records") for k, v in wf_preds_map.items()}

    strategies = [
        ("M4_TopDown_SharpClose_Max", "Market_SharpClose", "market_max_close", False, False),
        ("M4_TopDown_SharpClose_Bet365", "Market_SharpClose", "bet365_close", False, False),
        ("M2_Enhanced_DC_Elo_MaxClose", "M2_Enhanced_DC_Elo_ProxyXG", "market_max_close", True, True),
        ("M2_Enhanced_DC_Elo_SharpClose", "M2_Enhanced_DC_Elo_ProxyXG", "sharp_close", True, True),
    ]

    execution: Dict[str, Any] = {}
    for strat_label, pred_key, venue, use_conf, use_reg in strategies:
        bdf = simulate_bets(
            wf_test_df,
            wf_preds_map[pred_key],
            strategy_name=strat_label,
            venue=venue,
            markets=("ML",),
            ev_threshold=0.02,
            use_confidence_gate=use_conf,
            use_regime_surcharge=use_reg,
            _df_records=wf_records,
            _pred_records=wf_pred_records[pred_key],
        )
        summ = summarize_bets(bdf, n_boot=1000, seed=42)
        ece = prob_metrics[pred_key]["ML"]["ece"]
        verdict = classify_pocket_verdict(summ, ece)
        clv = summ.get("mean_clv_pct")
        roi = float(summ.get("flat_yield_pct") or 0.0)
        bets_n = int(summ.get("bets") or 0)
        passed_gate = bets_n >= 40 and clv is not None and clv > 1.5 and roi > 0.0 and (ece is None or ece < 0.05)
        execution[strat_label] = {
            "ML": {
                **summ,
                "model_ece": ece,
                "audit_verdict": verdict,
                "est_bets_per_active_week": round(bets_n / active_oos_weeks, 2),
                "promotion_status": (
                    "SHADOW_CANDIDATE_PENDING_LIVE_CLV" if passed_gate else "NO-GO"
                ),
            }
        }

    return {
        "league_code": league_code,
        "opening_odds_available": False,
        "oos_matches": int(len(wf_test_df)),
        "oos_seasons": sorted(wf_test_df["season_code"].astype(str).unique().tolist()),
        "active_oos_weeks": active_oos_weeks,
        "folds": fold_summaries,
        "probabilistic_metrics": {
            k: {"ML": prob_metrics[k]["ML"], "BTTS": prob_metrics[k]["BTTS"], "OU25": prob_metrics[k]["OU25"]}
            for k in ("Market_SharpClose", "M1_Baseline_DixonColes", "M2_Enhanced_DC_Elo_ProxyXG")
        },
        "execution": execution,
    }


def main() -> int:
    cache_dir = DEFAULT_CACHE_DIR
    all_raw_fd: List[Dict[str, Any]] = []
    source_manifest: Dict[str, Any] = {}

    # 1. Fetch & parse E3 (2122..2627) from football-data.co.uk/mmz4281 (0 paid API calls)
    e3_rows: List[Dict[str, Any]] = []
    for sc in DEFAULT_SEASONS:
        fetched = fetch_football_data_csv(
            "E3",
            sc,
            cache_dir=cache_dir,
            prefer_local=False,
            polite_delay=0.4,
        )
        if fetched is None:
            continue
        parsed = parse_football_data_csv(fetched.raw_bytes, "E3", sc)
        e3_rows.extend(parsed)
    all_raw_fd.extend(e3_rows)
    source_manifest["E3"] = {"kind": "mmz4281", "raw_rows": len(e3_rows)}
    logger.info("[E3] Parsed %d historical rows across %s.", len(e3_rows), DEFAULT_SEASONS)

    # 2. Fetch & parse summer / cross-calendar leagues from /new/{CODE}.csv
    summer_codes = ("USA", "BRA", "SWE", "NOR", "DNK")
    for code in summer_codes:
        fetched = fetch_football_data_extra_csv(
            code,
            cache_dir=cache_dir,
            prefer_local=False,
            polite_delay=2.0,
        )
        if fetched is None:
            raise RuntimeError(f"Failed to download free CSV for {code}")
        parsed = parse_football_data_extra_csv(fetched.raw_bytes, code, min_year=2021)
        all_raw_fd.extend(parsed)
        source_manifest[code] = {
            "kind": "extra_new_csv",
            "url": fetched.source_url,
            "raw_rows": len(parsed),
        }
        logger.info("[%s] Parsed %d rows (2021+) from %s.", code, len(parsed), fetched.source_url)

    # 3. Canonicalize cleanly in memory (no writes to public.* or live scanner)
    canonical_rows, canon_summary = build_canonical_records(all_raw_fd, [], TeamMatcher())
    quant_df = canonical_records_to_quant_df(canonical_rows, all_raw_fd)
    logger.info(
        "Canonicalized %d total matches across E3 + 5 summer/extra leagues (sharp_close=%d).",
        len(quant_df),
        canon_summary.sharp_close_count,
    )

    calibration_by_league: Dict[str, Any] = {}
    walkforward_by_league: Dict[str, Any] = {}

    # E3: full opening + closing evaluation mirroring Phase 7B
    e3_df = quant_df[quant_df["league_code"] == "E3"].copy().reset_index(drop=True)
    calibration_by_league["E3"] = fit_independent_dixon_coles_mle(e3_df)
    calibration_by_league["E3"]["opening_odds_available"] = True
    walkforward_by_league["E3"] = evaluate_single_league_walkforward(e3_df, "E3", n_boot=1000, seed=42)

    # Summer & Cross-Calendar `/new/*.csv` leagues
    for code in summer_codes:
        ldf = quant_df[quant_df["league_code"] == code].copy().reset_index(drop=True)
        calibration_by_league[code] = fit_independent_dixon_coles_mle(ldf)
        calibration_by_league[code]["opening_odds_available"] = False
        folds = EURO_WF_FOLDS if code == "DNK" else CALENDAR_WF_FOLDS
        walkforward_by_league[code] = evaluate_extra_closing_only_walkforward(ldf, code, folds)

    # 4. Summarize existing European candidates (`D2`, `SP2`, `F2`) + current benchmark (`I2`, `E2`, `G1`, `SC0`)
    existing_phase7b_summary: Dict[str, Any] = {}
    if PHASE7B_ARTIFACT_PATH.is_file():
        p7b = json.loads(PHASE7B_ARTIFACT_PATH.read_text(encoding="utf-8"))
        for code in ("I2", "E2", "D2", "SP2", "F2", "G1", "SC0"):
            wf_entry = (p7b.get("walkforward_oos") or {}).get(code)
            if wf_entry:
                ml = ((wf_entry.get("execution") or {}).get("M4_TopDown_SharpOpen") or {}).get("ML", {})
                existing_phase7b_summary[code] = {
                    "oos_matches": wf_entry.get("oos_matches"),
                    "ml_bets": ml.get("bets"),
                    "ml_clv_pct": ml.get("mean_clv_pct"),
                    "ml_roi_pct": ml.get("flat_yield_pct"),
                    "ml_p_value": ml.get("yield_p_value"),
                    "phase7b_status": ml.get("phase7b_status"),
                }

    # Build strict promotion readiness table (respecting 10-league live ceiling + monetization/Brier gate)
    promotion_candidates: List[Dict[str, Any]] = []
    e3_ml = walkforward_by_league["E3"]["execution"]["M4_TopDown_SharpOpen"]["ML"]
    promotion_candidates.append(
        {
            "league_code": "E3",
            "league_name": "England League Two",
            "active_months": "Aug-May (Midweek + Weekend)",
            "opening_odds_available": True,
            "oos_matches": walkforward_by_league["E3"]["oos_matches"],
            "primary_strategy": "M4_TopDown_SharpOpen @ market_max_open",
            "ml_bets": e3_ml["bets"],
            "mean_clv_pct": e3_ml["mean_clv_pct"],
            "flat_roi_pct": e3_ml["flat_yield_pct"],
            "yield_p_value": e3_ml["yield_p_value"],
            "recommended_action": (
                "SLOT_SWAP_OR_POST_150_EXPANSION"
                if e3_ml["phase7b_status"] in ("GO", "GO_CANDIDATE", "PILOT_WATCHLIST")
                else "KEEP_OFFLINE_NO_GO"
            ),
            "tier_verdict": e3_ml["phase7b_status"],
        }
    )

    for code in summer_codes:
        wf = walkforward_by_league[code]
        m4_close = wf["execution"]["M4_TopDown_SharpClose_Max"]["ML"]
        m2_close = wf["execution"]["M2_Enhanced_DC_Elo_MaxClose"]["ML"]
        m2_brier = wf["probabilistic_metrics"]["M2_Enhanced_DC_Elo_ProxyXG"]["ML"]["brier"]
        close_brier = wf["probabilistic_metrics"]["Market_SharpClose"]["ML"]["brier"]
        promotion_candidates.append(
            {
                "league_code": code,
                "league_name": LEAGUE_REGISTRY[code].league_name,
                "active_months": "Jul-May" if code == "DNK" else "Mar-Nov (Summer / Off-Peak Europe)",
                "opening_odds_available": False,
                "oos_matches": wf["oos_matches"],
                "primary_strategy": "M4_TopDown_SharpClose_Max @ market_max_close (Closing Disparity)",
                "ml_bets": m4_close["bets"],
                "mean_clv_pct": m4_close["mean_clv_pct"],
                "flat_roi_pct": m4_close["flat_yield_pct"],
                "yield_p_value": m4_close["yield_p_value"],
                "m2_brier": m2_brier,
                "sharp_close_brier": close_brier,
                "m2_quant_clv_pct": m2_close["mean_clv_pct"],
                "m2_quant_roi_pct": m2_close["flat_yield_pct"],
                "recommended_action": m4_close["promotion_status"],
                "tier_verdict": (
                    "SHADOW_CANDIDATE_POST_150"
                    if m4_close["promotion_status"] == "SHADOW_CANDIDATE_PENDING_LIVE_CLV"
                    else "NO-GO"
                ),
            }
        )

    artifact = {
        "module": "Module 2 — Free Expansion & Summer/Midweek Offline Backtest",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "paid_api_calls": 0,
        "promotion_guardrails": {
            "live_active_league_ceiling": 10,
            "current_live_leagues": 10,
            "requires_before_expanding_to_20_25_leagues": {
                "settled_picks_target": "150-200+",
                "brier_target": "< 0.153",
                "clv_target": "> 0%",
                "monetization_enabled": True,
            },
            "summer_csv_note": "/new/*.csv carries closing 1X2 sharp & soft odds only (no opening odds); passing leagues stay SHADOW/pre-validated until forward OddsPapi CLV verification.",
        },
        "source_manifest": source_manifest,
        "independent_calibration": calibration_by_league,
        "walkforward_oos": walkforward_by_league,
        "existing_tier2_european_reference": existing_phase7b_summary,
        "promotion_candidates_summary": promotion_candidates,
    }

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(artifact, indent=2), encoding="utf-8")
    logger.info("Saved offline expansion backtest report to %s", OUTPUT_PATH)
    for row in promotion_candidates:
        logger.info(
            "SUMMARY [%s] OOS=%d bets=%d CLV=%s%% ROI=%+.2f%% p=%.4f -> %s",
            row["league_code"],
            row["oos_matches"],
            row["ml_bets"],
            row["mean_clv_pct"],
            row["flat_roi_pct"],
            row["yield_p_value"],
            row["recommended_action"],
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
