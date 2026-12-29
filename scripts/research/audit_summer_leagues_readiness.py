"""
SALMO Phase 12C — Independent Walk-Forward Calibration & Readiness Audit
for Summer-Gap Candidate Leagues (`BRA, USA, SWE, NOR`).

Strictly Read-Only & $0 Paid API:
  - Loads DB credentials in-memory from `--env-dir` (default: main checkout `.env`/`.env.local`)
    without copying `.env` or printing any secret/URL/key.
  - Connects with `default_transaction_read_only=on` and runs `SET TRANSACTION READ ONLY`.
  - Runs independent chronological expanding walk-forward Dixon-Coles + Elo calibration
    (`2023..2026`, 30-day refit steps, `match_date < cutoff_date`) alongside naive EPL
    parameter transfer (`E0` cutoffs strictly `<= cutoff_date`).
  - Separates Primary Pinnacle (`PIN`) and Secondary Betfair Exchange (`BFE`) closing
    benchmarks strictly (`blended: false`).
  - Explicitly reports closing-only limitations (0 opening odds, 0 AH, 0 O/U 2.5 history),
    OddsPapi local cache IDs, The Odds API `sport_key` verification status, provider alias
    gaps, and honest comparison against Phase 5/6 closing-only proxy ROI figures.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.research.audit_league_intelligence_matrix import (
    DEFAULT_MAIN_REPO,
    compute_alias_readiness,
    effective_era_start,
    fetch_archive_matches,
    fetch_team_aliases,
    load_dsn_in_memory,
    load_tournaments_cache,
    open_readonly_connection,
    run_league_walk_forward,
    summarize_league_predictions,
)

SUMMER_LEAGUES = ("BRA", "USA", "SWE", "NOR")
DEFAULT_OUT_DIR = Path(r"C:\Users\RYZEN\.antigravity-ide\SALMO-research-phase12c-out")
DEFAULT_REPORT_PATH = REPO_ROOT / "docs" / "research" / "PHASE12C_SUMMER_LEAGUES_READINESS.md"
PHASE56_ARTIFACT = REPO_ROOT / "docs" / "research" / "artifacts" / "salmo_summer_and_e3_expansion_backtest.json"

# Strictly honest verification metadata from local repo inspection (never guessed)
PROVIDER_METADATA: Dict[str, Dict[str, Any]] = {
    "BRA": {
        "expected_oddspapi_tid": 325,
        "toa_sport_key": "soccer_brazil_campeonato",
        "toa_key_status": "UNVERIFIED_LOCAL",
        "calendar": "Apr–Dec (YYYY)",
    },
    "USA": {
        "expected_oddspapi_tid": 242,
        "toa_sport_key": "soccer_usa_mls",
        "toa_key_status": "UNVERIFIED_LOCAL",
        "calendar": "Feb–Dec (YYYY)",
    },
    "SWE": {
        "expected_oddspapi_tid": 40,
        "toa_sport_key": None,
        "toa_key_status": "UNKNOWN",
        "calendar": "Apr–Nov (YYYY)",
    },
    "NOR": {
        "expected_oddspapi_tid": 20,
        "toa_sport_key": None,
        "toa_key_status": "UNKNOWN",
        "calendar": "Apr–Dec (YYYY)",
    },
}


def load_phase56_context(path: Path = PHASE56_ARTIFACT) -> Dict[str, Dict[str, Any]]:
    if not path.is_file():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: Dict[str, Dict[str, Any]] = {}
    for entry in raw.get("promotion_candidates_summary", []):
        code = str(entry.get("league_code") or "").upper()
        if code in SUMMER_LEAGUES:
            out[code] = {
                "oos_matches": entry.get("oos_matches"),
                "ml_bets": entry.get("ml_bets"),
                "proxy_mean_clv_pct": entry.get("mean_clv_pct"),
                "proxy_flat_roi_pct": entry.get("flat_roi_pct"),
                "proxy_p_value": entry.get("yield_p_value"),
                "prior_verdict": entry.get("tier_verdict"),
            }
    return out


def classify_summer_league(
    code: str,
    summary: Dict[str, Any],
    alias_cov: Dict[str, Any],
    tid_verified: bool,
    phase56: Dict[str, Any],
) -> Dict[str, Any]:
    """Honest pre-SHADOW readiness classification — never promotes prematurely without provider aliases."""
    op_cov = alias_cov["oddspapi"]["active_coverage_pct"] or 0.0
    toa_cov = alias_cov["the_odds_api"]["active_coverage_pct"] or 0.0
    fd_cov = alias_cov["football_data"]["active_coverage_pct"] or 0.0
    toa_status = PROVIDER_METADATA[code]["toa_key_status"]

    blockers: List[str] = ["Closing-only archive (0 opening odds, 0 AH, 0 O/U 2.5)"]
    if op_cov < 80.0:
        blockers.append(f"oddspapi alias coverage {op_cov:.1f}% < 80%")
    if toa_cov < 80.0:
        blockers.append(f"the_odds_api alias coverage {toa_cov:.1f}% < 80%")
    if toa_status != "VERIFIED":
        blockers.append(f"the_odds_api sport_key {toa_status}")
    if fd_cov < 100.0:
        blockers.append(f"football_data alias coverage {fd_cov:.1f}%")
    if not tid_verified:
        blockers.append("OddsPapi tournamentId UNVERIFIED")

    prior_v = str(phase56.get("prior_verdict") or "")
    # Honest tier: archive + independent calibration ready, awaiting provider aliases & sport_key verification
    if prior_v == "NO-GO" or (phase56.get("proxy_flat_roi_pct") is not None and float(phase56["proxy_flat_roi_pct"]) < 0):
        rec = "DEFER"
        rationale = "Negative prior closing-only proxy ROI; keep in RESEARCH/DEFER until live forward evidence warrants revisiting."
    else:
        rec = "RESEARCH"
        rationale = "Archive & independent DC+Elo calibration ready (potential May–Aug SHADOW_CANDIDATE AFTER provider alias seeding & live /v4/sports verification)."

    return {
        "recommended_status": rec,
        "rationale": rationale,
        "prerequisites_before_shadow": blockers,
    }


def render_markdown(payload: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# Phase 12C — Summer Leagues Independent Walk-Forward Readiness (`BRA, USA, SWE, NOR`)")
    lines.append("")
    lines.append(f"- **Generated (UTC):** `{payload['generated_utc']}`")
    lines.append(f"- **Data Source:** `{payload['data_source']}` (`transaction_read_only=on`, `$0.00` API spend, `blended=false`)")
    lines.append(f"- **Tournaments Cache:** `{payload['tournaments_cache_status']}`")
    lines.append("- **Closing-Only Limitation:** Football-Data `/new/{BRA,USA,SWE,NOR}.csv` provides **closing 1X2 odds only** (`0` opening odds, `0` Asian Handicap, `0` O/U 2.5). Earlier Phase 5/6 proxy ROI figures below cannot be treated as live executable edge without forward OddsPapi CLV verification.")
    lines.append("- **Registry Safety:** `league_registry.py` and scheduled scanner workflows remain **unchanged**. `BRA, USA, SWE, NOR` remain outside `DEFAULT_BACKFILL_LEAGUES`.")
    lines.append("")

    # Table 1: Independent Walk-Forward Calibration
    lines.append("## 1. Independent Walk-Forward Calibration (`2023–2026`, `blended: false`)")
    lines.append("")
    lines.append("| League | Archive n (Span) | OOS n | `gamma` (mean ± std) | `rho` (mean ± std) | `xi` / `w_elo` | Prod `fit_live` `(rho, lam3)` | Indep LL (matched n) | EPL-Transfer LL | ΔLL (Indep − Transfer, 95% CI) | Brier | ECE (10b) | vs PIN ΔLL (`n`, `%`) | vs BFE ΔLL (`n`, `%`) |")
    lines.append("|---|---:|---:|---|---|---|---:|---:|---:|---|---:|---:|---|---|")
    for code in SUMMER_LEAGUES:
        d = payload["leagues"][code]
        s = d["summary"]
        p = s["params"]
        tr = s["vs_epl_transfer"] or {}
        vp = s["vs_pin"]
        vb = s["vs_bfe"]
        ll_ind_tr = f"{tr['indep_metrics']['log_loss']:.5f} (`{tr['n']}`)" if tr.get("indep_metrics") else "—"
        ll_tr = f"{tr['epl_transfer_metrics']['log_loss']:.5f}" if tr.get("epl_transfer_metrics") else "—"
        d_ll_tr = f"{tr['delta_ll_indep_minus_epl_transfer']:+.5f}" if tr.get("delta_ll_indep_minus_epl_transfer") is not None else "—"
        ci_tr = f"`[{tr['delta_ll_ci95'][0]:+.5f}, {tr['delta_ll_ci95'][1]:+.5f}]`" if tr.get("delta_ll_ci95") else "—"
        pin_s = f"{vp['delta_ll_model_minus_pin']:+.5f} (`{vp['n']}`, `{vp['coverage_pct']:.1f}%`)" if vp.get("n") else "`0` (`0.0%`)"
        bfe_s = f"{vb['delta_ll_model_minus_bfe']:+.5f} (`{vb['n']}`, `{vb['coverage_pct']:.1f}%`)" if vb.get("n") else "`0` (`0.0%`)"
        lines.append(
            f"| **{code}** | {d['archive_n']} (`{d['first_date']} → {d['last_date']}`) | {s['n_oos']} | "
            f"{p['gamma_mean']:.4f} ± {p['gamma_std']:.4f} | {p['rho_mean']:.4f} ± {p['rho_std']:.4f} | "
            f"`{d['xi_tuned']:.4f}` / `{d['w_elo_tuned']:.2f}` | `({d['prod_live_rho']:.4f}, {d['prod_live_lam3']:.4f})` | "
            f"{ll_ind_tr} | {ll_tr} | {d_ll_tr} {ci_tr} | {s['model']['brier']:.4f} | {s['model']['ece_10b']:.4f} | "
            f"{pin_s} | {bfe_s} |"
        )
    lines.append("")

    # Table 2: Provider Readiness & Phase 5/6 Proxy Comparison
    lines.append("## 2. Provider Readiness, Alias Gaps & Honest Phase 5/6 Comparison")
    lines.append("")
    lines.append("| League | OddsPapi ID (Cache) | The Odds API `sport_key` | Active Aliases (`FD / OP / TOA`) | Phase 5/6 Closing-Only Proxy ROI (p-val) | Prior Verdict | Phase 12C Rec |")
    lines.append("|---|---|---|---|---|---|---|")
    for code in SUMMER_LEAGUES:
        d = payload["leagues"][code]
        pm = PROVIDER_METADATA[code]
        ac = d["alias_coverage"]
        fdp = f"{ac['football_data']['active_coverage_pct']:.0f}%" if ac["football_data"]["active_coverage_pct"] is not None else "—"
        opp = f"{ac['oddspapi']['active_coverage_pct']:.0f}%" if ac["oddspapi"]["active_coverage_pct"] is not None else "—"
        toap = f"{ac['the_odds_api']['active_coverage_pct']:.0f}%" if ac["the_odds_api"]["active_coverage_pct"] is not None else "—"
        tid_s = f"`{pm['expected_oddspapi_tid']}` (`OK`)" if d["tid_verified"] else "`UNVERIFIED`"
        toa_s = f"`{pm['toa_sport_key']}` (`{pm['toa_key_status']}`)" if pm["toa_sport_key"] else f"`{pm['toa_key_status']}`"
        p56 = d["phase56_context"]
        p56_roi = f"{p56['proxy_flat_roi_pct']:+.2f}% (n={p56['ml_bets']}, p={p56['proxy_p_value']:.4f})" if p56.get("proxy_flat_roi_pct") is not None else "—"
        lines.append(
            f"| **{code}** | {tid_s} | {toa_s} | `{fdp} / {opp} / {toap}` | {p56_roi} | `{p56.get('prior_verdict', '—')}` | **`{d['classification']['recommended_status']}`** |"
        )
    lines.append("")

    # Section 3: Honest Rationale & Prerequisites
    lines.append("## 3. Readiness Decisions & Prerequisites Before Any `SHADOW` Onboarding")
    lines.append("")
    for code in SUMMER_LEAGUES:
        d = payload["leagues"][code]
        c = d["classification"]
        lines.append(f"- **{code}** → **`{c['recommended_status']}`**: {c['rationale']}")
        lines.append(f"  - Prerequisites: {'; '.join(c['prerequisites_before_shadow'])}.")
    lines.append("")

    # Section 4: Per-Fold Parameter Stability
    lines.append("## 4. Per-Fold Parameter Stability (`2023–2026` + `E0` Reference)")
    lines.append("")
    lines.append("| League | Fold | Refit Cutoffs | `gamma` | `rho` | `mu0` | Avg Goals |")
    lines.append("|---|---|---:|---:|---:|---:|---:|")
    for code in SUMMER_LEAGUES:
        for fp in payload["leagues"][code]["fold_params"]:
            lines.append(
                f"| {code} | {fp['season_code']} | {fp['n_cutoffs']} | {fp['gamma_mean']:.4f} | "
                f"{fp['rho_mean']:.4f} | {fp['mu0_mean']:.4f} | {fp['avg_goals_mean']:.3f} |"
            )
    lines.append("")
    return "\n".join(lines)


def run_audit(
    *,
    env_dir: Path,
    out_dir: Path,
    report_path: Path,
    tournaments_cache: Optional[Path] = None,
) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    t_cache = load_tournaments_cache(tournaments_cache)
    cache_status = f"LOADED ({len(t_cache)} tournaments)" if t_cache else "MISSING (all IDs UNVERIFIED)"
    phase56_all = load_phase56_context()

    dsn = load_dsn_in_memory(env_dir)
    with open_readonly_connection(dsn) as conn:
        matches_df = fetch_archive_matches(conn, ("E0", *SUMMER_LEAGUES))
        aliases_df = fetch_team_aliases(conn, ("E0", *SUMMER_LEAGUES))

    e0_df = matches_df[(matches_df["league_code"] == "E0") & (matches_df["match_date"] >= effective_era_start("E0"))].copy()
    e0_wf = run_league_walk_forward(e0_df, "E0", record_cutoffs=True)
    epl_cutoffs = e0_wf["cutoff_params"]

    leagues_out: Dict[str, Any] = {}
    for code in SUMMER_LEAGUES:
        raw_lg = matches_df[matches_df["league_code"] == code].copy()
        lg_df = raw_lg[raw_lg["match_date"] >= effective_era_start(code)].copy()
        wf = run_league_walk_forward(lg_df, code, epl_cutoff_params=epl_cutoffs)
        summary = summarize_league_predictions(wf["pred_rows"])
        alias_cov = compute_alias_readiness(code, raw_lg, aliases_df)
        tid = int(PROVIDER_METADATA[code]["expected_oddspapi_tid"])
        tid_verified = tid in t_cache
        p56 = phase56_all.get(code, {})
        cls = classify_summer_league(code, summary, alias_cov, tid_verified, p56)

        leagues_out[code] = {
            "archive_n": int(len(raw_lg)),
            "first_date": str(raw_lg["match_date"].min()) if not raw_lg.empty else None,
            "last_date": str(raw_lg["match_date"].max()) if not raw_lg.empty else None,
            "xi_tuned": wf["xi_tuned"],
            "w_elo_tuned": wf["w_elo_tuned"],
            "prod_live_rho": wf["prod_live_rho"],
            "prod_live_lam3": wf["prod_live_lam3"],
            "fold_params": wf["fold_params"],
            "summary": summary,
            "alias_coverage": alias_cov,
            "tid_verified": tid_verified,
            "oddspapi_tid": tid if tid_verified else None,
            "phase56_context": p56,
            "classification": cls,
        }

    payload: Dict[str, Any] = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "data_source": "supabase_read_only",
        "blended": False,
        "paid_api_calls": 0,
        "tournaments_cache_status": cache_status,
        "leagues": leagues_out,
    }

    (out_dir / "phase12c_summer_leagues_readiness.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=True) + "\n", encoding="utf-8", newline="\n"
    )
    report_path.write_text(render_markdown(payload).rstrip("\n") + "\n", encoding="utf-8", newline="\n")
    return payload


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Phase 12C Summer Leagues Independent Walk-Forward Audit")
    parser.add_argument("--env-dir", type=Path, default=DEFAULT_MAIN_REPO)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--report-path", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument("--tournaments-cache", type=Path, default=None)
    args = parser.parse_args(argv)

    payload = run_audit(
        env_dir=args.env_dir,
        out_dir=args.out_dir,
        report_path=args.report_path,
        tournaments_cache=args.tournaments_cache,
    )
    print(json.dumps({
        "status": "OK",
        "leagues": {k: {"n_oos": v["summary"]["n_oos"], "rec": v["classification"]["recommended_status"]} for k, v in payload["leagues"].items()},
        "report_path": str(args.report_path),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
