"""SALMO Research — Continuous Market State & De-Vigging Engine.

Mathematical Preprocessing:
1. Exact Power Method De-Vigging for 2-way markets (AH, OU) with conservation sum = 1.0.
2. Exact Shin's Method for 3-way markets (1X2) extracting fair probabilities and insider parameter z(t).
3. Continuous Latent Goal Mapping (Line-Jump Normalization):
   Inverts (AH_line, p_home_novig) into continuous implied goal superiority mu_sup(t) = lambda_H - lambda_A
   and (OU_line, p_over_novig) into continuous implied total Sigma_tot(t) = lambda_H + lambda_A.
"""

import numpy as np
from scipy.optimize import brentq
from scipy.stats import poisson, skellam


# ----------------------------------------------------------------------
# 1. Exact De-Vigging Engines
# ----------------------------------------------------------------------

def devig_power_2way(o1: float, o2: float) -> tuple[float, float, float]:
    """Exact Power Method de-vigging for 2-way markets.

    Solves: (1/o1)^k + (1/o2)^k = 1.0
    Fair probabilities: p_i = (1/o_i)^k
    Returns: (p1, p2, k)
    """
    if o1 <= 1.0 or o2 <= 1.0:
        raise ValueError(f"Odds must be > 1.0, got ({o1}, {o2})")

    inv1 = 1.0 / o1
    inv2 = 1.0 / o2

    # If margin is 0, k=1.0
    if abs((inv1 + inv2) - 1.0) < 1e-12:
        return inv1, inv2, 1.0

    def objective(k):
        return (inv1 ** k) + (inv2 ** k) - 1.0

    # Bracket search: usually k in [0.5, 3.0]
    k_star = brentq(objective, 0.01, 10.0, xtol=1e-12)
    p1 = inv1 ** k_star
    p2 = inv2 ** k_star

    # Conservation normalization for floating-point guarantee
    p_sum = p1 + p2
    p1 /= p_sum
    p2 /= p_sum

    return float(p1), float(p2), float(k_star)


def devig_shin_3way(o1: float, ox: float, o2: float) -> tuple[float, float, float, float]:
    """Exact Shin's Method de-vigging for 3-way markets (1X2).

    Extracts fair probabilities (p1, px, p2) AND insider parameter z(t).
    Solves sum(p_i(z)) = 1.0 where
    p_i(z) = [sqrt(z^2 + 4(1-z)*pi_i / beta) - z] / [2(1-z)]
    pi_i = 1/O_i, beta = sum(pi_i)
    Returns: (p1, px, p2, z)
    """
    if o1 <= 1.0 or ox <= 1.0 or o2 <= 1.0:
        raise ValueError(f"Odds must be > 1.0, got ({o1}, {ox}, {o2})")

    pi = np.array([1.0 / o1, 1.0 / ox, 1.0 / o2], dtype=np.float64)
    beta = np.sum(pi)

    if abs(beta - 1.0) < 1e-12:
        return float(pi[0]), float(pi[1]), float(pi[2]), 0.0

    def p_shin(z_val):
        if abs(z_val) < 1e-14:
            return pi / beta
        num = np.sqrt(z_val**2 + 4.0 * (1.0 - z_val) * (pi / beta)) - z_val
        den = 2.0 * (1.0 - z_val)
        return num / den

    def objective(z_val):
        return np.sum(p_shin(z_val)) - 1.0

    # Search for z in [0.0, 0.49]
    try:
        z_star = brentq(objective, 0.0, 0.49, xtol=1e-12)
    except ValueError:
        # Fallback to proportional if unbracketed
        p_prop = pi / beta
        return float(p_prop[0]), float(p_prop[1]), float(p_prop[2]), 0.0

    probs = p_shin(z_star)
    p_sum = np.sum(probs)
    probs /= p_sum

    return float(probs[0]), float(probs[1]), float(probs[2]), float(z_star)


# ----------------------------------------------------------------------
# 2. Continuous Latent Goal Mapping (Line-Jump Normalization)
# ----------------------------------------------------------------------

def calculate_skellam_ah_win_prob(mu_sup: float, sigma_tot: float, ah_line: float) -> float:
    """Calculates home win/payoff probability for Asian Handicap line under Skellam distribution.

    lambda_H = (sigma_tot + mu_sup) / 2
    lambda_A = (sigma_tot - mu_sup) / 2
    D = G_H - G_A ~ Skellam(lambda_H, lambda_A)
    """
    lam_h = max(0.01, (sigma_tot + mu_sup) / 2.0)
    lam_a = max(0.01, (sigma_tot - mu_sup) / 2.0)

    # Goal difference range [-10, 10]
    k_vals = np.arange(-10, 11)
    pmf = skellam.pmf(k_vals, lam_h, lam_a)
    pmf /= np.sum(pmf)

    # Line evaluation
    # Quarter line split
    rem = ah_line % 0.5
    if abs(rem - 0.25) < 1e-6 or abs(rem + 0.25) < 1e-6:
        # Split into two adjacent half/whole lines
        line_low = ah_line - 0.25
        line_high = ah_line + 0.25
        p_low = _evaluate_single_line_win_prob(k_vals, pmf, line_low)
        p_high = _evaluate_single_line_win_prob(k_vals, pmf, line_high)
        return 0.5 * (p_low + p_high)
    else:
        return _evaluate_single_line_win_prob(k_vals, pmf, ah_line)


def _evaluate_single_line_win_prob(k_vals: np.ndarray, pmf: np.ndarray, line: float) -> float:
    """Evaluates win probability on whole or half handicap line.

    If line is integer: push at D + line == 0 (payoff = 0.5 in probability space)
    If line is half integer: no push possible, D + line > 0 wins
    """
    effective_diff = k_vals + line
    win_mask = effective_diff > 0
    push_mask = np.isclose(effective_diff, 0.0)

    # In de-vigged 2-way market, push returns stake (p_home = P(win) / (P(win) + P(lose)))
    # or in binary terms: P(win) + 0.5 * P(push)
    p_win = np.sum(pmf[win_mask])
    p_push = np.sum(pmf[push_mask])
    p_lose = np.sum(pmf[effective_diff < 0])

    if p_win + p_lose > 0:
        return float(p_win / (p_win + p_lose))
    return 0.5


def invert_ah_to_latent_mu(ah_line: float, p_home_novig: float, sigma_tot: float = 2.70) -> float:
    """Inverts an (ah_line, p_home_novig) pair into continuous latent superiority mu_sup.

    Solves: calculate_skellam_ah_win_prob(mu_sup, sigma_tot, ah_line) = p_home_novig
    Returns: continuous mu_sup = lambda_H - lambda_A
    """
    p_eff = float(np.clip(p_home_novig, 0.01, 0.99))

    def objective(mu):
        return calculate_skellam_ah_win_prob(mu, sigma_tot, ah_line) - p_eff

    # Bounds: mu_sup typically in [-3.5, +3.5]
    try:
        mu_star = brentq(objective, -4.0, 4.0, xtol=1e-6)
    except ValueError:
        # Fallback clamped
        if objective(4.0) < 0:
            return 4.0
        return -4.0

    return float(mu_star)


def invert_ou_to_latent_sigma(ou_line: float, p_over_novig: float) -> float:
    """Inverts an (ou_line, p_over_novig) pair into continuous implied total goals Sigma_tot.

    Total goals G ~ Poisson(Sigma_tot)
    For whole or quarter lines, computes over win probability and solves for Sigma_tot.
    """
    p_eff = float(np.clip(p_over_novig, 0.01, 0.99))

    def ou_prob(sigma):
        k_vals = np.arange(0, 15)
        pmf = poisson.pmf(k_vals, sigma)
        pmf /= np.sum(pmf)

        rem = ou_line % 0.5
        if abs(rem - 0.25) < 1e-6:
            line_low = ou_line - 0.25
            line_high = ou_line + 0.25
            p_low = _eval_single_ou(k_vals, pmf, line_low)
            p_high = _eval_single_ou(k_vals, pmf, line_high)
            return 0.5 * (p_low + p_high)
        else:
            return _eval_single_ou(k_vals, pmf, ou_line)

    def _eval_single_ou(k_vals, pmf, line):
        diff = k_vals - line
        win_mask = diff > 0
        push_mask = np.isclose(diff, 0.0)
        p_win = np.sum(pmf[win_mask])
        p_lose = np.sum(pmf[diff < 0])
        if p_win + p_lose > 0:
            return float(p_win / (p_win + p_lose))
        return 0.5

    def objective(sigma):
        return ou_prob(sigma) - p_over_novig

    try:
        sigma_star = brentq(objective, 0.5, 6.5, xtol=1e-6)
    except ValueError:
        if objective(6.5) < 0:
            return 6.5
        return 0.5

    return float(sigma_star)


def invert_1x2_to_latent_mu(p1: float, px: float, p2: float, sigma_tot: float = 2.70) -> float:
    """Inverts 1X2 fair probabilities into continuous latent goal superiority mu_sup."""
    # Under Skellam, P(Home Win) = P(D > 0), P(Draw) = P(D = 0), P(Away Win) = P(D < 0)
    # Using relative win ratio p1 / (p1 + p2):
    p_home_binary = p1 / (p1 + p2)
    return invert_ah_to_latent_mu(0.0, p_home_binary, sigma_tot)
