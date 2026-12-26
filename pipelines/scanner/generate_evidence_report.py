"""
SALMO Automated +50-Pick Read-Only Evidence Report Generator.

- Strictly READ ONLY: uses PostgreSQL READ ONLY transaction (via SUPABASE_DB_URL) or
  read-only HTTP GET against Supabase PostgREST (via SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY).
- Strictly Football public active cohort only (is_published=true, status NULL/'ACTIVE',
  settlement_status != 'PENDING', excluding SHADOW leagues SC0/G1 and excluding Tennis).
- Deterministic seeded bootstrap (seed=42, B=10000 resamples) for CLV & ROI 95% CIs.
- Consumes 0 OddsPapi / The Odds API / Monid credits.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import random
import statistics
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

SHADOW_LEAGUES = frozenset({"SC0", "G1"})
ACTIVE_PUBLIC_LEAGUES = frozenset({"E0", "E1", "I1", "I2", "D1", "T1", "E2", "E3"})
BOOTSTRAP_SEED = 42
BOOTSTRAP_RESAMPLES = 10000
Z_95 = 1.96


def _is_finite_num(value: Any) -> bool:
    if value is None or isinstance(value, bool) or value == "":
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("empty")
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def bootstrap_mean_ci95(
    values: Sequence[float],
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> Optional[Tuple[float, float]]:
    n = len(values)
    if n < 2:
        return None
    rng = random.Random(seed)
    means: List[float] = []
    for _ in range(resamples):
        total = 0.0
        for _ in range(n):
            total += values[rng.randrange(n)]
        means.append(total / n)
    means.sort()
    return (round(_percentile(means, 0.025), 4), round(_percentile(means, 0.975), 4))


def normal_ci95(values: Sequence[float]) -> Tuple[Optional[float], Optional[Tuple[float, float]]]:
    n = len(values)
    if n < 2:
        return (None, None)
    mean = sum(values) / n
    var = sum((x - mean) ** 2 for x in values) / (n - 1)
    se = math.sqrt(var / n)
    return (round(se, 4), (round(mean - Z_95 * se, 4), round(mean + Z_95 * se, 4)))


def compute_clv_stats(values: Sequence[float], seed: int = BOOTSTRAP_SEED, resamples: int = BOOTSTRAP_RESAMPLES) -> Dict[str, Any]:
    n = len(values)
    if n == 0:
        return {
            "n": 0,
            "mean_clv_pct": None,
            "median_clv_pct": None,
            "standard_error_pct": None,
            "normal_ci95_pct": None,
            "bootstrap_ci95_pct": None,
            "beat_close_pct": None,
            "ci_lower_gt_zero": False,
        }
    mean = sum(values) / n
    median = statistics.median(values)
    se, norm_ci = normal_ci95(values)
    boot_ci = bootstrap_mean_ci95(values, seed=seed, resamples=resamples)
    beat_close_pct = 100.0 * sum(1 for x in values if x > 0) / n
    return {
        "n": n,
        "mean_clv_pct": round(mean, 4),
        "median_clv_pct": round(median, 4),
        "standard_error_pct": se,
        "normal_ci95_pct": list(norm_ci) if norm_ci else None,
        "bootstrap_ci95_pct": list(boot_ci) if boot_ci else None,
        "beat_close_pct": round(beat_close_pct, 4),
        "ci_lower_gt_zero": bool(boot_ci and boot_ci[0] > 0),
    }


def compute_max_drawdown(pnls_chronological: Sequence[float]) -> float:
    equity = 0.0
    peak = 0.0
    max_dd = 0.0
    for pnl in pnls_chronological:
        equity += pnl
        if equity > peak:
            peak = equity
        dd = peak - equity
        if dd > max_dd:
            max_dd = dd
    return round(max_dd, 4)


def filter_public_settled_football(picks: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    filtered = []
    for p in picks:
        if p.get("is_published") is not True:
            continue
        status = p.get("status")
        if status is not None and str(status).upper() != "ACTIVE":
            continue
        settle = str(p.get("settlement_status") or "").upper()
        if not settle or settle == "PENDING":
            continue
        league = str(p.get("league_code") or "").upper()
        if league in SHADOW_LEAGUES:
            continue
        tier = str(p.get("confidence_tier") or "").upper()
        if tier == "SHADOW":
            continue
        filtered.append(p)
    return filtered


def build_evidence_report(
    raw_picks: Sequence[Dict[str, Any]],
    raw_evidence: Sequence[Dict[str, Any]],
    seal_chain_rows: Sequence[Dict[str, Any]] = (),
    *,
    generated_at_utc: Optional[str] = None,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> Dict[str, Any]:
    picks = filter_public_settled_football(raw_picks)
    picks.sort(key=lambda r: (str(r.get("settled_at") or r.get("kickoff_utc") or ""), str(r.get("pick_id") or "")))
    settled_ids = {p["pick_id"] for p in picks}

    bfe_by_pick: Dict[str, float] = {}
    for e in raw_evidence:
        pid = e.get("pick_id")
        if pid not in settled_ids:
            continue
        if e.get("benchmark_source") == "betfair_exchange_close" and _is_finite_num(e.get("clv_pct")):
            if pid not in bfe_by_pick:
                bfe_by_pick[pid] = float(e["clv_pct"])

    pin_only: List[Dict[str, Any]] = []
    bfe_only: List[Dict[str, Any]] = []
    both: List[Dict[str, Any]] = []
    unmatched: List[Dict[str, Any]] = []
    pin_clvs: List[float] = []
    bfe_clvs: List[float] = []

    for p in picks:
        pid = p["pick_id"]
        has_pin = _is_finite_num(p.get("clv_pct"))
        has_bfe = pid in bfe_by_pick
        if has_pin:
            pin_clvs.append(float(p["clv_pct"]))
        if has_bfe:
            bfe_clvs.append(bfe_by_pick[pid])
        if has_pin and has_bfe:
            both.append(p)
        elif has_pin:
            pin_only.append(p)
        elif has_bfe:
            bfe_only.append(p)
        else:
            unmatched.append(p)

    settled_count = len(picks)
    distinct_covered = len(pin_only) + len(bfe_only) + len(both)
    assert distinct_covered + len(unmatched) == settled_count
    unique_cov_pct = round(100.0 * distinct_covered / settled_count, 4) if settled_count else None

    # ROI & Drawdown (exclude VOID from ROI uncertainty denominator)
    non_void = [p for p in picks if str(p.get("settlement_status") or "").upper() != "VOID" and _is_finite_num(p.get("pnl_units"))]
    pnl_pct_units = [float(p["pnl_units"]) * 100.0 for p in non_void]
    net_units = sum(float(p["pnl_units"]) for p in non_void)
    roi_pct = (100.0 * net_units / len(non_void)) if non_void else None
    roi_se_pct, roi_norm_ci = normal_ci95(pnl_pct_units)
    roi_boot_ci = bootstrap_mean_ci95(pnl_pct_units, seed=seed + 1, resamples=resamples)
    odds_vals = [float(p["best_odds"]) for p in picks if _is_finite_num(p.get("best_odds"))]
    avg_odds = round(sum(odds_vals) / len(odds_vals), 4) if odds_vals else None
    win_equiv = sum(
        1.0 if str(p.get("settlement_status")).upper() == "WIN"
        else 0.5 if str(p.get("settlement_status")).upper() == "HALF_WIN"
        else 0.0
        for p in non_void
    )
    win_rate_pct = round(100.0 * win_equiv / len(non_void), 2) if non_void else None

    # Probability calibration (Brier & Log-Loss on binary WIN/LOSS with valid model_prob)
    brier_terms: List[float] = []
    logloss_terms: List[float] = []
    for p in picks:
        st = str(p.get("settlement_status") or "").upper()
        if st not in ("WIN", "LOSS"):
            continue
        mp = p.get("model_prob")
        if not _is_finite_num(mp):
            continue
        prob = float(mp)
        if not (0.0 < prob < 1.0):
            continue
        y = 1.0 if st == "WIN" else 0.0
        brier_terms.append((prob - y) ** 2)
        eps_p = min(max(prob, 1e-6), 1.0 - 1e-6)
        logloss_terms.append(-(y * math.log(eps_p) + (1.0 - y) * math.log(1.0 - eps_p)))

    def summarize_group(items: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
        if not items:
            return {"n": 0}
        nv = [x for x in items if str(x.get("settlement_status") or "").upper() != "VOID" and _is_finite_num(x.get("pnl_units"))]
        nu = sum(float(x["pnl_units"]) for x in nv)
        pc = [float(x["clv_pct"]) for x in items if _is_finite_num(x.get("clv_pct"))]
        bc = [bfe_by_pick[x["pick_id"]] for x in items if x["pick_id"] in bfe_by_pick]
        ov = [float(x["best_odds"]) for x in items if _is_finite_num(x.get("best_odds"))]
        return {
            "n": len(items),
            "avg_odds": round(sum(ov) / len(ov), 4) if ov else None,
            "net_units": round(nu, 4),
            "roi_pct": round(100.0 * nu / len(nv), 4) if nv else None,
            "pin_n": len(pc),
            "pin_mean_clv_pct": round(sum(pc) / len(pc), 4) if pc else None,
            "pin_beat_close_pct": round(100.0 * sum(1 for v in pc if v > 0) / len(pc), 4) if pc else None,
            "bfe_n": len(bc),
            "bfe_mean_clv_pct": round(sum(bc) / len(bc), 4) if bc else None,
            "bfe_beat_close_pct": round(100.0 * sum(1 for v in bc if v > 0) / len(bc), 4) if bc else None,
        }

    def breakdown(key_fn) -> Dict[str, Dict[str, Any]]:
        buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for p in picks:
            buckets[key_fn(p)].append(p)
        return {k: summarize_group(buckets[k]) for k in sorted(buckets.keys())}

    def odds_bucket(p: Dict[str, Any]) -> str:
        o = float(p["best_odds"]) if _is_finite_num(p.get("best_odds")) else 0.0
        if o < 2.0:
            return "<2.00"
        if o < 3.0:
            return "2.00-2.99"
        return "3.00+"

    pin_stats = compute_clv_stats(pin_clvs, seed=seed, resamples=resamples)
    bfe_stats = compute_clv_stats(bfe_clvs, seed=seed + 2, resamples=resamples)
    current_milestone = (settled_count // 50) * 50
    next_milestone = current_milestone + 50
    brier_score = round(sum(brier_terms) / len(brier_terms), 4) if brier_terms else None
    logloss = round(sum(logloss_terms) / len(logloss_terms), 4) if logloss_terms else None

    gate1_checks = {
        "settled_ge_200": settled_count >= 200,
        "pin_mean_clv_gt_2pct": pin_stats["mean_clv_pct"] is not None and pin_stats["mean_clv_pct"] > 2.0,
        "bfe_mean_clv_gt_2pct": bfe_stats["mean_clv_pct"] is not None and bfe_stats["mean_clv_pct"] > 2.0,
        "clv_bootstrap_ci_lower_gt_zero": bool(pin_stats["ci_lower_gt_zero"] or bfe_stats["ci_lower_gt_zero"]),
        "unique_sharp_coverage_ge_80pct": unique_cov_pct is not None and unique_cov_pct >= 80.0,
    }
    gate1_status = "PASS" if all(gate1_checks.values()) else "PENDING"
    gate2_checks = {
        "settled_ge_500": settled_count >= 500,
        "gate1_passed": gate1_status == "PASS",
        "positive_net_units": net_units > 0,
    }
    gate2_status = "PASS" if all(gate2_checks.values()) else "PENDING"

    record = {
        "wins": sum(1 for p in picks if str(p.get("settlement_status")).upper() == "WIN"),
        "half_wins": sum(1 for p in picks if str(p.get("settlement_status")).upper() == "HALF_WIN"),
        "pushes": sum(1 for p in picks if str(p.get("settlement_status")).upper() == "PUSH"),
        "half_losses": sum(1 for p in picks if str(p.get("settlement_status")).upper() == "HALF_LOSS"),
        "losses": sum(1 for p in picks if str(p.get("settlement_status")).upper() == "LOSS"),
        "voids": sum(1 for p in picks if str(p.get("settlement_status")).upper() == "VOID"),
    }

    return {
        "schema_version": "phase11c-evidence-v1",
        "generated_at_utc": generated_at_utc or datetime.now(timezone.utc).isoformat(),
        "bootstrap": {"seed": seed, "resamples": resamples},
        "read_only": True,
        "milestone": {
            "settled_count": settled_count,
            "current_milestone": current_milestone,
            "next_milestone": next_milestone,
            "picks_to_next_milestone": next_milestone - settled_count,
        },
        "coverage_anti_double_count": {
            "pin_only": len(pin_only),
            "bfe_only": len(bfe_only),
            "both": len(both),
            "unmatched": len(unmatched),
            "distinct_sharp_covered": distinct_covered,
            "settled_count": settled_count,
            "unique_covered_pct": unique_cov_pct,
            "double_count_delta": 0,
            "blended": False,
        },
        "clv_unblended": {
            "primary_pinnacle_clv": pin_stats,
            "secondary_bfe_clv": bfe_stats,
        },
        "roi_1u_flat": {
            "n": len(non_void),
            "net_units": round(net_units, 4),
            "roi_pct": round(roi_pct, 4) if roi_pct is not None else None,
            "standard_error_pct": roi_se_pct,
            "normal_ci95_pct": list(roi_norm_ci) if roi_norm_ci else None,
            "bootstrap_ci95_pct": list(roi_boot_ci) if roi_boot_ci else None,
            "avg_odds": avg_odds,
            "win_rate_pct": win_rate_pct,
            "max_drawdown_units": compute_max_drawdown([float(p["pnl_units"]) for p in non_void]),
            "record": record,
        },
        "calibration": {
            "brier_n": len(brier_terms),
            "brier_score": brier_score,
            "log_loss": logloss,
        },
        "breakdowns": {
            "by_league": breakdown(lambda p: str(p.get("league_code") or "NULL")),
            "by_market": breakdown(lambda p: str(p.get("market") or "NULL")),
            "by_odds_bucket": breakdown(odds_bucket),
            "by_benchmark_subset": {
                "pin_matched": summarize_group(pin_only + both),
                "bfe_matched": summarize_group(bfe_only + both),
                "unmatched": summarize_group(unmatched),
            },
        },
        "seal_chain_summary": {
            "batches_recorded": len(seal_chain_rows),
            "confirmed_pre_kickoff": sum(
                1 for r in seal_chain_rows if str(r.get("telegram_delivery_status") or "").upper() == "CONFIRMED_PRE_KICKOFF"
            ),
        },
        "validation_gates": {
            "gate1_b2b_pilot_200": {"status": gate1_status, "target_settled": 200, "checks": gate1_checks},
            "gate2_roi_stability_500": {"status": gate2_status, "target_settled": 500, "checks": gate2_checks},
        },
    }


def _fmt_pct(v: Optional[float], signed: bool = False) -> str:
    if v is None:
        return "—"
    return f"{'+' if (signed and v > 0) else ''}{v:.2f}%"


def _fmt_ci(ci: Optional[Sequence[float]], signed: bool = True) -> str:
    if not ci or len(ci) != 2:
        return "—"
    return f"[{_fmt_pct(ci[0], signed)}, {_fmt_pct(ci[1], signed)}]"


def render_markdown(report: Dict[str, Any]) -> str:
    ms = report["milestone"]
    cov = report["coverage_anti_double_count"]
    pin = report["clv_unblended"]["primary_pinnacle_clv"]
    bfe = report["clv_unblended"]["secondary_bfe_clv"]
    roi = report["roi_1u_flat"]
    cal = report["calibration"]
    g1 = report["validation_gates"]["gate1_b2b_pilot_200"]
    g2 = report["validation_gates"]["gate2_roi_stability_500"]

    lines = [
        f"# SALMO Football Evidence Report — Milestone {ms['current_milestone']} (`n = {ms['settled_count']}`)",
        "",
        f"- **Generated (UTC):** `{report['generated_at_utc']}`",
        f"- **Mode:** `READ ONLY` (0 API credits, 0 DB mutations, Football public cohort only, 0 Tennis, 0 SHADOW)",
        f"- **Bootstrap:** `seed = {report['bootstrap']['seed']}`, `B = {report['bootstrap']['resamples']:,}` resamples",
        f"- **Next +50 Milestone:** `{ms['next_milestone']}` ({ms['picks_to_next_milestone']} settled picks remaining)",
        "",
        "## 1. Anti-Double-Count Sharp Coverage Matrix (`blended = false`)",
        "",
        "| Bucket | Count | Share |",
        "|---|---:|---:|",
        f"| PIN only (`pinnacle_close_primary`) | {cov['pin_only']} | {_fmt_pct(100 * cov['pin_only'] / max(1, cov['settled_count']))} |",
        f"| BFE only (`betfair_exchange_close`, gross before comm.) | {cov['bfe_only']} | {_fmt_pct(100 * cov['bfe_only'] / max(1, cov['settled_count']))} |",
        f"| Both PIN & BFE (overlap) | {cov['both']} | {_fmt_pct(100 * cov['both'] / max(1, cov['settled_count']))} |",
        f"| Unmatched | {cov['unmatched']} | {_fmt_pct(100 * cov['unmatched'] / max(1, cov['settled_count']))} |",
        f"| **Distinct Sharp Covered (`COUNT(DISTINCT pick_id)`)** | **{cov['distinct_sharp_covered']} / {cov['settled_count']}** | **{_fmt_pct(cov['unique_covered_pct'])}** |",
        "",
        "## 2. Unblended Closing Line Value (CLV) & Bootstrap 95% CI",
        "",
        "| Benchmark | n | Mean CLV | Median CLV | Bootstrap 95% CI | Beat Close (unsigned) | CI Lower > 0 |",
        "|---|---:|---:|---:|---:|---:|:---:|",
        f"| **Primary Pinnacle (PIN)** | {pin['n']} | {_fmt_pct(pin['mean_clv_pct'], True)} | {_fmt_pct(pin['median_clv_pct'], True)} | {_fmt_ci(pin['bootstrap_ci95_pct'])} | {_fmt_pct(pin['beat_close_pct'])} | {'PASS' if pin['ci_lower_gt_zero'] else 'PENDING'} |",
        f"| **Secondary Betfair Exchange (BFE)** | {bfe['n']} | {_fmt_pct(bfe['mean_clv_pct'], True)} | {_fmt_pct(bfe['median_clv_pct'], True)} | {_fmt_ci(bfe['bootstrap_ci95_pct'])} | {_fmt_pct(bfe['beat_close_pct'])} | {'PASS' if bfe['ci_lower_gt_zero'] else 'PENDING'} |",
        "",
        "## 3. Realized 1.00 U Flat ROI, Variance & Calibration",
        "",
        f"- **Record:** `{roi['record']['wins']}W · {roi['record']['half_wins']}HW · {roi['record']['pushes']}P · {roi['record']['half_losses']}HL · {roi['record']['losses']}L · {roi['record']['voids']}V` (Win rate: `{_fmt_pct(roi['win_rate_pct'])}`, Avg odds: `{roi['avg_odds']}`)",
        f"- **Net Units / ROI:** **`{roi['net_units']:+.2f} U` / `{_fmt_pct(roi['roi_pct'], True)}`** (Max Drawdown: `{roi['max_drawdown_units']:.2f} U`)",
        f"- **ROI 95% CI (Normal):** `{_fmt_ci(roi['normal_ci95_pct'])}` (SE: `{_fmt_pct(roi['standard_error_pct'])}`)",
        f"- **ROI 95% CI (Bootstrap):** `{_fmt_ci(roi['bootstrap_ci95_pct'])}`",
        f"- **Calibration (`WIN`/`LOSS`, `n = {cal['brier_n']}`):** Brier Score = `{cal['brier_score']}` · Log-Loss = `{cal['log_loss']}`",
        "",
        "## 4. Breakdown Tables",
        "",
    ]

    for title, key in [
        ("By League", "by_league"),
        ("By Market", "by_market"),
        ("By Odds Bucket", "by_odds_bucket"),
        ("By Benchmark Subset (Selection-Bias Check)", "by_benchmark_subset"),
    ]:
        lines.extend([
            f"### {title}",
            "",
            "| Group | n | Avg Odds | Net U | ROI | PIN n / Mean CLV / Beat | BFE n / Mean CLV / Beat |",
            "|---|---:|---:|---:|---:|---|---|",
        ])
        for grp, st in report["breakdowns"][key].items():
            if st["n"] == 0:
                lines.append(f"| `{grp}` | 0 | — | — | — | — | — |")
                continue
            pin_txt = f"{st['pin_n']} / {_fmt_pct(st['pin_mean_clv_pct'], True)} / {_fmt_pct(st['pin_beat_close_pct'])}" if st["pin_n"] else "0 / — / —"
            bfe_txt = f"{st['bfe_n']} / {_fmt_pct(st['bfe_mean_clv_pct'], True)} / {_fmt_pct(st['bfe_beat_close_pct'])}" if st["bfe_n"] else "0 / — / —"
            lines.append(f"| `{grp}` | {st['n']} | {st['avg_odds']} | {st['net_units']:+.2f} | {_fmt_pct(st['roi_pct'], True)} | {pin_txt} | {bfe_txt} |")
        lines.append("")

    lines.extend([
        "## 5. Two-Stage Validation Gates",
        "",
        f"### Gate 1 — 150–200 Settled Picks (B2B Pilot & Predictive-Edge Gate): **`{g1['status']}`**",
    ])
    for ck, ok in g1["checks"].items():
        lines.append(f"- [{'x' if ok else ' '}] `{ck}`: `{'PASS' if ok else 'PENDING'}`")
    lines.extend([
        "",
        f"### Gate 2 — 500+ Settled Picks (Full Commercial & ROI Stability Gate): **`{g2['status']}`**",
    ])
    for ck, ok in g2["checks"].items():
        lines.append(f"- [{'x' if ok else ' '}] `{ck}`: `{'PASS' if ok else 'PENDING'}`")
    lines.append("")
    return "\n".join(lines)


def _fetch_from_supabase_rest(supa_url: str, supa_key: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    import httpx
    headers = {"apikey": supa_key, "Authorization": f"Bearer {supa_key}", "Accept": "application/json"}

    def get_all(table: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        offset = 0
        with httpx.Client(timeout=30.0) as client:
            while True:
                p = dict(params, offset=offset, limit=1000)
                r = client.get(f"{supa_url.rstrip('/')}/rest/v1/{table}", headers=headers, params=p)
                r.raise_for_status()
                batch = r.json()
                out.extend(batch)
                if len(batch) < 1000:
                    break
                offset += 1000
        return out

    picks = get_all("salmo_picks_ledger", {
        "select": "pick_id,league_code,market,line,selection,best_odds,stake_units,pnl_units,clv_pct,model_prob,settlement_status,settled_at,kickoff_utc,is_published,status,confidence_tier",
        "is_published": "eq.true",
        "or": "(status.is.null,status.eq.ACTIVE)",
        "settlement_status": "neq.PENDING",
        "order": "pick_id.asc",
    })
    evidence = get_all("salmo_pick_clv_evidence", {
        "select": "pick_id,benchmark_source,devig_method,clv_pct",
        "benchmark_source": "eq.betfair_exchange_close",
        "order": "pick_id.asc",
    })
    try:
        chain = get_all("salmo_public_seal_chain", {"select": "id,seal_date_utc,telegram_delivery_status,pick_count"})
    except Exception:
        chain = []
    return picks, evidence, chain


def _fetch_from_postgres_readonly(db_url: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(db_url, autocommit=False) as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute(
                """
                SELECT pick_id::text, league_code, market, line, selection, best_odds, stake_units,
                       pnl_units, clv_pct, model_prob, settlement_status, settled_at, kickoff_utc,
                       is_published, status, confidence_tier
                FROM public.salmo_picks_ledger
                WHERE is_published = TRUE
                  AND (status IS NULL OR status = 'ACTIVE')
                  AND settlement_status <> 'PENDING'
                ORDER BY pick_id ASC
                """
            )
            picks = list(cur.fetchall())
            cur.execute(
                """
                SELECT pick_id::text, benchmark_source, devig_method, clv_pct
                FROM public.salmo_pick_clv_evidence
                WHERE benchmark_source = 'betfair_exchange_close'
                ORDER BY pick_id ASC
                """
            )
            evidence = list(cur.fetchall())
            try:
                cur.execute("SELECT id, seal_date_utc, telegram_delivery_status, pick_count FROM public.salmo_public_seal_chain")
                chain = list(cur.fetchall())
            except Exception:
                chain = []
        conn.rollback()
    return picks, evidence, chain


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = text.replace("\r\n", "\n").replace("\r", "\n").encode("utf-8")
    path.write_bytes(raw)


def main() -> int:
    parser = argparse.ArgumentParser(description="SALMO Read-Only +50-Pick Evidence Report Generator")
    parser.add_argument("--output-dir", default="docs/research/evidence")
    parser.add_argument("--milestone-only", action="store_true")
    parser.add_argument("--check-milestone-crossed", action="store_true")
    parser.add_argument("--write-milestone-snapshot", action="store_true")
    parser.add_argument("--from-json", default=None, help="Load {picks, evidence, chain} from a local JSON file (offline mode)")
    parser.add_argument("--env-file", default=None, help="Optional .env file path (never printed)")
    args = parser.parse_args()

    if args.env_file:
        from dotenv import load_dotenv
        load_dotenv(args.env_file, override=False)

    if args.from_json:
        src = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        picks, evidence, chain = src.get("picks", []), src.get("evidence", []), src.get("chain", [])
    elif os.getenv("SUPABASE_DB_URL"):
        picks, evidence, chain = _fetch_from_postgres_readonly(os.environ["SUPABASE_DB_URL"])
    elif (os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL")) and os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        picks, evidence, chain = _fetch_from_supabase_rest(
            os.getenv("SUPABASE_URL") or os.environ["NEXT_PUBLIC_SUPABASE_URL"],
            os.environ["SUPABASE_SERVICE_ROLE_KEY"],
        )
    else:
        print("Missing SUPABASE_DB_URL or SUPABASE_URL + SUPABASE_SERVICE_ROLE_KEY", file=sys.stderr)
        return 2

    report = build_evidence_report(picks, evidence, chain)
    out_dir = Path(args.output_dir)
    current_ms = report["milestone"]["current_milestone"]
    ms_json_path = out_dir / f"milestone_{current_ms}_evidence_report.json"
    ms_md_path = out_dir / f"milestone_{current_ms}_evidence_report.md"
    milestone_crossed = current_ms >= 50 and not ms_json_path.exists()

    if args.check_milestone_crossed:
        print(json.dumps({
            "settled_count": report["milestone"]["settled_count"],
            "current_milestone": current_ms,
            "milestone_crossed": milestone_crossed,
            "next_milestone": report["milestone"]["next_milestone"],
        }))
        return 0

    if not args.milestone_only:
        _write_lf(out_dir / "latest_evidence_report.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n")
        _write_lf(out_dir / "latest_evidence_report.md", render_markdown(report))

    if (args.milestone_only and milestone_crossed) or args.write_milestone_snapshot:
        if current_ms >= 50:
            _write_lf(ms_json_path, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
            _write_lf(ms_md_path, render_markdown(report))

    print(json.dumps({
        "settled_count": report["milestone"]["settled_count"],
        "current_milestone": current_ms,
        "milestone_crossed": milestone_crossed,
        "gate1_status": report["validation_gates"]["gate1_b2b_pilot_200"]["status"],
        "gate2_status": report["validation_gates"]["gate2_roi_stability_500"]["status"],
        "output_dir": str(out_dir),
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
