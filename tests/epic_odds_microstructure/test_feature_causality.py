"""Unit & integration test for Microstructure Feature Engine and strict causality invariance.
"""

import pytest
import numpy as np
from datetime import datetime
from scripts.research.odds_microstructure.feature_engine import (
    MicrostructureFeatureEngine,
    parse_iso
)


def test_feature_extraction_and_causality():
    engine = MicrostructureFeatureEngine()

    fixture_id = "id1000001761300977"
    kickoff_iso = "2026-02-01T14:00:00.000Z"

    # Bucket 1: 24h before kickoff -> 2026-01-31T14:00:00Z
    t_decision_iso = "2026-01-31T14:00:00.000Z"
    t_open_iso = "2026-01-28T00:00:00.000Z"

    res = engine.extract_microstructure_features(
        fixture_id=fixture_id,
        kickoff_iso=kickoff_iso,
        t_decision_iso=t_decision_iso,
        t_open_iso=t_open_iso
    )

    assert res is not None
    features = res["features"]
    max_ts = parse_iso(res["max_feature_ts"])
    dec_dt = parse_iso(t_decision_iso)
    ko_dt = parse_iso(kickoff_iso)

    # Invariant 1: Causality
    assert max_ts <= dec_dt < ko_dt, f"Causality breach: max_ts {max_ts} > dec_dt {dec_dt}"

    # Invariant 2: Feature Group Keys Present
    expected_keys = [
        "feat_A_delta_mu_sup",
        "feat_A_delta_sigma_tot",
        "feat_A_velocity_mu",
        "feat_B_div_mu_pin_sing",
        "feat_B_div_sigma_pin_sing",
        "feat_C_tension_1x2_ah",
        "feat_D_sigma_cross_book_mu",
        "feat_D_shin_z",
        "feat_D_delta_shin_z"
    ]
    for k in expected_keys:
        assert k in features, f"Missing feature {k}"
        assert isinstance(features[k], float)
        assert not np.isnan(features[k]), f"NaN in feature {k}"


def test_causality_rejection_on_post_kickoff():
    engine = MicrostructureFeatureEngine()
    fixture_id = "id1000001761300977"
    kickoff_iso = "2026-02-01T14:00:00.000Z"
    t_post_kickoff = "2026-02-01T14:30:00.000Z"

    with pytest.raises(ValueError, match="Causality violation"):
        engine.extract_state_at_timestamp(
            fixture_id=fixture_id,
            kickoff_iso=kickoff_iso,
            t_decision_iso=t_post_kickoff,
            bookmaker="pinnacle"
        )
