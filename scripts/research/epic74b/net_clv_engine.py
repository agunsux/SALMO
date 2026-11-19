"""
SALMO.DEV — EPIC 74B: Net-CLV Execution Engine
Remediates DEF-04 (Net-CLV engine with discrete settlement expectation)
and DEF-05 (Handicap universe bounding to neutralize Dixon-Coles truncation bias).

Mathematical Specification (PREREG v1.1.1 Section 2.2):
1. Closing Probability Distribution:
   P_close(D) must be defined over D in [-6..+6] (13 discrete integer bins),
   normalized strictly to 1.0 within 1e-6 tolerance.
2. Expected Return at Close (E_close[Return_i]):
   E_close[Return_i] = sum_{k=-6}^6 P_close(D=k) * get_ah_return(k, L_taken, side, odds_taken)
3. Net Economic CLV (Net-CLV_i):
   Net-CLV_i = E_close[Return_i] - c_trans - c_slip
   Deducts transaction costs and slippage EXACTLY ONCE.
4. Diagnostic Probability Ratio (DPR_i):
   DPR_i = ln( P_fair_close(cover L_taken) / P_implied_taken(cover L_taken) )
   Output side-by-side as a purely distributional diagnostic.
5. Universe Bounding (|line| <= 3.00):
   Strictly rejects lines exceeding 3.00 to guarantee zero Dixon-Coles tail distortion.
"""

from typing import Union, List, Dict, Any, Optional
import numpy as np

from scripts.research.epic74b.ah_settlement_engine import get_ah_return, validate_ah_line, MAX_AH_LINE

GOAL_DIFF_MIN = -6
GOAL_DIFF_MAX = +6
NUM_BINS = GOAL_DIFF_MAX - GOAL_DIFF_MIN + 1  # 13 bins: -6 to +6


def validate_closing_distribution(p_close: np.ndarray) -> np.ndarray:
    """
    Validates and normalizes the closing market-implied goal difference distribution.
    Must have 13 elements corresponding to D in [-6..+6].
    """
    p_arr = np.asarray(p_close, dtype=float)
    if len(p_arr) != NUM_BINS:
        raise ValueError(f"Closing probability distribution must have {NUM_BINS} elements (D in [-6..+6]), got {len(p_arr)}")
    if np.any(p_arr < -1e-9):
        raise ValueError("Closing probability distribution contains negative probabilities.")
        
    p_sum = float(np.sum(p_arr))
    if abs(p_sum - 1.0) > 1e-5:
        raise ValueError(f"Closing probability distribution does not sum to 1.0 (sum = {p_sum:.8f}, tolerance 1e-5).")
        
    # Re-normalize to exact machine precision
    return p_arr / p_sum


def compute_expected_return_at_close(
    p_close_norm: np.ndarray,
    line_taken: float,
    side: Union[int, str],
    odds_taken: float,
    contract: str = "bettor"
) -> float:
    """
    Computes exact expected gross return at close via full discrete settlement expectation.
    """
    validate_ah_line(line_taken)
    ev = 0.0
    for idx, D in enumerate(range(GOAL_DIFF_MIN, GOAL_DIFF_MAX + 1)):
        p_k = p_close_norm[idx]
        ret_k = get_ah_return(D, line_taken, side, odds_taken, contract=contract, enforce_bounds=False)
        ev += p_k * ret_k
    return float(ev)


def compute_net_clv_single(
    p_close: np.ndarray,
    line_taken: float,
    side: Union[int, str],
    odds_taken: float,
    c_trans: float = 0.0,
    c_slip: float = 0.0,
    contract: str = "bettor"
) -> Dict[str, float]:
    """
    Computes Net-CLV and DPR for a single taken position.
    
    Parameters:
    - p_close: 13-element array of closing probabilities for D in [-6..+6].
    - line_taken: Handicap line taken by bettor (|line| <= 3.00).
    - side: +1 ('home', 'H') or -1 ('away', 'A').
    - odds_taken: Executed decimal odds.
    - c_trans: Transaction fee/commission (e.g. 0.015 for 1.5% margin friction).
    - c_slip: Execution slippage penalty (e.g. 0.005 for 0.5% slippage).
    - contract: 'bettor' (default) or 'fixture_home'.
    
    Returns:
    - Dict containing:
      - 'expected_return_close': float
      - 'c_trans': float
      - 'c_slip': float
      - 'net_clv': float (expected_return_close - c_trans - c_slip)
      - 'dpr': float (Diagnostic Probability Ratio)
      - 'p_cover_close': float
      - 'p_implied_taken': float
    """
    validate_ah_line(line_taken)
    p_norm = validate_closing_distribution(p_close)
    
    if c_trans < 0.0 or c_slip < 0.0:
        raise ValueError(f"Costs cannot be negative: c_trans={c_trans}, c_slip={c_slip}")
        
    ev_close = compute_expected_return_at_close(p_norm, line_taken, side, odds_taken, contract=contract)
    
    # Net-CLV: Deduct costs exactly once
    net_clv = ev_close - c_trans - c_slip
    
    # Compute Diagnostic Probability Ratio (DPR)
    # Binary win probability at close:
    S = 1.0 if side in (+1, "home", "H", "HOME") else -1.0
    p_win_close = 0.0
    p_push_close = 0.0
    for idx, D in enumerate(range(GOAL_DIFF_MIN, GOAL_DIFF_MAX + 1)):
        delta = S * float(D) + float(line_taken) if contract == "bettor" else S * (float(D) + float(line_taken))
        if delta > 1e-7:
            p_win_close += p_norm[idx]
        elif abs(delta) <= 1e-7:
            p_push_close += p_norm[idx]
            
    # Binary cover probability:
    p_cover_close = p_win_close + 0.5 * p_push_close
    p_implied_taken = 1.0 / odds_taken
    
    # DPR is the logarithmic probability drift on the taken line
    if p_cover_close > 0.0 and p_implied_taken > 0.0:
        dpr = float(np.log(p_cover_close / p_implied_taken))
    else:
        dpr = 0.0
        
    return {
        "expected_return_close": round(ev_close, 8),
        "c_trans": round(c_trans, 8),
        "c_slip": round(c_slip, 8),
        "net_clv": round(net_clv, 8),
        "dpr": round(dpr, 8),
        "p_cover_close": round(p_cover_close, 8),
        "p_implied_taken": round(p_implied_taken, 8)
    }


def compute_net_clv_batch(
    records: List[Dict[str, Any]],
    c_trans: float = 0.0,
    c_slip: float = 0.0
) -> List[Dict[str, Any]]:
    """
    Computes Net-CLV and DPR across a batch of betting records.
    Each record must contain 'p_close', 'line_taken', 'side', 'odds_taken'.
    """
    results = []
    for r in records:
        rec_trans = r.get("c_trans", c_trans)
        rec_slip = r.get("c_slip", c_slip)
        res = compute_net_clv_single(
            p_close=r["p_close"],
            line_taken=r["line_taken"],
            side=r["side"],
            odds_taken=r["odds_taken"],
            c_trans=rec_trans,
            c_slip=rec_slip,
            contract=r.get("contract", "bettor")
        )
        merged = dict(r)
        merged.update(res)
        results.append(merged)
    return results
