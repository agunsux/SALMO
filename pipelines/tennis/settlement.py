"""Tennis singles match-winner settlement; unsupported statuses fail closed."""

from enum import Enum
from types import MappingProxyType


class RetirementRule(str, Enum):
    ONE_SET_COMPLETED = "ONE_SET_COMPLETED"
    ONE_BALL_PLAYED = "ONE_BALL_PLAYED"
    FULL_MATCH_COMPLETED = "FULL_MATCH_COMPLETED"


# Pin the rules for the exact jurisdiction and market in Phase 9B. No fallback
# for unknown books (including Circa); synthetic entries are only test fixtures.
BOOK_RULES = MappingProxyType({"pinnacle": RetirementRule.ONE_SET_COMPLETED})


def settle(selection: str, a: str, b: str, winner: str | None, *, status: str,
           retirement_rule: RetirementRule, points_played: bool | None = None,
           sets_completed: int | None = None) -> str:
    rule = RetirementRule(retirement_rule)
    if not a or not b or a == b or selection not in {a, b}:
        raise ValueError("Selection must be a participant")
    if status == "W/O":
        return "VOID"
    if status == "RET":
        if rule is RetirementRule.FULL_MATCH_COMPLETED:
            return "VOID"
        if sets_completed is not None and (type(sets_completed) is not int or sets_completed < 0):
            raise ValueError("Invalid completed set count")
        if (sets_completed or 0) > 0 and points_played is False:
            raise ValueError("Conflicting score evidence")
        if rule is RetirementRule.ONE_SET_COMPLETED:
            if sets_completed is None:
                raise ValueError("Completed set count is required")
            if sets_completed == 0:
                return "VOID"
        elif not sets_completed:
            if type(points_played) is not bool:
                raise ValueError("Point-play evidence is required")
            if not points_played:
                return "VOID"
    elif status != "COMPLETED":
        raise ValueError("Unsupported result status")
    if winner not in {a, b}:
        raise ValueError("Official winner is required")
    return "WIN" if selection == winner else "LOSS"