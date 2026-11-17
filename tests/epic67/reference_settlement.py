"""
SALMO.DEV — EPIC 67A: Independent Python Reference Implementation
Provides exact reference settlement, profit calculation, and EV decomposition
for differential testing against TypeScript FourMarketShadowEngine.
"""

def reference_settle_ah(side: str, line: float, h: int, a: int) -> str:
    is_away = side.upper() == 'AWAY'
    side_goals = a if is_away else h
    opp_goals = h if is_away else a
    diff = (side_goals - opp_goals) + line

    if diff >= 0.5 - 1e-5:
        return 'WIN'
    elif abs(diff - 0.25) < 1e-5:
        return 'HALF_WIN'
    elif abs(diff) < 1e-5:
        return 'PUSH'
    elif abs(diff - (-0.25)) < 1e-5:
        return 'HALF_LOSS'
    else:
        return 'LOSS'

def reference_settle_ou(selection: str, line: float, h: int, a: int) -> str:
    is_over = 'OVER' in selection.upper()
    tot = h + a
    diff = (tot - line) if is_over else (line - tot)

    if diff >= 0.5 - 1e-5:
        return 'WIN'
    elif abs(diff - 0.25) < 1e-5:
        return 'HALF_WIN'
    elif abs(diff) < 1e-5:
        return 'PUSH'
    elif abs(diff - (-0.25)) < 1e-5:
        return 'HALF_LOSS'
    else:
        return 'LOSS'

def reference_profit(outcome: str, odds: float, stake: float = 1.0) -> float:
    if outcome == 'WIN':
        return round((odds - 1.0) * stake, 4)
    elif outcome == 'HALF_WIN':
        return round(((odds - 1.0) / 2.0) * stake, 4)
    elif outcome == 'PUSH':
        return 0.0
    elif outcome == 'HALF_LOSS':
        return round(-0.5 * stake, 4)
    elif outcome == 'LOSS':
        return round(-1.0 * stake, 4)
    return 0.0

def reference_expected_profit(decomp: dict, odds: float) -> float:
    """Exact 5-way Expected Profit on 1.0 unit stake."""
    return (
        decomp['win'] * (odds - 1.0) +
        decomp['half_win'] * ((odds - 1.0) / 2.0) +
        decomp['push'] * 0.0 +
        decomp['half_loss'] * (-0.5) +
        decomp['loss'] * (-1.0)
    )

def reference_5way_ah_grid(grid, handicap_line: float, is_away: bool, max_goals: int = 6):
    win = half_win = push = half_loss = loss = 0.0
    for h in range(max_goals + 1):
        for a in range(max_goals + 1):
            prob = grid[h][a]
            side_g = a if is_away else h
            opp_g = h if is_away else a
            diff = (side_g - opp_g) + handicap_line
            if diff >= 0.5 - 1e-5:
                win += prob
            elif abs(diff - 0.25) < 1e-5:
                half_win += prob
            elif abs(diff) < 1e-5:
                push += prob
            elif abs(diff - (-0.25)) < 1e-5:
                half_loss += prob
            else:
                loss += prob
    tot = win + half_win + push + half_loss + loss
    if tot > 0 and abs(tot - 1.0) > 1e-6:
        win, half_win, push, half_loss, loss = win/tot, half_win/tot, push/tot, half_loss/tot, loss/tot
    return {
        'win': win,
        'half_win': half_win,
        'push': push,
        'half_loss': half_loss,
        'loss': loss,
        'cover': win + 0.5 * half_win
    }
