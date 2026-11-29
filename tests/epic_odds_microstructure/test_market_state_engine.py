"""Unit tests for Continuous Market State Engine (Power Method, Shin's Method, Latent Goal Mapping).
"""

import pytest
import numpy as np
from scripts.research.odds_microstructure.market_state_engine import (
    devig_power_2way,
    devig_shin_3way,
    invert_ah_to_latent_mu,
    invert_ou_to_latent_sigma,
    calculate_skellam_ah_win_prob
)


def test_power_method_conservation():
    """Verify Power Method de-vigging sums strictly to 1.0."""
    test_cases = [
        (1.95, 1.95),
        (1.80, 2.10),
        (1.50, 2.70),
        (1.25, 4.20),
        (2.05, 1.85)
    ]
    for o1, o2 in test_cases:
        p1, p2, k = devig_power_2way(o1, o2)
        assert abs(p1 + p2 - 1.0) < 1e-12, f"Failed conservation for ({o1}, {o2}): {p1 + p2}"
        assert 0 < p1 < 1.0
        assert 0 < p2 < 1.0
        assert k > 0.5


def test_shin_method_conservation_and_z():
    """Verify Shin's Method de-vigging sums strictly to 1.0 and z >= 0."""
    test_cases = [
        (2.10, 3.40, 3.60),
        (1.50, 4.20, 6.50),
        (2.80, 3.20, 2.65),
        (1.15, 8.50, 19.0)
    ]
    for o1, ox, o2 in test_cases:
        p1, px, p2, z = devig_shin_3way(o1, ox, o2)
        assert abs(p1 + px + p2 - 1.0) < 1e-12, f"Failed conservation for ({o1}, {ox}, {o2}): {p1 + px + p2}"
        assert z >= 0.0, f"Insider parameter z must be non-negative, got {z}"
        assert 0 < p1 < 1.0
        assert 0 < px < 1.0
        assert 0 < p2 < 1.0


def test_latent_mu_monotonicity_across_line_jumps():
    """Verify continuous mu_sup is monotonic across AH line jumps.

    Example: Line shifts from -0.5 @ 1.82 to -0.75 @ 2.04.
    Even though the discrete handicap jumped from -0.5 to -0.75 and the price jumped from 1.82 to 2.04,
    both states correspond to very close, smooth continuous superiority values.
    Furthermore, as team strength increases, mu_sup increases strictly monotonically.
    """
    sigma_tot = 2.70

    # Test monotonic response to higher win probabilities on same line
    mu_low = invert_ah_to_latent_mu(-0.5, 0.45, sigma_tot)
    mu_mid = invert_ah_to_latent_mu(-0.5, 0.50, sigma_tot)
    mu_high = invert_ah_to_latent_mu(-0.5, 0.55, sigma_tot)
    assert mu_low < mu_mid < mu_high, f"mu_sup not monotonic: {mu_low}, {mu_mid}, {mu_high}"

    # Test line jump: -0.5 @ 1.82 vs -0.75 @ 2.04
    # State 1: -0.5 line with home de-vigged prob ~0.535 (from 1.82 vs 2.10)
    p1_s1, _, _ = devig_power_2way(1.82, 2.10)
    mu_state1 = invert_ah_to_latent_mu(-0.5, p1_s1, sigma_tot)

    # State 2: Market moves to -0.75 with home de-vigged prob ~0.475 (from 2.04 vs 1.88)
    p1_s2, _, _ = devig_power_2way(2.04, 1.88)
    mu_state2 = invert_ah_to_latent_mu(-0.75, p1_s2, sigma_tot)

    # In terms of goal superiority, moving from -0.5 (favorable price) to -0.75 (even price)
    # reflects an increase in home team implied superiority!
    assert mu_state2 >= mu_state1, f"Expected mu_state2 >= mu_state1, got {mu_state2} vs {mu_state1}"
    # Ensure smooth progression (within reasonable delta, not huge jump)
    assert abs(mu_state2 - mu_state1) < 0.5


def test_latent_sigma_inversion_monotonicity():
    """Verify total goals sigma_tot increases monotonically with higher over probability."""
    sig_low = invert_ou_to_latent_sigma(2.5, 0.40)
    sig_mid = invert_ou_to_latent_sigma(2.5, 0.50)
    sig_high = invert_ou_to_latent_sigma(2.5, 0.60)
    assert sig_low < sig_mid < sig_high, f"sigma_tot not monotonic: {sig_low}, {sig_mid}, {sig_high}"
