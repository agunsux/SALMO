"""
SALMO / HandicapLab — Deterministic Team Alias Matcher & Unresolved Queue.

Resolution hierarchy:
1. Exact match in `(source, source_team_name, league_code)` table/dictionary.
2. Unambiguous normalized alias within the same league.
3. Unresolved alias queue: recorded cleanly for `cli.py export-unmapped` while
   emitting a deterministic fallback canonical ID so pipelines never silently drop rows.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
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
    "E3": "eng",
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
    "AUT": "aut",
    "DNK": "dnk",
    "JPN": "jpn",
    "POL": "pol",
    "SWZ": "swz",
    "BRA": "bra",
    "USA": "usa",
    "SWE": "swe",
    "NOR": "nor",
}

# Built-in seed mappings matching 20261128000001_create_archive_schema.sql for offline / test use
DEFAULT_ALIAS_SEEDS: List[Tuple[str, str, str, str, str]] = [
    *[(f"phase105_{league}_{index}", canonical, source, alias, league)
      for league, entries in {
          "E1": [("Swansea City", "Swansea"), ("West Bromwich Albion", "West Brom"),
                 ("Stoke City", "Stoke"), ("Queens Park Rangers", "QPR"),
                 ("West Ham United", "West Ham"), ("Preston North End", "Preston"),
                 ("Charlton Athletic", "Charlton"), ("Blackburn Rovers", "Blackburn"),
                 ("Derby County", "Derby")],
          "I1": [("Atalanta BC", "Atalanta")],
          "D1": [("Hamburger SV", "Hamburg"), ("FC Schalke 04", "Schalke 04")],
          "E2": [("Plymouth Argyle", "Plymouth")],
          "E0": [("Coventry City", "Coventry")],
      }.items() for index, (canonical, short) in enumerate(entries)
      for source in ("football_data", "oddspapi", "the_odds_api")
      for alias in (canonical, short)],
    *[("tur_erzurumspor", "Erzurumspor FK", source, alias, "T1")
      for source in ("football_data", "oddspapi", "the_odds_api")
      for alias in ("Erzurum BB", "BB Erzurumspor", "Erzurumspor", "Erzurumspor FK")],
    # (canonical_team_id, canonical_name, source, source_team_name, league_code)
    # E3: explicit source names, kept in sync with 20261211000008_seed_e3_team_aliases.sql.
    ("e3_afc_wimbledon", "AFC Wimbledon", "football_data", "AFC Wimbledon", "E3"),
    ("e3_afc_wimbledon", "AFC Wimbledon", "oddspapi", "AFC Wimbledon", "E3"),
    ("e3_afc_wimbledon", "AFC Wimbledon", "the_odds_api", "AFC Wimbledon", "E3"),
    ("e3_accrington", "Accrington Stanley", "football_data", "Accrington", "E3"),
    ("e3_accrington", "Accrington Stanley", "oddspapi", "Accrington Stanley", "E3"),
    ("e3_accrington", "Accrington Stanley", "the_odds_api", "Accrington Stanley", "E3"),
    ("e3_barnet", "Barnet", "football_data", "Barnet", "E3"),
    ("e3_barnet", "Barnet", "oddspapi", "Barnet", "E3"),
    ("e3_barnet", "Barnet", "the_odds_api", "Barnet", "E3"),
    ("e3_barrow", "Barrow", "football_data", "Barrow", "E3"),
    ("e3_barrow", "Barrow", "oddspapi", "Barrow", "E3"),
    ("e3_barrow", "Barrow", "the_odds_api", "Barrow", "E3"),
    ("e3_barrow", "Barrow", "oddspapi", "Barrow AFC", "E3"),
    ("e3_barrow", "Barrow", "the_odds_api", "Barrow AFC", "E3"),
    ("e3_bradford", "Bradford City", "football_data", "Bradford", "E3"),
    ("e3_bradford", "Bradford City", "oddspapi", "Bradford City", "E3"),
    ("e3_bradford", "Bradford City", "the_odds_api", "Bradford City", "E3"),
    ("e3_bristol_rvs", "Bristol Rovers", "football_data", "Bristol Rvs", "E3"),
    ("e3_bristol_rvs", "Bristol Rovers", "oddspapi", "Bristol Rovers", "E3"),
    ("e3_bristol_rvs", "Bristol Rovers", "the_odds_api", "Bristol Rovers", "E3"),
    ("e3_bromley", "Bromley", "football_data", "Bromley", "E3"),
    ("e3_bromley", "Bromley", "oddspapi", "Bromley", "E3"),
    ("e3_bromley", "Bromley", "the_odds_api", "Bromley", "E3"),
    ("e3_cambridge", "Cambridge United", "football_data", "Cambridge", "E3"),
    ("e3_cambridge", "Cambridge United", "oddspapi", "Cambridge United", "E3"),
    ("e3_cambridge", "Cambridge United", "the_odds_api", "Cambridge United", "E3"),
    ("e3_carlisle", "Carlisle United", "football_data", "Carlisle", "E3"),
    ("e3_carlisle", "Carlisle United", "oddspapi", "Carlisle United", "E3"),
    ("e3_carlisle", "Carlisle United", "the_odds_api", "Carlisle United", "E3"),
    ("e3_cheltenham", "Cheltenham Town", "football_data", "Cheltenham", "E3"),
    ("e3_cheltenham", "Cheltenham Town", "oddspapi", "Cheltenham Town", "E3"),
    ("e3_cheltenham", "Cheltenham Town", "the_odds_api", "Cheltenham Town", "E3"),
    ("e3_chesterfield", "Chesterfield", "football_data", "Chesterfield", "E3"),
    ("e3_chesterfield", "Chesterfield", "oddspapi", "Chesterfield", "E3"),
    ("e3_chesterfield", "Chesterfield", "the_odds_api", "Chesterfield", "E3"),
    ("e3_colchester", "Colchester United", "football_data", "Colchester", "E3"),
    ("e3_colchester", "Colchester United", "oddspapi", "Colchester United", "E3"),
    ("e3_colchester", "Colchester United", "the_odds_api", "Colchester United", "E3"),
    ("e3_crawley_town", "Crawley Town", "football_data", "Crawley Town", "E3"),
    ("e3_crawley_town", "Crawley Town", "oddspapi", "Crawley Town", "E3"),
    ("e3_crawley_town", "Crawley Town", "the_odds_api", "Crawley Town", "E3"),
    ("e3_crewe", "Crewe Alexandra", "football_data", "Crewe", "E3"),
    ("e3_crewe", "Crewe Alexandra", "oddspapi", "Crewe Alexandra", "E3"),
    ("e3_crewe", "Crewe Alexandra", "the_odds_api", "Crewe Alexandra", "E3"),
    ("e3_doncaster", "Doncaster Rovers", "football_data", "Doncaster", "E3"),
    ("e3_doncaster", "Doncaster Rovers", "oddspapi", "Doncaster Rovers", "E3"),
    ("e3_doncaster", "Doncaster Rovers", "the_odds_api", "Doncaster Rovers", "E3"),
    ("e3_exeter", "Exeter City", "football_data", "Exeter", "E3"),
    ("e3_exeter", "Exeter City", "oddspapi", "Exeter City", "E3"),
    ("e3_exeter", "Exeter City", "the_odds_api", "Exeter City", "E3"),
    ("e3_fleetwood_town", "Fleetwood Town", "football_data", "Fleetwood Town", "E3"),
    ("e3_fleetwood_town", "Fleetwood Town", "oddspapi", "Fleetwood Town", "E3"),
    ("e3_fleetwood_town", "Fleetwood Town", "the_odds_api", "Fleetwood Town", "E3"),
    ("e3_forest_green", "Forest Green Rovers", "football_data", "Forest Green", "E3"),
    ("e3_forest_green", "Forest Green Rovers", "oddspapi", "Forest Green Rovers", "E3"),
    ("e3_forest_green", "Forest Green Rovers", "the_odds_api", "Forest Green Rovers", "E3"),
    ("e3_gillingham", "Gillingham", "football_data", "Gillingham", "E3"),
    ("e3_gillingham", "Gillingham", "oddspapi", "Gillingham", "E3"),
    ("e3_gillingham", "Gillingham", "the_odds_api", "Gillingham", "E3"),
    ("e3_grimsby", "Grimsby Town", "football_data", "Grimsby", "E3"),
    ("e3_grimsby", "Grimsby Town", "oddspapi", "Grimsby Town", "E3"),
    ("e3_grimsby", "Grimsby Town", "the_odds_api", "Grimsby Town", "E3"),
    ("e3_harrogate", "Harrogate Town", "football_data", "Harrogate", "E3"),
    ("e3_harrogate", "Harrogate Town", "oddspapi", "Harrogate Town", "E3"),
    ("e3_harrogate", "Harrogate Town", "the_odds_api", "Harrogate Town", "E3"),
    ("e3_harrogate", "Harrogate Town", "oddspapi", "Harrogate Town AFC", "E3"),
    ("e3_harrogate", "Harrogate Town", "the_odds_api", "Harrogate Town AFC", "E3"),
    ("e3_hartlepool", "Hartlepool United", "football_data", "Hartlepool", "E3"),
    ("e3_hartlepool", "Hartlepool United", "oddspapi", "Hartlepool United", "E3"),
    ("e3_hartlepool", "Hartlepool United", "the_odds_api", "Hartlepool United", "E3"),
    ("e3_leyton_orient", "Leyton Orient", "football_data", "Leyton Orient", "E3"),
    ("e3_leyton_orient", "Leyton Orient", "oddspapi", "Leyton Orient", "E3"),
    ("e3_leyton_orient", "Leyton Orient", "the_odds_api", "Leyton Orient", "E3"),
    ("e3_mansfield", "Mansfield Town", "football_data", "Mansfield", "E3"),
    ("e3_mansfield", "Mansfield Town", "oddspapi", "Mansfield Town", "E3"),
    ("e3_mansfield", "Mansfield Town", "the_odds_api", "Mansfield Town", "E3"),
    ("e3_milton_keynes_dons", "Milton Keynes Dons", "football_data", "Milton Keynes Dons", "E3"),
    ("e3_milton_keynes_dons", "Milton Keynes Dons", "oddspapi", "Milton Keynes Dons", "E3"),
    ("e3_milton_keynes_dons", "Milton Keynes Dons", "the_odds_api", "Milton Keynes Dons", "E3"),
    ("e3_milton_keynes_dons", "Milton Keynes Dons", "oddspapi", "MK Dons", "E3"),
    ("e3_milton_keynes_dons", "Milton Keynes Dons", "the_odds_api", "MK Dons", "E3"),
    ("e3_morecambe", "Morecambe", "football_data", "Morecambe", "E3"),
    ("e3_morecambe", "Morecambe", "oddspapi", "Morecambe", "E3"),
    ("e3_morecambe", "Morecambe", "the_odds_api", "Morecambe", "E3"),
    ("e3_newport_county", "Newport County", "football_data", "Newport County", "E3"),
    ("e3_newport_county", "Newport County", "oddspapi", "Newport County", "E3"),
    ("e3_newport_county", "Newport County", "the_odds_api", "Newport County", "E3"),
    ("e3_newport_county", "Newport County", "oddspapi", "Newport County AFC", "E3"),
    ("e3_newport_county", "Newport County", "the_odds_api", "Newport County AFC", "E3"),
    ("e3_northampton", "Northampton Town", "football_data", "Northampton", "E3"),
    ("e3_northampton", "Northampton Town", "oddspapi", "Northampton Town", "E3"),
    ("e3_northampton", "Northampton Town", "the_odds_api", "Northampton Town", "E3"),
    ("e3_notts_county", "Notts County", "football_data", "Notts County", "E3"),
    ("e3_notts_county", "Notts County", "oddspapi", "Notts County", "E3"),
    ("e3_notts_county", "Notts County", "the_odds_api", "Notts County", "E3"),
    ("e3_oldham", "Oldham Athletic", "football_data", "Oldham", "E3"),
    ("e3_oldham", "Oldham Athletic", "oddspapi", "Oldham Athletic", "E3"),
    ("e3_oldham", "Oldham Athletic", "the_odds_api", "Oldham Athletic", "E3"),
    ("e3_port_vale", "Port Vale", "football_data", "Port Vale", "E3"),
    ("e3_port_vale", "Port Vale", "oddspapi", "Port Vale", "E3"),
    ("e3_port_vale", "Port Vale", "the_odds_api", "Port Vale", "E3"),
    ("e3_rochdale", "Rochdale", "football_data", "Rochdale", "E3"),
    ("e3_rochdale", "Rochdale", "oddspapi", "Rochdale", "E3"),
    ("e3_rochdale", "Rochdale", "the_odds_api", "Rochdale", "E3"),
    ("e3_rotherham", "Rotherham United", "football_data", "Rotherham", "E3"),
    ("e3_rotherham", "Rotherham United", "oddspapi", "Rotherham United", "E3"),
    ("e3_rotherham", "Rotherham United", "the_odds_api", "Rotherham United", "E3"),
    ("e3_salford", "Salford City", "football_data", "Salford", "E3"),
    ("e3_salford", "Salford City", "oddspapi", "Salford City", "E3"),
    ("e3_salford", "Salford City", "the_odds_api", "Salford City", "E3"),
    ("e3_scunthorpe", "Scunthorpe United", "football_data", "Scunthorpe", "E3"),
    ("e3_scunthorpe", "Scunthorpe United", "oddspapi", "Scunthorpe United", "E3"),
    ("e3_scunthorpe", "Scunthorpe United", "the_odds_api", "Scunthorpe United", "E3"),
    ("e3_shrewsbury", "Shrewsbury Town", "football_data", "Shrewsbury", "E3"),
    ("e3_shrewsbury", "Shrewsbury Town", "oddspapi", "Shrewsbury Town", "E3"),
    ("e3_shrewsbury", "Shrewsbury Town", "the_odds_api", "Shrewsbury Town", "E3"),
    ("e3_stevenage", "Stevenage", "football_data", "Stevenage", "E3"),
    ("e3_stevenage", "Stevenage", "oddspapi", "Stevenage", "E3"),
    ("e3_stevenage", "Stevenage", "the_odds_api", "Stevenage", "E3"),
    ("e3_stevenage", "Stevenage", "oddspapi", "Stevenage FC", "E3"),
    ("e3_stevenage", "Stevenage", "the_odds_api", "Stevenage FC", "E3"),
    ("e3_stockport", "Stockport County", "football_data", "Stockport", "E3"),
    ("e3_stockport", "Stockport County", "oddspapi", "Stockport County", "E3"),
    ("e3_stockport", "Stockport County", "the_odds_api", "Stockport County", "E3"),
    ("e3_sutton", "Sutton United", "football_data", "Sutton", "E3"),
    ("e3_sutton", "Sutton United", "oddspapi", "Sutton United", "E3"),
    ("e3_sutton", "Sutton United", "the_odds_api", "Sutton United", "E3"),
    ("e3_swindon", "Swindon Town", "football_data", "Swindon", "E3"),
    ("e3_swindon", "Swindon Town", "oddspapi", "Swindon Town", "E3"),
    ("e3_swindon", "Swindon Town", "the_odds_api", "Swindon Town", "E3"),
    ("e3_tranmere", "Tranmere Rovers", "football_data", "Tranmere", "E3"),
    ("e3_tranmere", "Tranmere Rovers", "oddspapi", "Tranmere Rovers", "E3"),
    ("e3_tranmere", "Tranmere Rovers", "the_odds_api", "Tranmere Rovers", "E3"),
    ("e3_walsall", "Walsall", "football_data", "Walsall", "E3"),
    ("e3_walsall", "Walsall", "oddspapi", "Walsall", "E3"),
    ("e3_walsall", "Walsall", "the_odds_api", "Walsall", "E3"),
    ("e3_wrexham", "Wrexham", "football_data", "Wrexham", "E3"),
    ("e3_wrexham", "Wrexham", "oddspapi", "Wrexham", "E3"),
    ("e3_wrexham", "Wrexham", "the_odds_api", "Wrexham", "E3"),
    ("e3_wrexham", "Wrexham", "oddspapi", "Wrexham AFC", "E3"),
    ("e3_wrexham", "Wrexham", "the_odds_api", "Wrexham AFC", "E3"),
    ("e3_york", "York City", "football_data", "York", "E3"),
    ("e3_york", "York City", "oddspapi", "York City", "E3"),
    ("e3_york", "York City", "the_odds_api", "York City", "E3"),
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
    # Phase 8B aliases are mirrored by 20261211000009_fix_i1_cagliari_archive_aliases.sql.
    *[
        (cid, full, source, alias, league)
        for cid, full, short in (
            ("ita_cagliari", "Cagliari Calcio", "Cagliari"),
            ("ita_venezia", "Venezia FC", "Venezia"),
        )
        for league in ("I1", "I2")
        for source in ("football_data", "oddspapi", "the_odds_api")
        for alias in (short, full)
    ],
    ("ita_cagliari", "Cagliari Calcio", "understat", "Cagliari", "I1"),
    ("ita_venezia", "Venezia FC", "understat", "Venezia", "I1"),
    ("ita_inter_milan", "Inter Milan", "oddspapi", "Inter Milan", "I1"),
    ("ita_inter_milan", "Inter Milan", "oddspapi", "FC Internazionale Milano", "I1"),
    ("ita_inter_milan", "Inter Milan", "the_odds_api", "Inter Milan", "I1"),
    ("ita_brescia", "Brescia Calcio", "football_data", "Brescia", "I1"),
    ("ita_chievo", "Chievo Verona", "football_data", "Chievo", "I1"),
    ("ita_spal", "SPAL", "football_data", "Spal", "I1"),
    ("tur_besiktas", "Besiktas", "football_data", "Besiktas", "T1"),
    ("tur_besiktas", "Besiktas", "the_odds_api", "Beşiktaş JK", "T1"),
    ("tur_galatasaray", "Galatasaray", "football_data", "Galatasaray", "T1"),
    ("tur_galatasaray", "Galatasaray", "the_odds_api", "Galatasaray SK", "T1"),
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
    # Batch-3 key provider aliases mirrored with 20261220000002 & 20261220000003 SQL migrations
    *[
        (cid, canonical, source, alias, league)
        for league, cid, canonical, aliases in (
            ("AUT", "aut_salzburg", "Red Bull Salzburg", ("Salzburg", "Red Bull Salzburg", "FC Red Bull Salzburg")),
            ("AUT", "aut_sturm_graz", "SK Sturm Graz", ("Sturm Graz", "SK Sturm Graz")),
            ("AUT", "aut_rapid_wien", "SK Rapid Wien", ("SK Rapid", "SK Rapid Wien", "Rapid Vienna")),
            ("AUT", "aut_austria_vienna", "FK Austria Wien", ("Austria Vienna", "FK Austria Wien")),
            ("AUT", "aut_lask", "LASK", ("LASK", "LASK Linz")),
            ("DNK", "dnk_fc_copenhagen", "FC Copenhagen", ("FC Copenhagen", "F.C. Copenhagen", "FC København")),
            ("DNK", "dnk_midtjylland", "FC Midtjylland", ("Midtjylland", "FC Midtjylland")),
            ("DNK", "dnk_brondby", "Brondby IF", ("Brondby", "Brondby IF", "Brøndby IF")),
            ("DNK", "dnk_nordsjaelland", "FC Nordsjaelland", ("Nordsjaelland", "FC Nordsjaelland", "FC Nordsjælland")),
            ("DNK", "dnk_aarhus", "AGF Aarhus", ("Aarhus", "AGF Aarhus", "AGF")),
            ("JPN", "jpn_vissel_kobe", "Vissel Kobe", ("Vissel Kobe",)),
            ("JPN", "jpn_kawasaki_frontale", "Kawasaki Frontale", ("Kawasaki Frontale",)),
            ("JPN", "jpn_yokohama_f_marinos", "Yokohama F. Marinos", ("Yokohama F. Marinos",)),
            ("JPN", "jpn_urawa_reds", "Urawa Red Diamonds", ("Urawa Reds", "Urawa Red Diamonds")),
            ("JPN", "jpn_machida_zelvia", "FC Machida Zelvia", ("Machida", "FC Machida Zelvia", "Machida Zelvia")),
            ("POL", "pol_gornik_zabrze", "Gornik Zabrze", ("Gornik Z.", "Gornik Zabrze", "Górnik Zabrze")),
            ("POL", "pol_legia_warsaw", "Legia Warsaw", ("Legia", "Legia Warsaw", "Legia Warszawa")),
            ("POL", "pol_lech_poznan", "Lech Poznan", ("Lech Poznan", "Lech Poznań")),
            ("POL", "pol_rakow_czestochowa", "Rakow Czestochowa", ("Rakow", "Rakow Czestochowa", "Raków Częstochowa")),
            ("POL", "pol_jagiellonia", "Jagiellonia Bialystok", ("Jagiellonia", "Jagiellonia Bialystok", "Jagiellonia Białystok")),
            ("SWZ", "swz_young_boys", "BSC Young Boys", ("Young Boys", "BSC Young Boys")),
            ("SWZ", "swz_basel", "FC Basel", ("Basel", "FC Basel", "FC Basel 1893")),
            ("SWZ", "swz_zurich", "FC Zurich", ("Zurich", "FC Zurich", "FC Zürich")),
            ("SWZ", "swz_st_gallen", "FC St. Gallen", ("St. Gallen", "FC St. Gallen", "FC St. Gallen 1879")),
            ("SWZ", "swz_grasshoppers", "Grasshopper Club Zurich", ("Grasshoppers", "Grasshopper Club Zurich", "Grasshopper Club Zürich")),
        )
        for source in ("football_data", "oddspapi", "the_odds_api")
        for alias in aliases
    ],
    # Summer /new/*.csv spelling variant unification (mirrored with 20261230000001_seed_summer_team_aliases.sql)
    ("nor_hamkam", "HamKam", "football_data", "Ham-Kam", "NOR"),
    ("nor_hamkam", "HamKam", "football_data", "HamKam", "NOR"),
]


def normalize_team_name(name: str) -> str:
    """Fold accents to ASCII, lowercase, strip common club affixes & punctuation."""
    nfkd = unicodedata.normalize("NFKD", name or "")
    ascii_str = "".join(ch for ch in nfkd if not unicodedata.combining(ch)).lower()
    ascii_str = ascii_str.replace("'", " ").replace(".", " ").replace("-", " ")
    cleaned = _AFFIX_RE.sub(" ", ascii_str)
    tokens = _NON_ALNUM_RE.sub(" ", cleaned).strip()
    tokens = tokens or _NON_ALNUM_RE.sub(" ", ascii_str).strip()
    if tokens in {"erzurum bb", "bb erzurumspor", "erzurumspor", "erzurumspor fk"}:
        return "erzurumspor"
    return tokens


def make_fallback_team_id(league_code: str, raw_name: str) -> str:
    prefix = LEAGUE_COUNTRY_PREFIX.get(league_code.upper(), league_code.lower())
    slug = _NON_ALNUM_RE.sub("_", normalize_team_name(raw_name)).strip("_")
    return f"{prefix}_{slug or 'unknown'}"


@dataclass(frozen=True)
class TeamResolution:
    canonical_team_id: str
    canonical_name: str
    match_method: str  # 'exact' | 'normalized' | 'unresolved_fallback'
    score: float


class TeamMatcher:
    """Resolve explicit aliases without guessing between similar club names."""

    def __init__(
        self,
        aliases: Optional[List[Tuple[str, str, str, str, str]]] = None,
    ):
        self._exact: Dict[Tuple[str, str, str], Tuple[str, str]] = {}
        self._by_league_norm: Dict[Tuple[str, str], Dict[str, str]] = {}
        self._unresolved: Dict[Tuple[str, str, str], Dict[str, Any]] = {}

        seed_rows = aliases if aliases is not None else DEFAULT_ALIAS_SEEDS
        for cid, cname, source, src_name, lg in seed_rows:
            self._exact[(source.lower(), src_name.strip().lower(), lg.upper())] = (cid, cname)
        for (_, src_name, lg), (cid, cname) in sorted(self._exact.items()):
            for name in (src_name, cname):
                normalized = normalize_team_name(name)
                if normalized:
                    self._by_league_norm.setdefault((lg, normalized), {}).setdefault(cid, cname)

    @classmethod
    def from_database(cls, conn: Any) -> "TeamMatcher":
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT canonical_team_id, canonical_name, source, source_team_name, league_code
                FROM archive.team_aliases
                ORDER BY source, source_team_name, league_code;
                """
            )
            rows = cur.fetchall()
        # Merge DB rows with embedded defaults so DB overrides/extends cleanly
        combined = list(DEFAULT_ALIAS_SEEDS) + [tuple(r) for r in rows]
        return cls(aliases=combined)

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
        hits = self._by_league_norm.get((lg, norm_raw), {})
        if len(hits) == 1:
            cid, cname = next(iter(hits.items()))
            return TeamResolution(cid, cname, "normalized", 0.99)

        # Unresolved -> record in queue and keep the fixture under a provisional ID.
        fallback_id = make_fallback_team_id(lg, clean_raw)
        ukey = (src, lg, clean_raw)
        if ukey not in self._unresolved:
            self._unresolved[ukey] = {
                "source": src,
                "league_code": lg,
                "source_team_name": clean_raw,
                "suggested_id": fallback_id,
                "suggested_name": clean_raw,
                "similarity_score": 0.0,
            }
        return TeamResolution(fallback_id, clean_raw, "unresolved_fallback", 0.0)

    def get_unresolved_aliases(self) -> List[Dict[str, Any]]:
        return sorted(
            self._unresolved.values(),
            key=lambda x: (x["league_code"], x["source"], x["source_team_name"]),
        )
