"""
SALMO / HandicapLab — Deterministic Team Alias Matcher & Unresolved Queue.

Resolution hierarchy:
1. Exact match in `(source, source_team_name, league_code)` table/dictionary.
2. Normalized ASCII/punctuation/club-affix match within the same league.
3. Fuzzy fallback (rapidfuzz if installed, else difflib) >= threshold (0.86),
   logged for auditability.
4. Unresolved alias queue: recorded cleanly for `cli.py export-unmapped` while
   emitting a deterministic fallback canonical ID so pipelines never silently drop rows.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_AFFIX_RE = re.compile(
    r"\b(fc|cf|sc|ac|as|rc|rcd|cd|ud|sd|ca|us|ss|sv|vfl|vfb|tsg|fsv|bsc|ssc|osc|ogc|aj|uc|kv|krc|kaa|rsc|sl|gd|spvgg|1\.|1899|1907|1909|1913|04|05|29|98)\b"
)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

# Country prefix used for deterministic fallback IDs when a brand-new club appears
LEAGUE_COUNTRY_PREFIX: Dict[str, str] = {
    "E0": "eng",
    "E1": "eng",
    "SP1": "esp",
    "SP2": "esp",
    "D1": "ger",
    "D2": "ger",
    "I1": "ita",
    "I2": "ita",
    "F1": "fra",
    "F2": "fra",
    "N1": "ned",
    "P1": "por",
    "B1": "bel",
    "T1": "tur",
    "G1": "gre",
    "SC0": "sco",
}

# Built-in seed mappings matching 20261128000001_create_archive_schema.sql for offline / test use
DEFAULT_ALIAS_SEEDS: List[Tuple[str, str, str, str, str]] = [
    # (canonical_team_id, canonical_name, source, source_team_name, league_code)
    # E0
    ("eng_arsenal", "Arsenal", "football_data", "Arsenal", "E0"),
    ("eng_arsenal", "Arsenal", "understat", "Arsenal", "E0"),
    ("eng_aston_villa", "Aston Villa", "football_data", "Aston Villa", "E0"),
    ("eng_aston_villa", "Aston Villa", "understat", "Aston Villa", "E0"),
    ("eng_bournemouth", "Bournemouth", "football_data", "Bournemouth", "E0"),
    ("eng_bournemouth", "Bournemouth", "understat", "Bournemouth", "E0"),
    ("eng_brentford", "Brentford", "football_data", "Brentford", "E0"),
    ("eng_brentford", "Brentford", "understat", "Brentford", "E0"),
    ("eng_brighton", "Brighton & Hove Albion", "football_data", "Brighton", "E0"),
    ("eng_brighton", "Brighton & Hove Albion", "understat", "Brighton", "E0"),
    ("eng_burnley", "Burnley", "football_data", "Burnley", "E0"),
    ("eng_burnley", "Burnley", "understat", "Burnley", "E0"),
    ("eng_chelsea", "Chelsea", "football_data", "Chelsea", "E0"),
    ("eng_chelsea", "Chelsea", "understat", "Chelsea", "E0"),
    ("eng_crystal_palace", "Crystal Palace", "football_data", "Crystal Palace", "E0"),
    ("eng_crystal_palace", "Crystal Palace", "understat", "Crystal Palace", "E0"),
    ("eng_everton", "Everton", "football_data", "Everton", "E0"),
    ("eng_everton", "Everton", "understat", "Everton", "E0"),
    ("eng_fulham", "Fulham", "football_data", "Fulham", "E0"),
    ("eng_fulham", "Fulham", "understat", "Fulham", "E0"),
    ("eng_ipswich", "Ipswich Town", "football_data", "Ipswich", "E0"),
    ("eng_ipswich", "Ipswich Town", "understat", "Ipswich", "E0"),
    ("eng_leeds", "Leeds United", "football_data", "Leeds", "E0"),
    ("eng_leeds", "Leeds United", "understat", "Leeds", "E0"),
    ("eng_leicester", "Leicester City", "football_data", "Leicester", "E0"),
    ("eng_leicester", "Leicester City", "understat", "Leicester", "E0"),
    ("eng_liverpool", "Liverpool", "football_data", "Liverpool", "E0"),
    ("eng_liverpool", "Liverpool", "understat", "Liverpool", "E0"),
    ("eng_luton", "Luton Town", "football_data", "Luton", "E0"),
    ("eng_luton", "Luton Town", "understat", "Luton", "E0"),
    ("eng_manchester_city", "Manchester City", "football_data", "Man City", "E0"),
    ("eng_manchester_city", "Manchester City", "understat", "Manchester City", "E0"),
    ("eng_manchester_united", "Manchester United", "football_data", "Man United", "E0"),
    ("eng_manchester_united", "Manchester United", "understat", "Manchester United", "E0"),
    ("eng_newcastle_united", "Newcastle United", "football_data", "Newcastle", "E0"),
    ("eng_newcastle_united", "Newcastle United", "understat", "Newcastle United", "E0"),
    ("eng_norwich", "Norwich City", "football_data", "Norwich", "E0"),
    ("eng_norwich", "Norwich City", "understat", "Norwich", "E0"),
    ("eng_nottingham_forest", "Nottingham Forest", "football_data", "Nott'm Forest", "E0"),
    ("eng_nottingham_forest", "Nottingham Forest", "understat", "Nottingham Forest", "E0"),
    ("eng_sheffield_united", "Sheffield United", "football_data", "Sheffield United", "E0"),
    ("eng_sheffield_united", "Sheffield United", "understat", "Sheffield United", "E0"),
    ("eng_southampton", "Southampton", "football_data", "Southampton", "E0"),
    ("eng_southampton", "Southampton", "understat", "Southampton", "E0"),
    ("eng_sunderland", "Sunderland", "football_data", "Sunderland", "E0"),
    ("eng_sunderland", "Sunderland", "understat", "Sunderland", "E0"),
    ("eng_tottenham", "Tottenham Hotspur", "football_data", "Tottenham", "E0"),
    ("eng_tottenham", "Tottenham Hotspur", "understat", "Tottenham", "E0"),
    ("eng_watford", "Watford", "football_data", "Watford", "E0"),
    ("eng_watford", "Watford", "understat", "Watford", "E0"),
    ("eng_west_brom", "West Bromwich Albion", "football_data", "West Brom", "E0"),
    ("eng_west_brom", "West Bromwich Albion", "understat", "West Bromwich Albion", "E0"),
    ("eng_west_ham", "West Ham United", "football_data", "West Ham", "E0"),
    ("eng_west_ham", "West Ham United", "understat", "West Ham", "E0"),
    ("eng_wolverhampton", "Wolverhampton Wanderers", "football_data", "Wolves", "E0"),
    ("eng_wolverhampton", "Wolverhampton Wanderers", "understat", "Wolverhampton Wanderers", "E0"),
    # SP1
    ("esp_alaves", "Deportivo Alaves", "football_data", "Alaves", "SP1"),
    ("esp_alaves", "Deportivo Alaves", "understat", "Alaves", "SP1"),
    ("esp_athletic_bilbao", "Athletic Bilbao", "football_data", "Ath Bilbao", "SP1"),
    ("esp_athletic_bilbao", "Athletic Bilbao", "understat", "Athletic Club", "SP1"),
    ("esp_atletico_madrid", "Atletico Madrid", "football_data", "Ath Madrid", "SP1"),
    ("esp_atletico_madrid", "Atletico Madrid", "understat", "Atletico Madrid", "SP1"),
    ("esp_barcelona", "FC Barcelona", "football_data", "Barcelona", "SP1"),
    ("esp_barcelona", "FC Barcelona", "understat", "Barcelona", "SP1"),
    ("esp_betis", "Real Betis", "football_data", "Betis", "SP1"),
    ("esp_betis", "Real Betis", "understat", "Real Betis", "SP1"),
    ("esp_celta_vigo", "Celta Vigo", "football_data", "Celta", "SP1"),
    ("esp_celta_vigo", "Celta Vigo", "understat", "Celta Vigo", "SP1"),
    ("esp_espanyol", "RCD Espanyol", "football_data", "Espanol", "SP1"),
    ("esp_espanyol", "RCD Espanyol", "understat", "Espanyol", "SP1"),
    ("esp_rayo_vallecano", "Rayo Vallecano", "football_data", "Vallecano", "SP1"),
    ("esp_rayo_vallecano", "Rayo Vallecano", "understat", "Rayo Vallecano", "SP1"),
    ("esp_real_madrid", "Real Madrid", "football_data", "Real Madrid", "SP1"),
    ("esp_real_madrid", "Real Madrid", "understat", "Real Madrid", "SP1"),
    ("esp_real_sociedad", "Real Sociedad", "football_data", "Sociedad", "SP1"),
    ("esp_real_sociedad", "Real Sociedad", "understat", "Real Sociedad", "SP1"),
    # D1
    ("ger_bayer_leverkusen", "Bayer Leverkusen", "football_data", "Leverkusen", "D1"),
    ("ger_bayer_leverkusen", "Bayer Leverkusen", "understat", "Bayer Leverkusen", "D1"),
    ("ger_bayern_munich", "Bayern Munich", "football_data", "Bayern Munich", "D1"),
    ("ger_bayern_munich", "Bayern Munich", "understat", "Bayern Munich", "D1"),
    ("ger_borussia_dortmund", "Borussia Dortmund", "football_data", "Dortmund", "D1"),
    ("ger_borussia_dortmund", "Borussia Dortmund", "understat", "Borussia Dortmund", "D1"),
    ("ger_borussia_monchengladbach", "Borussia Monchengladbach", "football_data", "M'gladbach", "D1"),
    ("ger_borussia_monchengladbach", "Borussia Monchengladbach", "understat", "Borussia M.Gladbach", "D1"),
    ("ger_eintracht_frankfurt", "Eintracht Frankfurt", "football_data", "Ein Frankfurt", "D1"),
    ("ger_eintracht_frankfurt", "Eintracht Frankfurt", "understat", "Eintracht Frankfurt", "D1"),
    ("ger_fc_koln", "1. FC Koln", "football_data", "FC Koln", "D1"),
    ("ger_fc_koln", "1. FC Koln", "understat", "FC Cologne", "D1"),
    ("ger_mainz", "1. FSV Mainz 05", "football_data", "Mainz", "D1"),
    ("ger_mainz", "1. FSV Mainz 05", "understat", "Mainz 05", "D1"),
    ("ger_rb_leipzig", "RB Leipzig", "football_data", "RB Leipzig", "D1"),
    ("ger_rb_leipzig", "RB Leipzig", "understat", "RasenBallsport Leipzig", "D1"),
    ("ger_st_pauli", "FC St. Pauli", "football_data", "St Pauli", "D1"),
    ("ger_st_pauli", "FC St. Pauli", "understat", "St. Pauli", "D1"),
    # I1
    ("ita_ac_milan", "AC Milan", "football_data", "Milan", "I1"),
    ("ita_ac_milan", "AC Milan", "understat", "AC Milan", "I1"),
    ("ita_inter_milan", "Inter Milan", "football_data", "Inter", "I1"),
    ("ita_inter_milan", "Inter Milan", "understat", "Inter", "I1"),
    ("ita_parma", "Parma Calcio", "football_data", "Parma", "I1"),
    ("ita_parma", "Parma Calcio", "understat", "Parma Calcio 1913", "I1"),
    # F1
    ("fra_psg", "Paris Saint-Germain", "football_data", "Paris SG", "F1"),
    ("fra_psg", "Paris Saint-Germain", "understat", "Paris Saint Germain", "F1"),
    ("fra_saint_etienne", "AS Saint-Etienne", "football_data", "St Etienne", "F1"),
    ("fra_saint_etienne", "AS Saint-Etienne", "understat", "Saint-Etienne", "F1"),
    ("fra_clermont", "Clermont Foot", "football_data", "Clermont", "F1"),
    ("fra_clermont", "Clermont Foot", "understat", "Clermont Foot", "F1"),
    # I2 (Italy Serie B — key abbreviated / accented club aliases)
    ("ita_sudtirol", "FC Sudtirol", "football_data", "Sudtirol", "I2"),
    ("ita_sudtirol", "FC Sudtirol", "oddspapi", "FC Südtirol", "I2"),
    ("ita_spal", "SPAL", "football_data", "Spal", "I2"),
    ("ita_spal", "SPAL", "oddspapi", "SPAL", "I2"),
    ("ita_juve_stabia", "SS Juve Stabia", "football_data", "Juve Stabia", "I2"),
    ("ita_juve_stabia", "SS Juve Stabia", "oddspapi", "SS Juve Stabia", "I2"),
    ("ita_reggiana", "AC Reggiana 1919", "football_data", "Reggiana", "I2"),
    ("ita_reggiana", "AC Reggiana 1919", "oddspapi", "AC Reggiana 1919", "I2"),
    ("ita_catanzaro", "US Catanzaro", "football_data", "Catanzaro", "I2"),
    ("ita_catanzaro", "US Catanzaro", "oddspapi", "US Catanzaro 1929", "I2"),
    ("ita_carrarese", "Carrarese Calcio", "football_data", "Carrarese", "I2"),
    ("ita_carrarese", "Carrarese Calcio", "oddspapi", "Carrarese Calcio 1908", "I2"),
    ("ita_mantova", "Mantova 1911", "football_data", "Mantova", "I2"),
    ("ita_mantova", "Mantova 1911", "oddspapi", "Mantova 1911", "I2"),
    ("ita_pescara", "Delfino Pescara", "football_data", "Pescara", "I2"),
    ("ita_pescara", "Delfino Pescara", "oddspapi", "Delfino Pescara 1936", "I2"),
    ("ita_virtus_entella", "Virtus Entella", "football_data", "Virtus Entella", "I2"),
    ("ita_virtus_entella", "Virtus Entella", "api_football", "Entella", "I2"),
    # E2 (England League One — key Football-Data abbreviations vs full provider club names)
    ("e2_bristol_rvs", "Bristol Rovers", "football_data", "Bristol Rvs", "E2"),
    ("e2_bristol_rvs", "Bristol Rovers", "oddspapi", "Bristol Rovers", "E2"),
    ("e2_peterboro", "Peterborough United", "football_data", "Peterboro", "E2"),
    ("e2_peterboro", "Peterborough United", "oddspapi", "Peterborough United", "E2"),
    ("e2_sheffield_weds", "Sheffield Wednesday", "football_data", "Sheffield Weds", "E2"),
    ("e2_sheffield_weds", "Sheffield Wednesday", "oddspapi", "Sheffield Wednesday", "E2"),
    ("e2_bolton", "Bolton Wanderers", "football_data", "Bolton", "E2"),
    ("e2_bolton", "Bolton Wanderers", "oddspapi", "Bolton Wanderers", "E2"),
    ("e2_wycombe", "Wycombe Wanderers", "football_data", "Wycombe", "E2"),
    ("e2_wycombe", "Wycombe Wanderers", "oddspapi", "Wycombe Wanderers", "E2"),
    ("e2_stockport", "Stockport County", "football_data", "Stockport", "E2"),
    ("e2_stockport", "Stockport County", "oddspapi", "Stockport County", "E2"),
    ("e2_huddersfield", "Huddersfield Town", "football_data", "Huddersfield", "E2"),
    ("e2_huddersfield", "Huddersfield Town", "oddspapi", "Huddersfield Town", "E2"),
    ("e2_birmingham", "Birmingham City", "football_data", "Birmingham", "E2"),
    ("e2_birmingham", "Birmingham City", "oddspapi", "Birmingham City", "E2"),
    ("e2_milton_keynes_dons", "Milton Keynes Dons", "football_data", "Milton Keynes Dons", "E2"),
    ("e2_milton_keynes_dons", "Milton Keynes Dons", "oddspapi", "MK Dons", "E2"),
    ("e2_burton", "Burton Albion", "football_data", "Burton", "E2"),
    ("e2_burton", "Burton Albion", "oddspapi", "Burton Albion", "E2"),
    ("e2_charlton", "Charlton Athletic", "football_data", "Charlton", "E2"),
    ("e2_charlton", "Charlton Athletic", "oddspapi", "Charlton Athletic", "E2"),
    ("e2_wigan", "Wigan Athletic", "football_data", "Wigan", "E2"),
    ("e2_wigan", "Wigan Athletic", "oddspapi", "Wigan Athletic", "E2"),
    # G1 (Greece Super League — key transliteration / provider variants)
    ("gre_olympiakos", "Olympiacos", "football_data", "Olympiakos", "G1"),
    ("gre_olympiakos", "Olympiacos", "oddspapi", "Olympiacos Piraeus", "G1"),
    ("gre_aek", "AEK Athens", "football_data", "AEK", "G1"),
    ("gre_aek", "AEK Athens", "oddspapi", "AEK Athens", "G1"),
    ("gre_paok", "PAOK Thessaloniki", "football_data", "PAOK", "G1"),
    ("gre_paok", "PAOK Thessaloniki", "oddspapi", "PAOK Thessaloniki", "G1"),
    ("gre_aris", "Aris Thessaloniki", "football_data", "Aris", "G1"),
    ("gre_aris", "Aris Thessaloniki", "oddspapi", "Aris Thessaloniki", "G1"),
    ("gre_atromitos", "Atromitos Athens", "football_data", "Atromitos", "G1"),
    ("gre_atromitos", "Atromitos Athens", "oddspapi", "Atromitos Athinon", "G1"),
    ("gre_asteras_tripolis", "Asteras Tripolis", "football_data", "Asteras Tripolis", "G1"),
    ("gre_asteras_tripolis", "Asteras Tripolis", "oddspapi", "Asteras Aktor", "G1"),
    ("gre_ofi_crete", "OFI Crete", "football_data", "OFI Crete", "G1"),
    ("gre_ofi_crete", "OFI Crete", "api_football", "OFI Heraklion", "G1"),
    ("gre_volos", "Volos NFC", "football_data", "Volos NFC", "G1"),
    ("gre_volos", "Volos NFC", "oddspapi", "Volos NPS", "G1"),
    ("gre_larisa", "AE Larisa", "football_data", "Larisa", "G1"),
    ("gre_larisa", "AE Larisa", "oddspapi", "AEL Larissa", "G1"),
    ("gre_panetolikos", "Panetolikos", "football_data", "Panetolikos", "G1"),
    ("gre_panetolikos", "Panetolikos", "api_football", "Panaitolikos", "G1"),
]


def normalize_team_name(name: str) -> str:
    """Fold accents to ASCII, lowercase, strip common club affixes & punctuation."""
    nfkd = unicodedata.normalize("NFKD", name or "")
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()
    ascii_str = ascii_str.replace("'", " ").replace(".", " ").replace("-", " ")
    cleaned = _AFFIX_RE.sub(" ", ascii_str)
    tokens = _NON_ALNUM_RE.sub(" ", cleaned).strip()
    return tokens or _NON_ALNUM_RE.sub(" ", ascii_str).strip()


def make_fallback_team_id(league_code: str, raw_name: str) -> str:
    prefix = LEAGUE_COUNTRY_PREFIX.get(league_code.upper(), league_code.lower())
    slug = _NON_ALNUM_RE.sub("_", normalize_team_name(raw_name)).strip("_")
    return f"{prefix}_{slug or 'unknown'}"


def _similarity(a: str, b: str) -> float:
    try:
        from rapidfuzz import fuzz  # type: ignore

        return float(fuzz.WRatio(a, b)) / 100.0
    except ImportError:
        return SequenceMatcher(None, a, b).ratio()


@dataclass(frozen=True)
class TeamResolution:
    canonical_team_id: str
    canonical_name: str
    match_method: str  # 'exact' | 'normalized' | 'fuzzy' | 'unresolved_fallback'
    score: float


class TeamMatcher:
    """Deterministic team resolver backed by `archive.team_aliases` + normalized/fuzzy fallback."""

    def __init__(
        self,
        aliases: Optional[List[Tuple[str, str, str, str, str]]] = None,
        fuzzy_threshold: float = 0.86,
    ):
        self.fuzzy_threshold = fuzzy_threshold
        self._exact: Dict[Tuple[str, str, str], Tuple[str, str]] = {}
        self._by_league_norm: Dict[Tuple[str, str], Tuple[str, str]] = {}
        self._league_candidates: Dict[str, Dict[str, Tuple[str, str]]] = {}
        self._unresolved: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

        seed_rows = aliases if aliases is not None else DEFAULT_ALIAS_SEEDS
        for cid, cname, source, src_name, lg in seed_rows:
            self.register_alias(cid, cname, source, src_name, lg)

    @classmethod
    def from_database(cls, conn: Any, fuzzy_threshold: float = 0.86) -> "TeamMatcher":
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT canonical_team_id, canonical_name, source, source_team_name, league_code
                FROM archive.team_aliases;
                """
            )
            rows = cur.fetchall()
        # Merge DB rows with embedded defaults so DB overrides/extends cleanly
        combined = list(DEFAULT_ALIAS_SEEDS) + [tuple(r) for r in rows]
        return cls(aliases=combined, fuzzy_threshold=fuzzy_threshold)

    def register_alias(
        self,
        canonical_team_id: str,
        canonical_name: str,
        source: str,
        source_team_name: str,
        league_code: str,
    ) -> None:
        lg = league_code.upper()
        src = source.lower()
        key = (src, source_team_name.strip().lower(), lg)
        self._exact[key] = (canonical_team_id, canonical_name)

        norm_src = normalize_team_name(source_team_name)
        norm_can = normalize_team_name(canonical_name)
        self._by_league_norm[(lg, norm_src)] = (canonical_team_id, canonical_name)
        self._by_league_norm[(lg, norm_can)] = (canonical_team_id, canonical_name)

        self._league_candidates.setdefault(lg, {})[norm_src] = (canonical_team_id, canonical_name)
        self._league_candidates[lg][norm_can] = (canonical_team_id, canonical_name)

    def resolve(self, source: str, raw_name: str, league_code: str) -> TeamResolution:
        lg = league_code.upper()
        src = source.lower()
        clean_raw = (raw_name or "").strip()

        # 1. Exact dictionary lookup
        exact_hit = self._exact.get((src, clean_raw.lower(), lg))
        if exact_hit:
            return TeamResolution(exact_hit[0], exact_hit[1], "exact", 1.0)

        # 2. Normalized string lookup within league (cross-source canonical bridge)
        norm_raw = normalize_team_name(clean_raw)
        norm_hit = self._by_league_norm.get((lg, norm_raw))
        if norm_hit:
            return TeamResolution(norm_hit[0], norm_hit[1], "normalized", 0.99)

        # 3. Fuzzy fallback within league
        candidates = self._league_candidates.get(lg, {})
        best_score = 0.0
        best_target: Optional[Tuple[str, str]] = None
        for cand_norm, target in candidates.items():
            sim = _similarity(norm_raw, cand_norm)
            if sim > best_score:
                best_score = sim
                best_target = target

        if best_target and best_score >= self.fuzzy_threshold:
            logger.debug(
                "Fuzzy matched (%s, %s, %r) -> %s (score=%.3f)",
                src,
                lg,
                clean_raw,
                best_target[0],
                best_score,
            )
            return TeamResolution(best_target[0], best_target[1], "fuzzy", round(best_score, 4))

        # 4. Unresolved -> record in queue and emit deterministic fallback slug
        fallback_id = make_fallback_team_id(lg, clean_raw)
        ukey = (src, lg, clean_raw)
        if ukey not in self._unresolved:
            self._unresolved[ukey] = {
                "source": src,
                "league_code": lg,
                "source_team_name": clean_raw,
                "suggested_id": best_target[0] if best_target else fallback_id,
                "suggested_name": best_target[1] if best_target else clean_raw,
                "similarity_score": round(best_score, 4) if best_target else 0.0,
            }
        return TeamResolution(fallback_id, clean_raw, "unresolved_fallback", round(best_score, 4))

    def get_unresolved_aliases(self) -> List[Dict[str, Any]]:
        return sorted(
            self._unresolved.values(),
            key=lambda x: (x["league_code"], x["source"], x["source_team_name"]),
        )
