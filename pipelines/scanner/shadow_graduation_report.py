"""
SALMO Phase 9H — Read-Only SHADOW League Graduation & Auto-Prune Report CLI.

- Strictly read-only: zero HTTP/provider imports, zero API credits, zero DB writes.
- Evaluates every SHADOW cohort (`status = 'SHADOW'` AND `is_published = false`)
  against the Phase 9H Section 5.3 graduation & auto-prune gates:
    * PILOT_WATCHLIST graduation: n >= 60 settled, CLV coverage >= 85%,
      Mean CLV > +1.50% (1,000x weekly block-bootstrap 95% CI lower > 0%),
      Flat 1U ROI > 0%.
    * Early auto-prune kill switch: n >= 40 settled AND
      (Mean CLV < -0.50% OR 95% CI upper < 0%).
    * Full-window demotion: n >= 80 settled AND
      (Mean CLV < +0.50% OR (Mean CLV < +1.00% AND Flat 1U ROI < -5.0%)).
- Never authorizes automatic promotion (`auto_promote_authorized` is always False).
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
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from pipelines.archive.db import get_connection
from pipelines.scanner.league_registry import ALL_SHADOW_LEAGUES

MIN_SETTLED_GRADUATION = 60
MIN_CLV_COVERAGE_PCT = 85.0
MIN_MEAN_CLV_GRADUATION_PCT = 1.50
MIN_FLAT_ROI_GRADUATION_PCT = 0.0
AUTO_PRUNE_EARLY_MIN_SETTLED = 40
AUTO_PRUNE_EARLY_MAX_CLV_PCT = -0.50
AUTO_PRUNE_FULL_MIN_SETTLED = 80
BOOTSTRAP_SEED = 982027
BOOTSTRAP_RESAMPLES = 1000


def _parse_iso_week(value: Any) -> Optional[Tuple[int, int]]:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    else:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    iso = dt.astimezone(timezone.utc).isocalendar()
    return int(iso.year), int(iso.week)


def _is_finite(value: Any) -> bool:
    if value is None or isinstance(value, bool) or value == "":
        return False
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    n = len(sorted_vals)
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def weekly_block_bootstrap_ci95(
    week_values: Mapping[Tuple[int, int], Sequence[float]],
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> Optional[Tuple[float, float]]:
    """Compute 1,000x weekly block-bootstrap 95% CI weighted by picks per ISO week."""
    blocks = [(sum(vals), len(vals)) for vals in week_values.values() if vals]
    if len(blocks) < 2:
        return None
    rng = random.Random(seed)
    n_blocks = len(blocks)
    draws: List[float] = []
    for _ in range(resamples):
        total = 0.0
        count = 0
        for _ in range(n_blocks):
            s, c = blocks[rng.randrange(n_blocks)]
            total += s
            count += c
        if count > 0:
            draws.append(total / count)
    if not draws:
        return None
    draws.sort()
    return round(_percentile(draws, 0.025), 4), round(_percentile(draws, 0.975), 4)


def evaluate_shadow_cohort(
    rows: Sequence[Mapping[str, Any]],
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> Dict[str, Any]:
    """Evaluate a single SHADOW league (or league x market) cohort against Phase 9H gates."""
    pending = [r for r in rows if r.get("settlement_status") == "PENDING"]
    voids = [r for r in rows if r.get("settlement_status") == "VOID"]
    settled = [
        r for r in rows
        if r.get("settlement_status") not in ("PENDING", "VOID", None, "")
    ]

    n_settled = len(settled)
    weeks_settled = {w for r in settled if (w := _parse_iso_week(r.get("kickoff_utc"))) is not None}

    clv_vals: List[float] = []
    clv_by_week: Dict[Tuple[int, int], List[float]] = defaultdict(list)
    for r in settled:
        if _is_finite(r.get("clv_pct")):
            val = float(r["clv_pct"])
            clv_vals.append(val)
            wk = _parse_iso_week(r.get("kickoff_utc"))
            if wk is not None:
                clv_by_week[wk].append(val)

    n_with_clv = len(clv_vals)
    clv_coverage_pct = round(100.0 * n_with_clv / n_settled, 2) if n_settled > 0 else None
    mean_clv_pct = round(statistics.fmean(clv_vals), 4) if clv_vals else None
    clv_ci95 = weekly_block_bootstrap_ci95(clv_by_week, seed=seed, resamples=resamples)

    pnl_vals = [float(r["pnl_units"]) for r in settled if _is_finite(r.get("pnl_units"))]
    flat_1u_pnl_units = round(sum(pnl_vals), 4) if pnl_vals else None
    flat_1u_roi_pct = round(100.0 * sum(pnl_vals) / n_settled, 4) if (n_settled > 0 and pnl_vals) else None

    gates = {
        "min_settled_60": n_settled >= MIN_SETTLED_GRADUATION,
        "min_clv_coverage_85": clv_coverage_pct is not None and clv_coverage_pct >= MIN_CLV_COVERAGE_PCT,
        "mean_clv_gt_1_50": mean_clv_pct is not None and mean_clv_pct > MIN_MEAN_CLV_GRADUATION_PCT,
        "clv_ci95_lower_gt_0": clv_ci95 is not None and clv_ci95[0] > 0.0,
        "flat_1u_roi_gt_0": flat_1u_roi_pct is not None and flat_1u_roi_pct > MIN_FLAT_ROI_GRADUATION_PCT,
    }

    if (
        n_settled >= AUTO_PRUNE_EARLY_MIN_SETTLED
        and mean_clv_pct is not None
        and (mean_clv_pct < AUTO_PRUNE_EARLY_MAX_CLV_PCT or (clv_ci95 is not None and clv_ci95[1] < 0.0))
    ):
        status = "AUTO_PRUNE_RECOMMENDED"
    elif (
        n_settled >= AUTO_PRUNE_FULL_MIN_SETTLED
        and mean_clv_pct is not None
        and (
            mean_clv_pct < 0.50
            or (mean_clv_pct < 1.00 and flat_1u_roi_pct is not None and flat_1u_roi_pct < -5.0)
        )
    ):
        status = "DEMOTE_TO_DISABLED"
    elif all(gates.values()):
        status = "GRADUATION_ELIGIBLE_PILOT_WATCHLIST"
    elif n_settled >= MIN_SETTLED_GRADUATION:
        status = "HOLD_MONITORING"
    else:
        status = "BUILDING_SAMPLE"

    return {
        "n_settled": n_settled,
        "n_pending": len(pending),
        "n_void": len(voids),
        "distinct_matchweeks": len(weeks_settled),
        "n_with_clv": n_with_clv,
        "clv_coverage_pct": clv_coverage_pct,
        "mean_clv_pct": mean_clv_pct,
        "clv_ci95_pct": list(clv_ci95) if clv_ci95 is not None else None,
        "flat_1u_pnl_units": flat_1u_pnl_units,
        "flat_1u_roi_pct": flat_1u_roi_pct,
        "gates": gates,
        "status": status,
        "auto_promote_authorized": False,
    }


def build_shadow_graduation_report(
    rows: Sequence[Mapping[str, Any]],
    *,
    seed: int = BOOTSTRAP_SEED,
    resamples: int = BOOTSTRAP_RESAMPLES,
) -> Dict[str, Any]:
    """Build full Phase 9H read-only graduation report isolated strictly to SHADOW rows."""
    shadow_rows = [
        r for r in rows
        if r.get("status") == "SHADOW" and r.get("is_published") is False
    ]

    by_league: Dict[str, List[Mapping[str, Any]]] = defaultdict(list)
    by_league_market: Dict[Tuple[str, str], List[Mapping[str, Any]]] = defaultdict(list)
    for r in shadow_rows:
        code = str(r.get("league_code") or "").upper()
        mkt = str(r.get("market") or "").upper()
        if code:
            by_league[code].append(r)
            if mkt:
                by_league_market[(code, mkt)].append(r)

    all_league_codes = sorted(set(ALL_SHADOW_LEAGUES) | set(by_league.keys()))
    league_summary = {
        code: evaluate_shadow_cohort(by_league.get(code, ()), seed=seed, resamples=resamples)
        for code in all_league_codes
    }
    market_summary = {
        f"{code}/{mkt}": evaluate_shadow_cohort(group, seed=seed, resamples=resamples)
        for (code, mkt), group in sorted(by_league_market.items())
    }

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "read_only": True,
        "paid_api_calls": 0,
        "auto_promote_authorized": False,
        "thresholds": {
            "min_settled_graduation": MIN_SETTLED_GRADUATION,
            "min_clv_coverage_pct": MIN_CLV_COVERAGE_PCT,
            "min_mean_clv_graduation_pct": MIN_MEAN_CLV_GRADUATION_PCT,
            "min_clv_ci95_lower_pct": 0.0,
            "min_flat_1u_roi_pct": MIN_FLAT_ROI_GRADUATION_PCT,
            "auto_prune_early_min_settled": AUTO_PRUNE_EARLY_MIN_SETTLED,
            "auto_prune_early_max_clv_pct": AUTO_PRUNE_EARLY_MAX_CLV_PCT,
            "bootstrap_resamples": resamples,
            "bootstrap_seed": seed,
        },
        "total_shadow_rows": len(shadow_rows),
        "by_league": league_summary,
        "by_league_market": market_summary,
    }


def fetch_shadow_rows_readonly(conn) -> List[Dict[str, Any]]:
    conn.execute("SET TRANSACTION READ ONLY")
    cols = (
        "league_code", "market", "status", "is_published",
        "settlement_status", "kickoff_utc", "clv_pct", "pnl_units",
    )
    rows = conn.execute(
        f"""
        SELECT {', '.join(cols)}
        FROM public.salmo_picks_ledger
        WHERE status = 'SHADOW' AND is_published = FALSE
        ORDER BY kickoff_utc ASC, pick_id ASC
        """
    ).fetchall()
    return [dict(zip(cols, r)) for r in rows]


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-json", type=Path, default=None, help="Evaluate local JSON array of SHADOW rows offline")
    parser.add_argument("--resamples", type=int, default=BOOTSTRAP_RESAMPLES)
    args = parser.parse_args(argv)

    if args.from_json is not None:
        raw = json.loads(args.from_json.read_text(encoding="utf-8"))
        rows = raw.get("rows", raw) if isinstance(raw, dict) else raw
    else:
        db_url = os.getenv("SUPABASE_DB_URL", "").strip()
        if not db_url:
            print("SUPABASE_DB_URL is not configured (use --from-json for offline mode).", file=sys.stderr)
            return 2
        with get_connection(db_url) as conn:
            rows = fetch_shadow_rows_readonly(conn)
            conn.rollback()

    report = build_shadow_graduation_report(rows, resamples=max(100, args.resamples))
    print(json.dumps(report, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
