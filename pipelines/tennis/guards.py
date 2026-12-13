"""Pre-match signal gate. Missing optional workload evidence is not imputed."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite
from typing import Mapping

from .settlement import BOOK_RULES, RetirementRule


@dataclass(frozen=True)
class PlayerHistory:
    last_retired_at: datetime | None = None
    last_completed_at: datetime | None = None
    last_completed_minutes: float | None = None


def _utc(at: datetime) -> datetime:
    if at.utcoffset() is None:
        raise ValueError("UTC offset required")
    return at.astimezone(timezone.utc)


def evaluate_tennis_signal(*, ev_pct: float, best_soft_odds: float, p_elo: float,
                           p_sharp: float, soft_book: str, match_at: datetime,
                           a: PlayerHistory, b: PlayerHistory,
                           book_rules: Mapping[str, RetirementRule] = BOOK_RULES,
                           ) -> tuple[bool, list[str], dict]:
    """Block either player's recent retirement or fatigue using prior UTC days only."""
    at = _utc(match_at)
    reasons = []
    if not 0.025 - 1e-12 <= ev_pct <= 0.120 + 1e-12:
        reasons.append("EV_RANGE")
    if not 1.45 <= best_soft_odds <= 3.50:
        reasons.append("ODDS_RANGE")
    valid = 0 <= p_elo <= 1 and 0 <= p_sharp <= 1
    gap = abs(p_elo - p_sharp) if valid else None
    if gap is None or gap > 0.12 + 1e-12:
        reasons.append("MODEL_DISAGREEMENT")
    sharp_rule = BOOK_RULES["pinnacle"]
    value = book_rules.get(soft_book.strip().lower())
    try:
        soft_rule = RetirementRule(value)
    except (ValueError, TypeError):
        soft_rule = None
    if soft_rule is None:
        reasons.append("RETIREMENT_RULE_UNKNOWN")
    elif sharp_rule != soft_rule:
        reasons.append("RETIREMENT_RULE_MISMATCH")
    metadata = {"elo_sharp_gap": gap, "sharp_rule": sharp_rule.value,
                "soft_rule": soft_rule.value if soft_rule else None, "players": {}}
    for side, history in (("A", a), ("B", b)):
        retire = _utc(history.last_retired_at) if history.last_retired_at else None
        finish = _utc(history.last_completed_at) if history.last_completed_at else None
        minutes = history.last_completed_minutes
        invalid_time = any(t is not None and t.date() >= at.date() for t in (retire, finish))
        if invalid_time:
            reasons.append(f"NON_PRIOR_DAY_HISTORY_{side}")
        if retire and retire.date() < at.date() and (at.date() - retire.date()).days <= 14:
            reasons.append(f"RECENT_RETIREMENT_{side}")
        fatigue_known = bool(finish and finish.date() < at.date() and minutes is not None
                             and isfinite(minutes) and minutes >= 0)
        if fatigue_known and minutes > 150 and at - finish < timedelta(hours=24):
            reasons.append(f"FATIGUE_{side}")
        metadata["players"][side] = {"fatigue_known": fatigue_known}
    return not reasons, reasons, metadata