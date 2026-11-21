"""SALMO Research — Exact Net-CLV & Discrete Quarter-Line Settlement Engine.

Remediates all audited defects from EPIC 74B Net-CLV implementation:
1. Exact Quarter-Line Split: Evaluates quarter lines (±0.25, ±0.75) strictly as a 50/50 split
   between adjacent half and whole lines.
   - For Home -0.25 on a 0-0 draw (D=0): returns exact -0.50 (half loss, stake returned 50%).
   - Buggy EPIC 74B returned -1.0 (full loss) in binary probability space.
2. Single-Counted Vig:
   - Taken odds O_taken already contains commercial bookmaker margin.
   - Benchmarking against de-vigged closing distribution P_close(D) already computes Net-CLV.
   - Does NOT subtract an extra 2.0% vig penalty.
3. Dual Metrics:
   - Gross_CLV_vs_Close_Raw: O_taken / O_close_raw - 1.0 (comparing price against bookmaker close).
   - Net_CLV_vs_Pinnacle_NoVig: E_close[Return] at 0% extra slippage.
   - Net_CLV_Stress_50bps: E_close[Return] - 0.005 (0.5% execution friction stress test).
4. Full Market Coverage: Asian Handicap (AH) and Over/Under (OU).
"""

from typing import Union, Dict, Any, Tuple
import numpy as np
from scipy.stats import poisson

GOAL_DIFF_MIN = -6
GOAL_DIFF_MAX = +6
NUM_BINS_AH = GOAL_DIFF_MAX - GOAL_DIFF_MIN + 1  # 13 bins: -6 to +6

TOTAL_GOALS_MAX = 12
NUM_BINS_OU = TOTAL_GOALS_MAX + 1  # 13 bins: 0 to 12


def validate_ah_line(line: float) -> None:
    if abs(line) > 3.0 + 1e-9:
        raise ValueError(f"Handicap line {line} exceeds universe [-3.0, +3.0].")
    rem = round(abs(line) * 4.0) - (abs(line) * 4.0)
    if abs(rem) > 1e-6:
        raise ValueError(f"Handicap line {line} is not a valid quarter-line increment.")


def validate_ou_line(line: float) -> None:
    if line < 0.5 or line > 6.5:
        raise ValueError(f"Over/Under line {line} exceeds universe [0.5, 6.5].")
    rem = round(abs(line) * 4.0) - (abs(line) * 4.0)
    if abs(rem) > 1e-6:
        raise ValueError(f"Over/Under line {line} is not a valid quarter-line increment.")


def settle_ah_single_line(D: int, line: float, side: int, odds: float) -> float:
    """Settles whole or half Asian Handicap line.
    side: +1 for Home, -1 for Away.
    Returns profit/loss per 1.0 unit staked.
    """
    S = 1.0 if side in (+1, "home", "H", "Home") else -1.0
    delta = S * float(D) + float(line)
    if delta > 1e-7:
        return float(odds - 1.0)
    elif abs(delta) <= 1e-7:
        return 0.0  # Push
    else:
        return -1.0


def settle_ah(D: int, line: float, side: int, odds: float) -> float:
    """Exact Asian Handicap settlement supporting whole, half, and quarter lines.
    Returns net profit/loss per 1.0 unit staked:
    - Full Win:  +(odds - 1.0)
    - Half Win:  +0.5 * (odds - 1.0)
    - Push:       0.0
    - Half Loss: -0.5
    - Full Loss: -1.0
    """
    validate_ah_line(line)
    if odds <= 1.0:
        raise ValueError(f"Decimal odds must be > 1.0, got {odds}")

    # Check if quarter line (ends in .25 or .75)
    frac = abs(line) % 0.5
    if abs(frac - 0.25) < 1e-6:
        line_low = line - 0.25
        line_high = line + 0.25
        ret_low = settle_ah_single_line(D, line_low, side, odds)
        ret_high = settle_ah_single_line(D, line_high, side, odds)
        return 0.5 * ret_low + 0.5 * ret_high
    else:
        return settle_ah_single_line(D, line, side, odds)


def settle_ou_single_line(total_goals: int, line: float, side: str, odds: float) -> float:
    """Settles whole or half Over/Under line."""
    is_over = side.lower() in ("over", "o", "+1", "1")
    delta = float(total_goals) - float(line)
    if is_over:
        if delta > 1e-7:
            return float(odds - 1.0)
        elif abs(delta) <= 1e-7:
            return 0.0
        else:
            return -1.0
    else:
        if delta < -1e-7:
            return float(odds - 1.0)
        elif abs(delta) <= 1e-7:
            return 0.0
        else:
            return -1.0


def settle_ou(total_goals: int, line: float, side: str, odds: float) -> float:
    """Exact Over/Under settlement supporting whole, half, and quarter lines."""
    validate_ou_line(line)
    if odds <= 1.0:
        raise ValueError(f"Decimal odds must be > 1.0, got {odds}")

    frac = abs(line) % 0.5
    if abs(frac - 0.25) < 1e-6:
        line_low = line - 0.25
        line_high = line + 0.25
        ret_low = settle_ou_single_line(total_goals, line_low, side, odds)
        ret_high = settle_ou_single_line(total_goals, line_high, side, odds)
        return 0.5 * ret_low + 0.5 * ret_high
    else:
        return settle_ou_single_line(total_goals, line, side, odds)


def compute_exact_ah_clv(
    p_close_dist: np.ndarray,
    line_taken: float,
    side: int,
    odds_taken: float,
    odds_close_raw: float,
    c_slip: float = 0.0
) -> Dict[str, Any]:
    """Computes exact, leak-free, un-double-counted CLV for an Asian Handicap position.

    p_close_dist: 13-element array of closing probabilities for D in [-6..+6].
    """
    validate_ah_line(line_taken)
    p_arr = np.asarray(p_close_dist, dtype=float)
    p_arr = p_arr / np.sum(p_arr)

    # 1. Exact Expected Return at close
    ev_close = 0.0
    p_cover_effective = 0.0
    d_vals = np.arange(GOAL_DIFF_MIN, GOAL_DIFF_MAX + 1)

    for idx, D in enumerate(d_vals):
        p_d = p_arr[idx]
        ret = settle_ah(D, line_taken, side, odds_taken)
        ev_close += p_d * ret

        # Probability equivalent payoff
        # If win: ret = (O-1) -> payoff weight 1.0
        # If half win: ret = 0.5*(O-1) -> payoff weight 0.75
        # If push: ret = 0 -> payoff weight 0.50 (stake returned)
        # If half loss: ret = -0.5 -> payoff weight 0.25 (half stake returned)
        # If full loss: ret = -1.0 -> payoff weight 0.0
        if ret > 0.6 * (odds_taken - 1.0):
            p_cover_effective += p_d * 1.0
        elif ret > 0.0:
            p_cover_effective += p_d * 0.75
        elif abs(ret) < 1e-6:
            p_cover_effective += p_d * 0.50
        elif abs(ret + 0.5) < 1e-6:
            p_cover_effective += p_d * 0.25

    # 2. Raw closing price CLV
    gross_clv_raw = (odds_taken / odds_close_raw) - 1.0 if odds_close_raw > 1.0 else 0.0

    # 3. Net CLV vs No-Vig Pinnacle Close (E_close[R])
    net_clv_novig = float(ev_close)

    # 4. Stress-tested Net CLV with 50 bps execution slippage
    net_clv_stress = float(ev_close - c_slip)

    # 5. Beat close indicators
    beat_close_raw = int(odds_taken > odds_close_raw)
    fair_odds_true = 1.0 / p_cover_effective if p_cover_effective > 0 else 2.0
    beat_close_fair = int(odds_taken > fair_odds_true)

    return {
        "market": "AH",
        "line": line_taken,
        "side": side,
        "odds_taken": float(odds_taken),
        "odds_close_raw": float(odds_close_raw),
        "fair_odds_true": float(fair_odds_true),
        "p_cover_effective": float(p_cover_effective),
        "gross_clv_vs_close_raw": round(gross_clv_raw, 8),
        "net_clv_vs_pinnacle_novig": round(net_clv_novig, 8),
        "net_clv_stress_50bps": round(net_clv_stress, 8),
        "beat_close_raw": beat_close_raw,
        "beat_close_fair": beat_close_fair
    }


def compute_exact_ou_clv(
    p_close_dist: np.ndarray,
    line_taken: float,
    side: str,
    odds_taken: float,
    odds_close_raw: float,
    c_slip: float = 0.0
) -> Dict[str, Any]:
    """Computes exact, leak-free, un-double-counted CLV for an Over/Under position.

    p_close_dist: 13-element array of closing probabilities for T in [0..12].
    """
    validate_ou_line(line_taken)
    p_arr = np.asarray(p_close_dist, dtype=float)
    p_arr = p_arr / np.sum(p_arr)

    ev_close = 0.0
    p_cover_effective = 0.0
    t_vals = np.arange(NUM_BINS_OU)

    for idx, T in enumerate(t_vals):
        p_t = p_arr[idx]
        ret = settle_ou(T, line_taken, side, odds_taken)
        ev_close += p_t * ret

        if ret > 0.6 * (odds_taken - 1.0):
            p_cover_effective += p_t * 1.0
        elif ret > 0.0:
            p_cover_effective += p_t * 0.75
        elif abs(ret) < 1e-6:
            p_cover_effective += p_t * 0.50
        elif abs(ret + 0.5) < 1e-6:
            p_cover_effective += p_t * 0.25

    gross_clv_raw = (odds_taken / odds_close_raw) - 1.0 if odds_close_raw > 1.0 else 0.0
    net_clv_novig = float(ev_close)
    net_clv_stress = float(ev_close - c_slip)

    beat_close_raw = int(odds_taken > odds_close_raw)
    fair_odds_true = 1.0 / p_cover_effective if p_cover_effective > 0 else 2.0
    beat_close_fair = int(odds_taken > fair_odds_true)

    return {
        "market": "OU",
        "line": line_taken,
        "side": side,
        "odds_taken": float(odds_taken),
        "odds_close_raw": float(odds_close_raw),
        "fair_odds_true": float(fair_odds_true),
        "p_cover_effective": float(p_cover_effective),
        "gross_clv_vs_close_raw": round(gross_clv_raw, 8),
        "net_clv_vs_pinnacle_novig": round(net_clv_novig, 8),
        "net_clv_stress_50bps": round(net_clv_stress, 8),
        "beat_close_raw": beat_close_raw,
        "beat_close_fair": beat_close_fair
    }


def compare_with_buggy_epic74b(
    p_close_ah: np.ndarray,
    line: float,
    side: int,
    odds_taken: float
) -> Dict[str, Any]:
    """Computes exact numerical delta between ExactCLVEngine and buggy EPIC 74B NetCLVEngine."""
    from scripts.research.epic74b.net_clv_engine import compute_net_clv_single

    # 1. Exact calculation (no extra 2.0% vig penalty)
    exact_res = compute_exact_ah_clv(
        p_close_dist=p_close_ah,
        line_taken=line,
        side=side,
        odds_taken=odds_taken,
        odds_close_raw=odds_taken,  # benchmark against self for pure expectation
        c_slip=0.0
    )

    # 2. Buggy EPIC74B calculation (with c_trans=0.02 and flawed quarter-line binary check)
    buggy_res = compute_net_clv_single(
        p_close=p_close_ah,
        line_taken=line,
        side=side,
        odds_taken=odds_taken,
        c_trans=0.02,
        c_slip=0.0
    )

    delta_net_clv = exact_res["net_clv_vs_pinnacle_novig"] - buggy_res["net_clv"]
    delta_cover = exact_res["p_cover_effective"] - buggy_res["p_cover_close"]

    return {
        "line": line,
        "side": side,
        "odds_taken": odds_taken,
        "exact_net_clv": exact_res["net_clv_vs_pinnacle_novig"],
        "buggy_epic74b_net_clv": buggy_res["net_clv"],
        "delta_net_clv": round(delta_net_clv, 8),
        "exact_p_cover": exact_res["p_cover_effective"],
        "buggy_epic74b_p_cover": buggy_res["p_cover_close"],
        "delta_p_cover": round(delta_cover, 8)
    }
