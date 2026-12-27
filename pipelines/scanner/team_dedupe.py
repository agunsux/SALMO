"""Cross-provider team normalization and fixture deduplication guard (Phase 11I).

Prevents duplicate seals across `oddspapi` and `the_odds_api` caused by punctuation
(`&` vs `and`), diacritics (`Südtirol` vs `Sudtirol`), generic club affixes
(`FC`, `AFC`, `Calcio`, `FK`), or city suffixes (`Sudtirol` vs `FC Sudtirol Bolzano`),
while strictly blocking false-positive collisions between citymates and reserve/women teams.
"""
from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Dict, Mapping, Optional, Set
import unicodedata

from pipelines.archive.transform.team_matcher import normalize_team_name

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

# Generic club affixes safe to strip for dedupe comparison.
CLUB_AFFIXES = frozenset({
    "fc", "afc", "cf", "cfc", "sc", "ac", "as", "ss", "ssc", "us", "calcio",
    "fk", "sk", "sv", "bc", "cd", "ud", "sd", "rcd", "rc", "ca", "uc", "club",
    "vfl", "vfb", "tsg", "fsv", "bsc", "osc", "ogc", "aj", "kv", "krc", "kaa",
    "rsc", "sl", "gd", "spvgg",
})

# Distinguishing club identity tokens: if one side contains any of these and the other
# does not, token-subset fallback MUST return False (prevents derby / B-team collisions).
DISTINGUISHING_TOKENS = frozenset({
    "united", "city", "rovers", "athletic", "albion", "wanderers", "county",
    "forest", "wednesday", "inter", "internazionale", "real", "atletico",
    "hotspur", "town", "argyle", "north", "end", "orient", "palace", "villa",
    "rangers", "celtic", "hibernian", "hearts", "partick", "thistle", "queen",
    "queens", "park", "sporting", "dynamo", "lokomotiv", "spartak", "cska",
    "youth", "reserves", "reserve", "jong", "ii", "b", "u19", "u21", "u23",
    "women", "ladies",
})


def _to_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def normalize_team_for_dedupe(name: str) -> str:
    """Fold accents, standardize connectors/abbreviations, and strip generic club affixes."""
    if not name:
        return ""
    nfkd = unicodedata.normalize("NFKD", str(name))
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()
    # Standardize '&' and '+' BEFORE stripping punctuation so '&' == 'and'.
    ascii_str = ascii_str.replace("&", " and ").replace("+", " and ")
    ascii_str = _NON_ALNUM_RE.sub(" ", ascii_str).strip()
    if not ascii_str:
        return ""

    raw_tokens = ascii_str.split()
    expanded = []
    for idx, tok in enumerate(raw_tokens):
        if tok == "utd":
            expanded.append("united")
        elif idx == 0 and tok == "st" and len(raw_tokens) > 1:
            expanded.append("saint")
        else:
            expanded.append(tok)

    filtered = [tok for tok in expanded if tok not in CLUB_AFFIXES]
    result = " ".join(filtered) if filtered else " ".join(expanded)
    # Preserve historical archive normalization for known Turkish club alias collisions.
    legacy = normalize_team_name(name)
    if legacy == "erzurumspor":
        return "erzurumspor"
    return result


def build_alias_lookup(aliases_iter) -> Dict[str, Set[str]]:
    """Build normalized-alias -> canonical_team_id set mapping from archive alias rows."""
    lookup: Dict[str, Set[str]] = {}
    for alias, team_id in aliases_iter:
        if not alias or not team_id:
            continue
        tid = str(team_id)
        for key in (normalize_team_for_dedupe(alias), normalize_team_name(alias)):
            if key:
                lookup.setdefault(key, set()).add(tid)
    return lookup


def _resolve_single_id(name: str, alias_map: Optional[Mapping[str, Set[str]]]) -> Optional[str]:
    if not alias_map:
        return None
    for key in (normalize_team_for_dedupe(name), normalize_team_name(name)):
        if not key:
            continue
        ids = alias_map.get(key)
        if ids and len(ids) == 1:
            return next(iter(ids))
    return None


def _safe_token_subset_match(norm_a: str, norm_b: str) -> bool:
    if not norm_a or not norm_b:
        return False
    toks_a = set(norm_a.split())
    toks_b = set(norm_b.split())
    if not toks_a or not toks_b:
        return False
    sym_diff = toks_a ^ toks_b
    if sym_diff & DISTINGUISHING_TOKENS:
        return False
    short, long_ = (toks_a, toks_b) if len(toks_a) <= len(toks_b) else (toks_b, toks_a)
    if not (short <= long_):
        return False
    # Require strong anchor token(s) so tiny generic words cannot collide.
    if len(short) == 1:
        return len(next(iter(short))) >= 4
    return sum(len(t) for t in short) >= 6


def teams_match_for_dedupe(
    name_a: str,
    name_b: str,
    *,
    alias_map: Optional[Mapping[str, Set[str]]] = None,
) -> bool:
    """Defense-in-depth team identity check with strict anti-false-positive guards."""
    norm_a = normalize_team_for_dedupe(name_a)
    norm_b = normalize_team_for_dedupe(name_b)
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True

    # Layer 2: shared canonical archive team ID or legacy canonical normalizer.
    id_a = _resolve_single_id(name_a, alias_map)
    id_b = _resolve_single_id(name_b, alias_map)
    if id_a is not None and id_b is not None:
        return id_a == id_b

    legacy_a = normalize_team_name(name_a)
    legacy_b = normalize_team_name(name_b)
    if legacy_a and legacy_a == legacy_b:
        return True

    # Layer 3: safe token-subset fallback (blocks any conflicting distinguishing qualifier).
    return _safe_token_subset_match(norm_a, norm_b)


def fixtures_match_for_dedupe(
    league_a: str,
    kickoff_a: datetime,
    home_a: str,
    away_a: str,
    league_b: str,
    kickoff_b: datetime,
    home_b: str,
    away_b: str,
    *,
    alias_map: Optional[Mapping[str, Set[str]]] = None,
    max_kickoff_delta_seconds: float = 14_400.0,
) -> bool:
    """Return True iff both fixtures represent the same match inside league + kickoff window."""
    if str(league_a).upper() != str(league_b).upper():
        return False
    delta = abs((_to_utc(kickoff_a) - _to_utc(kickoff_b)).total_seconds())
    if delta > max_kickoff_delta_seconds:
        return False
    return (
        teams_match_for_dedupe(home_a, home_b, alias_map=alias_map)
        and teams_match_for_dedupe(away_a, away_b, alias_map=alias_map)
    )
