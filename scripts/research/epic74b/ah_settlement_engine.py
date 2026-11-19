"""
SALMO.DEV — EPIC 74B: Asian Handicap Settlement Engine
Remediates DEF-01 (AH settlement sign inversion for Away) and DEF-05 (handicap universe bounds).

Input Contracts Supported:
1. "bettor" (Default): `line` represents the bettor's assigned handicap (L_taken).
   Effective margin: Delta_net = S * D + L_taken, where S = +1 (Home), -1 (Away).
   Example: On a 0-0 draw (D=0), Home -0.5 loses (-0.50), Away +0.5 wins (+0.50).
2. "fixture_home": `line` represents the fixture-level Home handicap (L_H).
   Effective margin: Delta_net = S * (D + L_H).
   Example: On a 0-0 draw (D=0), Home -0.5 (S=+1) loses (-0.50), Away with L_H=-0.5 (S=-1) wins (+0.50).

Bounds Enforcement (DEF-05):
Strictly validates |line| <= 3.00 to guarantee zero Dixon-Coles truncation bias.
"""

from typing import Union, Literal

# Strict bounds per PREREG v1.1.1 and DEF-05
MAX_AH_LINE = 3.00


def validate_ah_line(line: float, max_line: float = MAX_AH_LINE) -> None:
    """Validate that the Asian Handicap line is within the pre-registered universe [-3.0, +3.0]."""
    if abs(line) > max_line + 1e-9:
        raise ValueError(
            f"Handicap line {line:+.2f} exceeds pre-registered bounds [{-max_line:+.2f}, {+max_line:+.2f}]. "
            f"Lines beyond {max_line} are strictly barred to prevent Dixon-Coles tail truncation distortion (DEF-05)."
        )
    # Check that line is a valid quarter-line step (multiple of 0.25)
    rem = round(abs(line) * 4.0) - (abs(line) * 4.0)
    if abs(rem) > 1e-6:
        raise ValueError(f"Handicap line {line} is not a valid quarter-line increment (must be multiple of 0.25).")


def get_ah_return(
    D: int,
    line: float,
    side: Union[int, str] = +1,
    odds: float = 1.95,
    contract: Literal["bettor", "fixture_home"] = "bettor",
    enforce_bounds: bool = True
) -> float:
    """
    Unified Asian Handicap settlement function.
    Returns net profit/loss per 1.0 unit staked.
    
    Parameters:
    - D: Realized Goal Difference (Home Goals - Away Goals).
    - line: Handicap line.
      If contract=="bettor": Handicap assigned to the chosen side (e.g. +0.5 for Away).
      If contract=="fixture_home": Handicap assigned to Home (e.g. -0.5 for Home, and Away takes the counter-side).
    - side: +1 for Home ('home', 'H'), -1 for Away ('away', 'A').
    - odds: Decimal odds taken (e.g. 1.95).
    - contract: 'bettor' (default) or 'fixture_home'.
    - enforce_bounds: Whether to strictly validate |line| <= 3.0.
    
    Returns:
    - Net profit per 1.0 unit staked:
      - Full Win: +(odds - 1.0)
      - Half Win: +0.5 * (odds - 1.0)
      - Push:      0.0
      - Half Loss: -0.5
      - Full Loss: -1.0
    """
    if enforce_bounds:
        validate_ah_line(line)
        
    if odds < 1.0:
        raise ValueError(f"Decimal odds must be >= 1.0, got {odds}")
        
    S = 1.0 if side in (+1, "home", "H", "HOME") else -1.0
    
    # Compute effective score margin according to input contract (DEF-01 Remediation)
    if contract == "bettor":
        delta = S * float(D) + float(line)
    elif contract == "fixture_home":
        delta = S * (float(D) + float(line))
    else:
        raise ValueError(f"Unknown contract: {contract}. Must be 'bettor' or 'fixture_home'.")
        
    rem = round(abs(line) * 4.0) % 4
    
    if rem == 0:  # Whole-ball line (0.0, 1.0, 2.0, 3.0)
        if delta > 1e-7:
            return odds - 1.0
        elif abs(delta) <= 1e-7:
            return 0.0  # Push
        else:
            return -1.0
            
    elif rem == 2:  # Half-ball line (0.5, 1.5, 2.5)
        if delta > 1e-7:
            return odds - 1.0
        else:
            return -1.0
            
    elif rem in (1, 3):  # Quarter-ball line (0.25, 0.75, 1.25...)
        # Split into two adjacent half/whole lines
        l1 = line - 0.25
        l2 = line + 0.25
        r1 = get_ah_return(D, l1, side, odds, contract=contract, enforce_bounds=False)
        r2 = get_ah_return(D, l2, side, odds, contract=contract, enforce_bounds=False)
        return 0.5 * r1 + 0.5 * r2
    else:
        raise ValueError(f"Invalid Asian Handicap line step: {line}")
