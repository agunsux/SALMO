"""
SALMO.DEV — EPIC 74B: Multiple Testing Engine
Remediates DEF-02: Enforces mathematically correct Holm step-down with mandatory halting at first non-rejection.

Standards & Protocols:
- Predeclared Family Size: K = 8 (PREREG v1.1.1 Section 3.2).
- Two-Tailed Hypotheses (H1, H2): Critical boundary alpha_j / 2 = alpha / (2 * (K - j + 1)).
- One-Tailed Hypotheses (H3 - H8): Critical boundary alpha_j = alpha / (K - j + 1).
- Halting Rule (Holm, 1979): Let R = min { j : p_(j) > alpha_j }. Reject ONLY j < R.
- Adjusted p-values: p_tilde_(j) = min(1.0, max_{i <= j} (K - i + 1) * c_i * p_(i)), where c_i = 2 (two-tailed) or 1 (one-tailed).
- Directional Verification: One-tailed rejections strictly require the observed point estimate to match the alternative hypothesis sign.
"""

from typing import List, Dict, Any, Optional
import numpy as np


def compute_holm_step_down(
    hypotheses: List[Dict[str, Any]],
    alpha: float = 0.05,
    family_size_k: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Executes mathematically correct Holm step-down multi-testing correction.
    
    Each hypothesis dictionary must contain:
    - 'id': str (e.g. 'H1', 'H3')
    - 'raw_p': float (raw p-value, in [0.0, 1.0])
    - 'is_two_tailed': bool (True for H1, H2; False for H3-H8)
    - 'observed_effect': float (point estimate, e.g. delta_logscore or net_clv)
    - 'expected_direction': str ('less' for loss reduction, 'greater' for return gain, 'two_sided')
    
    Returns a copy of the hypotheses list sorted by step-down rank with:
    - 'rank': int (1 to K)
    - 'holm_critical_alpha': float
    - 'holm_adjusted_p': float
    - 'direction_valid': bool
    - 'rejected': bool
    - 'halt_reason': str
    """
    if not hypotheses:
        return []
        
    K = family_size_k if family_size_k is not None else len(hypotheses)
    if len(hypotheses) > K:
        raise ValueError(f"Number of hypotheses ({len(hypotheses)}) exceeds family size K={K}.")
        
    # Sort hypotheses ascending by raw p-value
    sorted_h = sorted(hypotheses, key=lambda x: x["raw_p"])
    
    results = []
    halted = False
    halt_rank = None
    
    # Pre-calculate adjusted p-values using step-down monotonicity
    # p_adj_(j) = min(1.0, max_{i <= j} ((K - i + 1) * multiplier * p_(i)))
    raw_p_list = [h["raw_p"] for h in sorted_h]
    tail_multipliers = [2.0 if h.get("is_two_tailed", False) else 1.0 for h in sorted_h]
    
    cum_max = 0.0
    adjusted_p_values = []
    for i, (p, mult) in enumerate(zip(raw_p_list, tail_multipliers)):
        denom = K - i
        term = float(denom) * mult * p
        cum_max = max(cum_max, term)
        adjusted_p_values.append(min(1.0, cum_max))
        
    # Ensure monotonicity from right to left as well
    for i in range(len(adjusted_p_values) - 2, -1, -1):
        adjusted_p_values[i] = min(adjusted_p_values[i], adjusted_p_values[i + 1])
        
    for j, h in enumerate(sorted_h):
        rank = j + 1
        denom = K - rank + 1
        is_two_tailed = h.get("is_two_tailed", False)
        
        # Critical threshold
        crit_alpha = (alpha / (2.0 * denom)) if is_two_tailed else (alpha / (1.0 * denom))
        
        # Directional validity check
        exp_dir = h.get("expected_direction", "two_sided")
        obs_eff = h.get("observed_effect", 0.0)
        
        if exp_dir == "less":
            direction_valid = (obs_eff < 0.0)
        elif exp_dir == "greater":
            direction_valid = (obs_eff > 0.0)
        else:
            direction_valid = True
            
        raw_p = h["raw_p"]
        p_adj = adjusted_p_values[j]
        
        # Step-down halting check (DEF-02 Core Remediation)
        if halted:
            rejected = False
            halt_reason = f"Step-down halted at rank {halt_rank}; subsequent hypotheses cannot be rejected."
        else:
            if not direction_valid:
                halted = True
                halt_rank = rank
                rejected = False
                halt_reason = f"Directional failure: observed effect {obs_eff} contradicts expected direction '{exp_dir}'."
            elif raw_p > crit_alpha:
                halted = True
                halt_rank = rank
                rejected = False
                halt_reason = f"Failed critical boundary: raw_p ({raw_p:.6e}) > crit_alpha ({crit_alpha:.6e})."
            else:
                rejected = True
                halt_reason = "Survives Holm step-down critical threshold with valid direction."
                
        res = dict(h)
        res.update({
            "rank": rank,
            "holm_critical_alpha": round(crit_alpha, 8),
            "adjusted_critical_threshold": round(crit_alpha, 8),
            "holm_adjusted_p": round(p_adj, 8),
            "direction_valid": direction_valid,
            "rejected": rejected,
            "halt_reason": halt_reason
        })
        results.append(res)
        
    return results
