"""
Test Suite: Pipeline Integration & Governance Enforcement (EPIC 74B Phase 2)
Verifies:
1. Integration of ah_settlement_engine, net_clv_engine, and multiple_testing_engine into pipelines.
2. Complete elimination of legacy bypasses (no reference_settle_ah, no un-halted Holm loops).
3. Pre-flight gate fail-closed behavior on missing manifest, hash mismatch, and underpowered runs.
4. Universal enforcement of handicap bounds |line| <= 3.00.
5. Net-CLV single cost deduction and DPR diagnostic separation.
"""

import os
import sys
import json
import pytest
from pathlib import Path
import numpy as np
import pandas as pd

from scripts.research.epic74b.ah_settlement_engine import (
    get_ah_return,
    validate_ah_line,
    MAX_AH_LINE
)
from scripts.research.epic74b.multiple_testing_engine import (
    compute_holm_step_down
)
from scripts.research.epic74b.net_clv_engine import (
    compute_net_clv_single,
    GOAL_DIFF_MIN,
    GOAL_DIFF_MAX
)
from scripts.research.epic74b.run_stage0_preflight_gate import (
    execute_stage0_preflight
)


def test_01_walk_forward_pipeline_imports_and_engine_wiring():
    """Verify scripts/research/run_market_anchored_walk_forward.py uses new engines and no legacy bypass."""
    script_path = Path("scripts/research/run_market_anchored_walk_forward.py")
    assert script_path.exists()
    content = script_path.read_text(encoding="utf-8")
    
    # Must import from epic74b ah_settlement_engine
    assert "from scripts.research.epic74b.ah_settlement_engine import" in content
    assert "get_ah_return" in content
    assert "MAX_AH_LINE" in content
    
    # Must NOT import legacy reference_settle_ah
    assert "reference_settle_ah" not in content
    
    # Must enforce MAX_AH_LINE bounds
    assert "abs(ol) <= MAX_AH_LINE" in content
    
    # Must compute Net-CLV and DPR separately per PREREG v1.1.1
    assert "net_clv_arr" in content
    assert "dpr_arr" in content


def test_02_epic73_pipeline_uses_get_ah_return_and_holm_engine():
    """Verify scripts/research/epic73/run_epic73_pipeline.py uses get_ah_return and multiple_testing_engine."""
    script_path = Path("scripts/research/epic73/run_epic73_pipeline.py")
    assert script_path.exists()
    content = script_path.read_text(encoding="utf-8")
    
    # Must import get_ah_return and compute_holm_step_down
    assert "from scripts.research.epic74b.ah_settlement_engine import" in content
    assert "from scripts.research.epic74b.multiple_testing_engine import" in content
    assert "compute_holm_step_down" in content
    
    # Must call compute_holm_step_down in Phase G
    assert "compute_holm_step_down(hypo_family" in content


def test_03_epic72_pipeline_uses_holm_step_down_engine():
    """Verify scripts/research/epic72/run_phase_f_statistical_validation.py uses multiple_testing_engine."""
    script_path = Path("scripts/research/epic72/run_phase_f_statistical_validation.py")
    assert script_path.exists()
    content = script_path.read_text(encoding="utf-8")
    
    assert "from scripts.research.epic74b.multiple_testing_engine import" in content
    assert "compute_holm_step_down" in content
    assert "compute_holm_step_down(hypotheses" in content


def test_04_preflight_gate_fails_closed_on_missing_manifest(tmp_path):
    """Verify pre-flight gate returns failure when manifest does not exist."""
    res = execute_stage0_preflight(
        manifest_path=str(tmp_path / "nonexistent_manifest.json"),
        dataset_path="canonical_research_v1.parquet",
        reports_dir=str(tmp_path / "reports")
    )
    assert res["gate_passed"] is False
    assert res["overall_status"] == "FAILED"
    assert any("Manifest file not found" in v for v in res["violations"])


def test_05_preflight_gate_fails_closed_on_hash_mismatch(tmp_path):
    """Verify pre-flight gate detects and halts on dataset checksum mismatch."""
    dummy_manifest = tmp_path / "corrupt_manifest.json"
    dummy_manifest.write_text(json.dumps({
        "total_fixtures": 17352,
        "checksums": {"canonical_research_v1.parquet": "0000000000000000000000000000000000000000000000000000000000000000"}
    }), encoding="utf-8")
    
    res = execute_stage0_preflight(
        manifest_path=str(dummy_manifest),
        dataset_path="canonical_research_v1.parquet",
        reports_dir=str(tmp_path / "reports")
    )
    assert res["gate_passed"] is False
    assert res["overall_status"] == "FAILED"
    assert any("SHA-256 hash mismatch" in v for v in res["violations"])


def test_06_preflight_gate_halts_on_underpowered_confirmatory_study(tmp_path):
    """STAT-01: Verify pre-flight gate halts execution when confirmatory hypotheses are underpowered."""
    # Under standard empirical SEs, power < 80%
    res = execute_stage0_preflight(
        manifest_path="canonical_research_v1_manifest.json",
        dataset_path="canonical_research_v1.parquet",
        reports_dir=str(tmp_path / "reports"),
        allow_underpowered=False
    )
    assert res["gate_passed"] is False
    assert res["overall_status"] == "FAILED"
    assert "gate_4_power_simulation" in res["gates"]
    assert res["gates"]["gate_4_power_simulation"]["pass"] is False
    assert any("UNDERPOWERED" in v for v in res["violations"])
    assert (tmp_path / "reports" / "STAGE0_PREFLIGHT_GATE_REPORT.json").exists()


def test_07_preflight_gate_passes_when_adequately_powered(tmp_path):
    """Verify pre-flight gate passes when all criteria and power >= 80% are satisfied."""
    tiny_se = {f"H{i}": 0.0001 for i in range(1, 9)}
    res = execute_stage0_preflight(
        manifest_path="canonical_research_v1_manifest.json",
        dataset_path="canonical_research_v1.parquet",
        reports_dir=str(tmp_path / "reports"),
        allow_underpowered=False,
        custom_cluster_se=tiny_se
    )
    assert res["gate_passed"] is True
    assert res["overall_status"] == "PASSED"
    assert len(res["violations"]) == 0
    assert res["gates"]["gate_1_provenance"]["pass"] is True
    assert res["gates"]["gate_2_handicap_bounds"]["pass"] is True
    assert res["gates"]["gate_3_leakage_battery"]["pass"] is True
    assert res["gates"]["gate_4_power_simulation"]["pass"] is True


def test_08_universe_bounds_rejection_at_all_entry_points():
    """DEF-05: Verify lines > 3.00 are rejected across validation and settlement functions."""
    with pytest.raises(ValueError, match="exceeds pre-registered bounds"):
        validate_ah_line(3.25)
        
    with pytest.raises(ValueError, match="exceeds pre-registered bounds"):
        validate_ah_line(-3.50)
        
    with pytest.raises(ValueError, match="exceeds pre-registered bounds"):
        get_ah_return(D=1, line=3.25, side="HOME", odds=1.95, enforce_bounds=True)


def test_09_net_clv_single_deduction_and_dpr_separation():
    """Verify Net-CLV deducts costs exactly once and separates DPR diagnostic."""
    p_close = np.full(13, 1.0 / 13.0)
    line = 0.5
    side = "HOME"
    odds = 2.00
    
    res = compute_net_clv_single(
        p_close=p_close,
        line_taken=line,
        side=side,
        odds_taken=odds,
        c_trans=0.015,
        c_slip=0.005
    )
    
    # Net-CLV must equal ev_close - 0.015 - 0.005
    expected_net = res["expected_return_close"] - 0.020
    assert abs(res["net_clv"] - expected_net) < 1e-6
    
    # DPR must be distinct from Net-CLV
    assert "dpr" in res
    assert res["dpr"] != res["net_clv"]
