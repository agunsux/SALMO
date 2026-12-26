"""Unit tests for the read-only +50-pick SALMO Evidence Report generator."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipelines.scanner.generate_evidence_report import (  # noqa: E402
    build_evidence_report,
    filter_public_settled_football,
    render_markdown,
)


def _pick(
    pid: str,
    *,
    league: str = "E0",
    market: str = "ML",
    odds: float = 2.5,
    status: str = "WIN",
    pnl: float = 1.5,
    clv_pct=3.2,
    model_prob=0.45,
    published: bool = True,
    lifecycle="ACTIVE",
    tier: str = "HIGH_CONFIDENCE",
):
    return {
        "pick_id": pid,
        "league_code": league,
        "market": market,
        "line": None,
        "selection": "HOME",
        "best_odds": odds,
        "stake_units": 1.0,
        "pnl_units": pnl,
        "clv_pct": clv_pct,
        "model_prob": model_prob,
        "settlement_status": status,
        "settled_at": "2026-12-20T18:00:00+00:00",
        "kickoff_utc": "2026-12-20T15:00:00+00:00",
        "is_published": published,
        "status": lifecycle,
        "confidence_tier": tier,
    }


def test_filter_excludes_shadow_pending_and_unpublished():
    picks = [
        _pick("ok-1", league="E0"),
        _pick("shadow-sc0", league="SC0"),
        _pick("shadow-g1", league="G1"),
        _pick("pending", status="PENDING"),
        _pick("unpub", published=False),
        _pick("shadow-tier", tier="SHADOW"),
        _pick("legacy-ok", league="E1", lifecycle=None),
    ]
    kept = filter_public_settled_football(picks)
    assert [p["pick_id"] for p in kept] == ["ok-1", "legacy-ok"]


def test_anti_double_count_and_bootstrap_determinism():
    picks = [
        _pick("pin1", clv_pct=4.0),
        _pick("both1", clv_pct=2.0),
        _pick("bfe1", clv_pct=None),
        _pick("miss1", clv_pct=None, status="LOSS", pnl=-1.0),
    ]
    evidence = [
        {"pick_id": "both1", "benchmark_source": "betfair_exchange_close", "clv_pct": 5.0},
        {"pick_id": "bfe1", "benchmark_source": "betfair_exchange_close", "clv_pct": 3.0},
        {"pick_id": "bfe1", "benchmark_source": "betfair_exchange_close", "clv_pct": 99.0},  # duplicate ignored
        {"pick_id": "outside", "benchmark_source": "betfair_exchange_close", "clv_pct": 88.0},
    ]
    r1 = build_evidence_report(picks, evidence, generated_at_utc="2026-12-26T00:00:00Z", seed=42, resamples=500)
    r2 = build_evidence_report(picks, evidence, generated_at_utc="2026-12-26T00:00:00Z", seed=42, resamples=500)
    assert r1 == r2

    cov = r1["coverage_anti_double_count"]
    assert cov["pin_only"] == 1
    assert cov["bfe_only"] == 1
    assert cov["both"] == 1
    assert cov["unmatched"] == 1
    assert cov["distinct_sharp_covered"] == 3
    assert cov["unique_covered_pct"] == 75.0
    assert cov["double_count_delta"] == 0
    assert cov["blended"] is False

    md = render_markdown(r1)
    assert "Beat close" in md or "Beat Close" in md
    assert "+68" not in md


def test_milestones_and_two_stage_gates():
    picks_200 = [
        _pick(f"p{i}", clv_pct=3.5 if i % 2 == 0 else None, status="WIN" if i % 2 == 0 else "LOSS", pnl=1.5 if i % 2 == 0 else -1.0)
        for i in range(200)
    ]
    evidence_200 = [
        {"pick_id": f"p{i}", "benchmark_source": "betfair_exchange_close", "clv_pct": 3.2}
        for i in range(1, 200, 2)
    ]
    rep = build_evidence_report(picks_200, evidence_200, resamples=400)
    assert rep["milestone"]["settled_count"] == 200
    assert rep["milestone"]["current_milestone"] == 200
    assert rep["milestone"]["next_milestone"] == 250
    assert rep["validation_gates"]["gate1_b2b_pilot_200"]["status"] == "PASS"
    assert rep["validation_gates"]["gate2_roi_stability_500"]["status"] == "PENDING"

    picks_500 = [
        _pick(f"q{i}", clv_pct=3.0 if i % 2 == 0 else None, status="WIN" if i % 2 == 0 else "LOSS", pnl=1.2 if i % 2 == 0 else -1.0)
        for i in range(500)
    ]
    evidence_500 = [
        {"pick_id": f"q{i}", "benchmark_source": "betfair_exchange_close", "clv_pct": 2.9}
        for i in range(1, 500, 2)
    ]
    rep500 = build_evidence_report(picks_500, evidence_500, resamples=300)
    assert rep500["milestone"]["current_milestone"] == 500
    assert rep500["validation_gates"]["gate2_roi_stability_500"]["status"] == "PASS"
