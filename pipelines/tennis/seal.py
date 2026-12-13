"""Versioned, unambiguous SHA-256 preimage for immutable tennis pick quotes."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from urllib.parse import quote

from . import VERSION
from .elo import surface_key
from .settlement import RetirementRule


def _decimal(value, low, high=None, *, strict=False):
    try:
        d = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal") from exc
    if (not d.is_finite() or d < low or (strict and d == low)
            or (high is not None and d > high)):
        raise ValueError("Out of range decimal")
    if not d:
        return "0"
    raw = format(d, "f")
    return raw.rstrip("0").rstrip(".") if "." in raw else raw


def canonical_payload(*, tour: str, surface: str, best_of: int, retirement_rule: RetirementRule,
                      event_id: str, player_a: str, player_b: str, selection: str,
                      soft_book: str, soft_odds, elo_prob, sharp_prob, ev_pct,
                      quoted_at: datetime, starts_at: datetime) -> str:
    book = soft_book.strip().lower()
    if (tour not in {"ATP", "WTA"} or best_of not in {3, 5} or (tour == "WTA" and best_of != 3)
            or not all(x.strip() for x in (event_id, player_a, player_b, book))
            or player_a == player_b or selection not in {player_a, player_b}
            or quoted_at.utcoffset() is None or starts_at.utcoffset() is None or quoted_at >= starts_at):
        raise ValueError("Invalid tennis pick")
    fields = (
        ("sport", "TENNIS"), ("tour", tour), ("surface", surface_key(surface)), ("best_of", best_of),
        ("retirement_rule", RetirementRule(retirement_rule).value), ("schema", VERSION),
        ("market", "h2h"), ("event_id", event_id), ("player_a", player_a), ("player_b", player_b),
        ("selection", selection), ("soft_book", book), ("soft_odds", _decimal(soft_odds, 1, strict=True)),
        ("elo_prob", _decimal(elo_prob, 0, 1)), ("sharp_prob", _decimal(sharp_prob, 0, 1)),
        ("ev_pct", _decimal(ev_pct, -1)),
        ("quoted_at", quoted_at.astimezone(timezone.utc).isoformat(timespec="microseconds")),
        ("starts_at", starts_at.astimezone(timezone.utc).isoformat(timespec="microseconds")),
    )
    return "|".join(f"{k}={quote(str(v), safe='-._~:')}" for k, v in fields)


def seal_hash(**pick) -> str:
    return sha256(canonical_payload(**pick).encode("utf-8")).hexdigest()