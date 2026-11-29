-- =============================================================================
-- SALMO / HandicapLab — Phase 1: Comprehensive Tier 1/Tier 2 Team Alias Seed
-- Migration: 20261129000004_seed_tier2_team_aliases.sql
-- Resolves all 84 unmapped aliases across B1, D1, E0, E1, F1, G1, N1, P1, SP1, T1
-- while keeping promoted/relegated clubs aligned to a single canonical_team_id
-- across E0 <-> E1 for unbroken Dynamic Elo and rolling feature continuity.
-- =============================================================================

BEGIN;

INSERT INTO archive.team_aliases (canonical_team_id, canonical_name, source, source_team_name, league_code)
VALUES
    -- -------------------- B1: Belgian Pro League --------------------
    ('bel_beveren', 'SK Beveren', 'football_data', 'Beveren', 'B1'),
    ('bel_lommel', 'Lommel SK', 'football_data', 'Lommel SK', 'B1'),
    ('bel_oostende', 'KV Oostende', 'football_data', 'Oostende', 'B1'),
    ('bel_seraing', 'RFC Seraing', 'football_data', 'Seraing', 'B1'),

    -- -------------------- D1: Bundesliga --------------------
    ('ger_elversberg', 'SV Elversberg', 'football_data', 'Elversberg', 'D1'),
    ('ger_elversberg', 'SV Elversberg', 'understat', 'Elversberg', 'D1'),
    ('ger_paderborn', 'SC Paderborn 07', 'football_data', 'Paderborn', 'D1'),
    ('ger_paderborn', 'SC Paderborn 07', 'understat', 'Paderborn', 'D1'),

    -- -------------------- E0: Premier League (promoted from E1, same canonical_team_id!) --------------------
    ('eng_coventry', 'Coventry City', 'football_data', 'Coventry', 'E0'),
    ('eng_coventry', 'Coventry City', 'understat', 'Coventry', 'E0'),
    ('eng_hull', 'Hull City', 'football_data', 'Hull', 'E0'),
    ('eng_hull', 'Hull City', 'understat', 'Hull', 'E0'),

    -- -------------------- E1: English Championship (incl. relegated E0 clubs sharing canonical_team_id!) --------------------
    ('eng_barnsley', 'Barnsley', 'football_data', 'Barnsley', 'E1'),
    ('eng_blackpool', 'Blackpool', 'football_data', 'Blackpool', 'E1'),
    ('eng_bolton', 'Bolton Wanderers', 'football_data', 'Bolton', 'E1'),
    ('eng_bournemouth', 'Bournemouth', 'football_data', 'Bournemouth', 'E1'),
    ('eng_fulham', 'Fulham', 'football_data', 'Fulham', 'E1'),
    ('eng_lincoln', 'Lincoln City', 'football_data', 'Lincoln', 'E1'),
    ('eng_nottingham_forest', 'Nottingham Forest', 'football_data', 'Nott''m Forest', 'E1'),
    ('eng_peterborough', 'Peterborough United', 'football_data', 'Peterboro', 'E1'),
    ('eng_reading', 'Reading', 'football_data', 'Reading', 'E1'),
    ('eng_west_ham', 'West Ham United', 'football_data', 'West Ham', 'E1'),
    ('eng_wigan', 'Wigan Athletic', 'football_data', 'Wigan', 'E1'),
    ('eng_wolverhampton', 'Wolverhampton Wanderers', 'football_data', 'Wolves', 'E1'),

    -- -------------------- F1: Ligue 1 --------------------
    ('fra_le_mans', 'Le Mans FC', 'football_data', 'Le Mans', 'F1'),
    ('fra_le_mans', 'Le Mans FC', 'understat', 'Le Mans', 'F1'),

    -- -------------------- G1: Super League Greece --------------------
    ('gre_aek', 'AEK Athens', 'football_data', 'AEK', 'G1'),
    ('gre_apollon_smyrnis', 'Apollon Smyrnis', 'football_data', 'Apollon', 'G1'),
    ('gre_aris', 'Aris Thessaloniki', 'football_data', 'Aris', 'G1'),
    ('gre_asteras_tripolis', 'Asteras Tripolis', 'football_data', 'Asteras Tripolis', 'G1'),
    ('gre_athens_kallithea', 'Athens Kallithea', 'football_data', 'Athens Kallithea', 'G1'),
    ('gre_atromitos', 'Atromitos Athens', 'football_data', 'Atromitos', 'G1'),
    ('gre_pas_giannina', 'PAS Giannina', 'football_data', 'Giannina', 'G1'),
    ('gre_ionikos', 'Ionikos Nikeas', 'football_data', 'Ionikos', 'G1'),
    ('gre_iraklis', 'Iraklis Thessaloniki', 'football_data', 'Iraklis', 'G1'),
    ('gre_kalamata', 'Kalamata FC', 'football_data', 'Kalamata', 'G1'),
    ('gre_kifisia', 'AE Kifisia', 'football_data', 'Kifisia', 'G1'),
    ('gre_lamia', 'PAS Lamia', 'football_data', 'Lamia', 'G1'),
    ('gre_larisa', 'AE Larisa', 'football_data', 'Larisa', 'G1'),
    ('gre_levadeiakos', 'Levadiakos', 'football_data', 'Levadeiakos', 'G1'),
    ('gre_ofi_crete', 'OFI Crete', 'football_data', 'OFI Crete', 'G1'),
    ('gre_olympiakos', 'Olympiacos', 'football_data', 'Olympiakos', 'G1'),
    ('gre_panathinaikos', 'Panathinaikos', 'football_data', 'Panathinaikos', 'G1'),
    ('gre_panetolikos', 'Panetolikos', 'football_data', 'Panetolikos', 'G1'),
    ('gre_panserraikos', 'Panserraikos', 'football_data', 'Panserraikos', 'G1'),
    ('gre_paok', 'PAOK Thessaloniki', 'football_data', 'PAOK', 'G1'),
    ('gre_volos', 'Volos NFC', 'football_data', 'Volos NFC', 'G1'),

    -- -------------------- N1: Eredivisie --------------------
    ('ned_cambuur', 'SC Cambuur', 'football_data', 'Cambuur', 'N1'),
    ('ned_ado_den_haag', 'ADO Den Haag', 'football_data', 'Den Haag', 'N1'),
    ('ned_fc_emmen', 'FC Emmen', 'football_data', 'FC Emmen', 'N1'),

    -- -------------------- P1: Primeira Liga --------------------
    ('por_academico_viseu', 'Academico Viseu', 'football_data', 'Academico Viseu', 'P1'),
    ('por_belenenses', 'Belenenses SAD', 'football_data', 'Belenenses', 'P1'),
    ('por_maritimo', 'CS Maritimo', 'football_data', 'Maritimo', 'P1'),
    ('por_pacos_ferreira', 'Pacos de Ferreira', 'football_data', 'Pacos Ferreira', 'P1'),

    -- -------------------- SP1: La Liga --------------------
    ('esp_deportivo_la_coruna', 'Deportivo La Coruna', 'football_data', 'La Coruna', 'SP1'),
    ('esp_deportivo_la_coruna', 'Deportivo La Coruna', 'understat', 'Deportivo La Coruna', 'SP1'),
    ('esp_malaga', 'Malaga CF', 'football_data', 'Malaga', 'SP1'),
    ('esp_malaga', 'Malaga CF', 'understat', 'Malaga', 'SP1'),
    ('esp_racing_santander', 'Racing Santander', 'football_data', 'Santander', 'SP1'),
    ('esp_racing_santander', 'Racing Santander', 'understat', 'Racing Santander', 'SP1'),

    -- -------------------- T1: Turkish Super Lig --------------------
    ('tur_adana_demirspor', 'Adana Demirspor', 'football_data', 'Ad. Demirspor', 'T1'),
    ('tur_alanyaspor', 'Alanyaspor', 'football_data', 'Alanyaspor', 'T1'),
    ('tur_altay', 'Altay SK', 'football_data', 'Altay', 'T1'),
    ('tur_amedspor', 'Amedspor', 'football_data', 'Amedspor', 'T1'),
    ('tur_ankaragucu', 'MKE Ankaragucu', 'football_data', 'Ankaragucu', 'T1'),
    ('tur_antalyaspor', 'Antalyaspor', 'football_data', 'Antalyaspor', 'T1'),
    ('tur_besiktas', 'Besiktas', 'football_data', 'Besiktas', 'T1'),
    ('tur_bodrumspor', 'Bodrum FK', 'football_data', 'Bodrumspor', 'T1'),
    ('tur_basaksehir', 'Istanbul Basaksehir', 'football_data', 'Buyuksehyr', 'T1'),
    ('tur_corum', 'Corum FK', 'football_data', 'Corum', 'T1'),
    ('tur_erzurumspor', 'Erzurumspor FK', 'football_data', 'Erzurumspor', 'T1'),
    ('tur_eyupspor', 'Eyupspor', 'football_data', 'Eyupspor', 'T1'),
    ('tur_fenerbahce', 'Fenerbahce', 'football_data', 'Fenerbahce', 'T1'),
    ('tur_galatasaray', 'Galatasaray', 'football_data', 'Galatasaray', 'T1'),
    ('tur_gaziantep', 'Gaziantep FK', 'football_data', 'Gaziantep', 'T1'),
    ('tur_genclerbirligi', 'Genclerbirligi', 'football_data', 'Genclerbirligi', 'T1'),
    ('tur_giresunspor', 'Giresunspor', 'football_data', 'Giresunspor', 'T1'),
    ('tur_goztepe', 'Goztepe', 'football_data', 'Goztep', 'T1'),
    ('tur_hatayspor', 'Hatayspor', 'football_data', 'Hatayspor', 'T1'),
    ('tur_istanbulspor', 'Istanbulspor', 'football_data', 'Istanbulspor', 'T1'),
    ('tur_fatih_karagumruk', 'Fatih Karagumruk', 'football_data', 'Karagumruk', 'T1'),
    ('tur_kasimpasa', 'Kasimpasa', 'football_data', 'Kasimpasa', 'T1'),
    ('tur_kayserispor', 'Kayserispor', 'football_data', 'Kayserispor', 'T1'),
    ('tur_kocaelispor', 'Kocaelispor', 'football_data', 'Kocaelispor', 'T1'),
    ('tur_konyaspor', 'Konyaspor', 'football_data', 'Konyaspor', 'T1'),
    ('tur_pendikspor', 'Pendikspor', 'football_data', 'Pendikspor', 'T1'),
    ('tur_rizespor', 'Caykur Rizespor', 'football_data', 'Rizespor', 'T1'),
    ('tur_samsunspor', 'Samsunspor', 'football_data', 'Samsunspor', 'T1'),
    ('tur_sivasspor', 'Sivasspor', 'football_data', 'Sivasspor', 'T1'),
    ('tur_trabzonspor', 'Trabzonspor', 'football_data', 'Trabzonspor', 'T1'),
    ('tur_umraniyespor', 'Umraniyespor', 'football_data', 'Umraniyespor', 'T1'),
    ('tur_yeni_malatyaspor', 'Yeni Malatyaspor', 'football_data', 'Yeni Malatyaspor', 'T1')
ON CONFLICT (source, source_team_name, league_code) DO UPDATE SET
    canonical_team_id = EXCLUDED.canonical_team_id,
    canonical_name    = EXCLUDED.canonical_name;

COMMIT;
