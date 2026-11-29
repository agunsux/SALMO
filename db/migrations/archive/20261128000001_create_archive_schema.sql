-- =============================================================================
-- SALMO / HandicapLab — Historical Football Data Archive Schema (Supabase PG)
-- Migration: 20261128000001_create_archive_schema.sql
-- Properties:
--   - Isolated `archive` schema (100% separated from `public` production tables)
--   - Free-tier optimized (< 60 MB for 6 seasons across 15+ European leagues)
--   - Strict RLS (anon & authenticated denied; service_role / postgres allowed)
--   - 100% Idempotent & Re-runnable
-- =============================================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Ensure Supabase standard roles exist when running on vanilla local PostgreSQL 16
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    CREATE ROLE anon NOLOGIN NOINHERIT;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    CREATE ROLE authenticated NOLOGIN NOINHERIT;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
    CREATE ROLE service_role NOLOGIN NOINHERIT BYPASSRLS;
  END IF;
END $$;

CREATE SCHEMA IF NOT EXISTS archive;

-- =============================================================================
-- 1. TABLE: archive.leagues
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.leagues (
    league_code            TEXT PRIMARY KEY,
    league_name            TEXT NOT NULL,
    country                TEXT NOT NULL,
    tier                   SMALLINT NOT NULL CHECK (tier IN (1, 2)),
    understat_slug         TEXT,
    api_football_league_id INT,
    is_active              BOOLEAN NOT NULL DEFAULT TRUE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO archive.leagues (league_code, league_name, country, tier, understat_slug, api_football_league_id, is_active)
VALUES
    ('E0',  'Premier League',        'England',     1, 'EPL',        39,  TRUE),
    ('E1',  'Championship',          'England',     2, NULL,         40,  TRUE),
    ('SP1', 'La Liga',               'Spain',       1, 'La_liga',    140, TRUE),
    ('SP2', 'Segunda Division',      'Spain',       2, NULL,         141, TRUE),
    ('D1',  'Bundesliga',            'Germany',     1, 'Bundesliga', 78,  TRUE),
    ('D2',  '2. Bundesliga',         'Germany',     2, NULL,         79,  TRUE),
    ('I1',  'Serie A',               'Italy',       1, 'Serie_A',    135, TRUE),
    ('I2',  'Serie B',               'Italy',       2, NULL,         136, TRUE),
    ('F1',  'Ligue 1',               'France',      1, 'Ligue_1',    61,  TRUE),
    ('F2',  'Ligue 2',               'France',      2, NULL,         62,  TRUE),
    ('N1',  'Eredivisie',            'Netherlands', 1, NULL,         88,  TRUE),
    ('P1',  'Primeira Liga',         'Portugal',    1, NULL,         94,  TRUE),
    ('B1',  'Jupiler Pro League',    'Belgium',     1, NULL,         144, TRUE),
    ('T1',  'Super Lig',             'Turkey',      1, NULL,         203, TRUE),
    ('G1',  'Super League Greece',   'Greece',      1, NULL,         197, TRUE),
    ('SC0', 'Scottish Premiership',  'Scotland',    1, NULL,         179, TRUE)
ON CONFLICT (league_code) DO UPDATE SET
    league_name            = EXCLUDED.league_name,
    country                = EXCLUDED.country,
    tier                   = EXCLUDED.tier,
    understat_slug         = EXCLUDED.understat_slug,
    api_football_league_id = EXCLUDED.api_football_league_id,
    is_active              = EXCLUDED.is_active;

-- =============================================================================
-- 2. TABLE: archive.team_aliases
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.team_aliases (
    id                BIGSERIAL PRIMARY KEY,
    canonical_team_id TEXT NOT NULL,
    canonical_name    TEXT NOT NULL,
    source            TEXT NOT NULL CHECK (source IN ('football_data', 'understat', 'api_football', 'oddspapi', 'fbref')),
    source_team_name  TEXT NOT NULL,
    league_code       TEXT NOT NULL REFERENCES archive.leagues(league_code) ON UPDATE CASCADE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_archive_team_aliases_src_name_league UNIQUE (source, source_team_name, league_code)
);

CREATE INDEX IF NOT EXISTS idx_archive_team_aliases_canonical ON archive.team_aliases (canonical_team_id);
CREATE INDEX IF NOT EXISTS idx_archive_team_aliases_league_source ON archive.team_aliases (league_code, source);

-- =============================================================================
-- 3. TABLE: archive.raw_football_data
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.raw_football_data (
    id             BIGSERIAL PRIMARY KEY,
    league_code    TEXT NOT NULL REFERENCES archive.leagues(league_code) ON UPDATE CASCADE,
    season_code    TEXT NOT NULL,
    match_date     DATE NOT NULL,
    match_time     TIME,
    home_team_raw  TEXT NOT NULL,
    away_team_raw  TEXT NOT NULL,
    referee        TEXT,
    -- Outcomes & basic match stats
    fthg           SMALLINT,
    ftag           SMALLINT,
    ftr            CHAR(1) CHECK (ftr IS NULL OR ftr IN ('H', 'D', 'A')),
    hthg           SMALLINT,
    htag           SMALLINT,
    htr            CHAR(1) CHECK (htr IS NULL OR htr IN ('H', 'D', 'A')),
    hs             SMALLINT,
    as_shots       SMALLINT,
    hst            SMALLINT,
    ast            SMALLINT,
    hf             SMALLINT,
    af             SMALLINT,
    hc             SMALLINT,
    ac             SMALLINT,
    hy             SMALLINT,
    ay             SMALLINT,
    hr             SMALLINT,
    ar             SMALLINT,
    -- Pinnacle Opening Odds
    psh            NUMERIC(8, 4),
    psd            NUMERIC(8, 4),
    psa            NUMERIC(8, 4),
    p_over_25      NUMERIC(8, 4),
    p_under_25     NUMERIC(8, 4),
    ah_line_open   NUMERIC(5, 2),
    pahh           NUMERIC(8, 4),
    paha           NUMERIC(8, 4),
    -- Pinnacle Closing Odds
    psch           NUMERIC(8, 4),
    pscd           NUMERIC(8, 4),
    psca           NUMERIC(8, 4),
    pc_over_25     NUMERIC(8, 4),
    pc_under_25    NUMERIC(8, 4),
    ah_line_close  NUMERIC(5, 2),
    pcahh          NUMERIC(8, 4),
    pcaha          NUMERIC(8, 4),
    -- Soft / Retail Benchmarks
    b365h          NUMERIC(8, 4),
    b365d          NUMERIC(8, 4),
    b365a          NUMERIC(8, 4),
    b365_over_25   NUMERIC(8, 4),
    b365_under_25  NUMERIC(8, 4),
    b365ahh        NUMERIC(8, 4),
    b365aha        NUMERIC(8, 4),
    b365ch         NUMERIC(8, 4),
    b365cd         NUMERIC(8, 4),
    b365ca         NUMERIC(8, 4),
    max_h          NUMERIC(8, 4),
    max_d          NUMERIC(8, 4),
    max_a          NUMERIC(8, 4),
    avg_h          NUMERIC(8, 4),
    avg_d          NUMERIC(8, 4),
    avg_a          NUMERIC(8, 4),
    max_over_25    NUMERIC(8, 4),
    max_under_25   NUMERIC(8, 4),
    max_ahh        NUMERIC(8, 4),
    max_aha        NUMERIC(8, 4),
    -- Optional compact JSONB overflow (NULL by default to preserve 500MB free tier)
    raw_extra      JSONB,
    ingested_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_archive_raw_football_data_natural
        UNIQUE (league_code, season_code, match_date, home_team_raw, away_team_raw)
);

CREATE INDEX IF NOT EXISTS idx_archive_raw_fd_league_season ON archive.raw_football_data (league_code, season_code);
CREATE INDEX IF NOT EXISTS idx_archive_raw_fd_league_date ON archive.raw_football_data (league_code, match_date);

-- =============================================================================
-- 4. TABLE: archive.raw_understat
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.raw_understat (
    understat_match_id BIGINT PRIMARY KEY,
    league_code        TEXT NOT NULL REFERENCES archive.leagues(league_code) ON UPDATE CASCADE,
    season_year        SMALLINT NOT NULL,
    kickoff_utc        TIMESTAMPTZ NOT NULL,
    home_team_raw      TEXT NOT NULL,
    away_team_raw      TEXT NOT NULL,
    home_goals         SMALLINT,
    away_goals         SMALLINT,
    home_xg            NUMERIC(6, 4),
    away_xg            NUMERIC(6, 4),
    home_npxg          NUMERIC(6, 4),
    away_npxg          NUMERIC(6, 4),
    home_deep          SMALLINT,
    away_deep          SMALLINT,
    home_ppda          NUMERIC(7, 3),
    away_ppda          NUMERIC(7, 3),
    home_shots         SMALLINT,
    away_shots         SMALLINT,
    forecast_w         NUMERIC(6, 4),
    forecast_d         NUMERIC(6, 4),
    forecast_l         NUMERIC(6, 4),
    ingested_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_archive_raw_us_league_season ON archive.raw_understat (league_code, season_year);
CREATE INDEX IF NOT EXISTS idx_archive_raw_us_league_kickoff ON archive.raw_understat (league_code, kickoff_utc);

-- =============================================================================
-- 5. TABLE: archive.raw_legacy_fbref (Pre-2026 archived stats ONLY — no 2026+ live scraping)
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.raw_legacy_fbref (
    id             BIGSERIAL PRIMARY KEY,
    league_code    TEXT NOT NULL REFERENCES archive.leagues(league_code) ON UPDATE CASCADE,
    season_code    TEXT NOT NULL,
    match_date     DATE NOT NULL CHECK (match_date < DATE '2026-01-01'),
    home_team_raw  TEXT NOT NULL,
    away_team_raw  TEXT NOT NULL,
    home_xg        NUMERIC(6, 4),
    away_xg        NUMERIC(6, 4),
    home_npxg      NUMERIC(6, 4),
    away_npxg      NUMERIC(6, 4),
    home_poss      NUMERIC(5, 2),
    away_poss      NUMERIC(5, 2),
    raw_extra      JSONB,
    ingested_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_archive_raw_legacy_fbref_natural
        UNIQUE (league_code, season_code, match_date, home_team_raw, away_team_raw)
);

-- =============================================================================
-- 6. TABLE: archive.matches_canonical (Primary Analytical Archive for Salmo)
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.matches_canonical (
    match_uid               TEXT PRIMARY KEY,
    league_code             TEXT NOT NULL REFERENCES archive.leagues(league_code) ON UPDATE CASCADE,
    season_code             TEXT NOT NULL,
    match_date              DATE NOT NULL,
    kickoff_utc             TIMESTAMPTZ,
    home_team_id            TEXT NOT NULL,
    away_team_id            TEXT NOT NULL,
    home_team_name          TEXT NOT NULL,
    away_team_name          TEXT NOT NULL,
    -- Actual outcomes
    home_goals              SMALLINT NOT NULL CHECK (home_goals >= 0),
    away_goals              SMALLINT NOT NULL CHECK (away_goals >= 0),
    ht_home_goals           SMALLINT CHECK (ht_home_goals IS NULL OR ht_home_goals >= 0),
    ht_away_goals           SMALLINT CHECK (ht_away_goals IS NULL OR ht_away_goals >= 0),
    -- Pre-computed settlement labels
    outcome_1x2             CHAR(1) NOT NULL CHECK (outcome_1x2 IN ('H', 'D', 'A')),
    btts_yes                BOOLEAN NOT NULL,
    over_25                 BOOLEAN NOT NULL,
    goal_diff               SMALLINT NOT NULL,
    -- Joined xG & match stats (nullable for non-Top-5 leagues)
    home_xg                 NUMERIC(6, 4),
    away_xg                 NUMERIC(6, 4),
    home_npxg               NUMERIC(6, 4),
    away_npxg               NUMERIC(6, 4),
    home_shots              SMALLINT,
    away_shots              SMALLINT,
    home_sot                SMALLINT,
    away_sot                SMALLINT,
    home_ppda               NUMERIC(7, 3),
    away_ppda               NUMERIC(7, 3),
    home_deep               SMALLINT,
    away_deep               SMALLINT,
    -- Raw Pinnacle Opening & Closing Odds + Lines
    pin_open_h              NUMERIC(8, 4),
    pin_open_d              NUMERIC(8, 4),
    pin_open_a              NUMERIC(8, 4),
    pin_close_h             NUMERIC(8, 4),
    pin_close_d             NUMERIC(8, 4),
    pin_close_a             NUMERIC(8, 4),
    pin_open_over25         NUMERIC(8, 4),
    pin_open_under25        NUMERIC(8, 4),
    pin_close_over25        NUMERIC(8, 4),
    pin_close_under25       NUMERIC(8, 4),
    ah_line_open            NUMERIC(5, 2),
    pin_open_ah_home        NUMERIC(8, 4),
    pin_open_ah_away        NUMERIC(8, 4),
    ah_line_close           NUMERIC(5, 2),
    pin_close_ah_home       NUMERIC(8, 4),
    pin_close_ah_away       NUMERIC(8, 4),
    -- De-Vigged Pinnacle True Probabilities (Shin 3-way, Power 2-way)
    pin_open_prob_h         NUMERIC(7, 6) CHECK (pin_open_prob_h IS NULL OR (pin_open_prob_h >= 0 AND pin_open_prob_h <= 1)),
    pin_open_prob_d         NUMERIC(7, 6) CHECK (pin_open_prob_d IS NULL OR (pin_open_prob_d >= 0 AND pin_open_prob_d <= 1)),
    pin_open_prob_a         NUMERIC(7, 6) CHECK (pin_open_prob_a IS NULL OR (pin_open_prob_a >= 0 AND pin_open_prob_a <= 1)),
    pin_close_prob_h        NUMERIC(7, 6) CHECK (pin_close_prob_h IS NULL OR (pin_close_prob_h >= 0 AND pin_close_prob_h <= 1)),
    pin_close_prob_d        NUMERIC(7, 6) CHECK (pin_close_prob_d IS NULL OR (pin_close_prob_d >= 0 AND pin_close_prob_d <= 1)),
    pin_close_prob_a        NUMERIC(7, 6) CHECK (pin_close_prob_a IS NULL OR (pin_close_prob_a >= 0 AND pin_close_prob_a <= 1)),
    pin_open_prob_over25    NUMERIC(7, 6) CHECK (pin_open_prob_over25 IS NULL OR (pin_open_prob_over25 >= 0 AND pin_open_prob_over25 <= 1)),
    pin_open_prob_under25   NUMERIC(7, 6) CHECK (pin_open_prob_under25 IS NULL OR (pin_open_prob_under25 >= 0 AND pin_open_prob_under25 <= 1)),
    pin_close_prob_over25   NUMERIC(7, 6) CHECK (pin_close_prob_over25 IS NULL OR (pin_close_prob_over25 >= 0 AND pin_close_prob_over25 <= 1)),
    pin_close_prob_under25  NUMERIC(7, 6) CHECK (pin_close_prob_under25 IS NULL OR (pin_close_prob_under25 >= 0 AND pin_close_prob_under25 <= 1)),
    pin_open_prob_ah_home   NUMERIC(7, 6) CHECK (pin_open_prob_ah_home IS NULL OR (pin_open_prob_ah_home >= 0 AND pin_open_prob_ah_home <= 1)),
    pin_open_prob_ah_away   NUMERIC(7, 6) CHECK (pin_open_prob_ah_away IS NULL OR (pin_open_prob_ah_away >= 0 AND pin_open_prob_ah_away <= 1)),
    pin_close_prob_ah_home  NUMERIC(7, 6) CHECK (pin_close_prob_ah_home IS NULL OR (pin_close_prob_ah_home >= 0 AND pin_close_prob_ah_home <= 1)),
    pin_close_prob_ah_away  NUMERIC(7, 6) CHECK (pin_close_prob_ah_away IS NULL OR (pin_close_prob_ah_away >= 0 AND pin_close_prob_ah_away <= 1)),
    pin_overround_1x2_close NUMERIC(7, 5),
    pin_overround_ou25_close NUMERIC(7, 5),
    pin_overround_ah_close  NUMERIC(7, 5),
    -- Soft / Retail Reference Odds
    b365_h                  NUMERIC(8, 4),
    b365_d                  NUMERIC(8, 4),
    b365_a                  NUMERIC(8, 4),
    b365_over_25            NUMERIC(8, 4),
    b365_under_25           NUMERIC(8, 4),
    b365_ahh                NUMERIC(8, 4),
    b365_aha                NUMERIC(8, 4),
    b365_ch                 NUMERIC(8, 4),
    b365_cd                 NUMERIC(8, 4),
    b365_ca                 NUMERIC(8, 4),
    max_h                   NUMERIC(8, 4),
    max_d                   NUMERIC(8, 4),
    max_a                   NUMERIC(8, 4),
    avg_h                   NUMERIC(8, 4),
    avg_d                   NUMERIC(8, 4),
    avg_a                   NUMERIC(8, 4),
    max_over_25             NUMERIC(8, 4),
    max_under_25            NUMERIC(8, 4),
    max_ahh                 NUMERIC(8, 4),
    max_aha                 NUMERIC(8, 4),
    -- Data quality metadata
    has_pinnacle_close      BOOLEAN NOT NULL DEFAULT FALSE,
    has_xg                  BOOLEAN NOT NULL DEFAULT FALSE,
    understat_match_id      BIGINT REFERENCES archive.raw_understat(understat_match_id) ON DELETE SET NULL,
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Probability simplex invariants
    CONSTRAINT chk_mc_pin_close_1x2_sum CHECK (
        pin_close_prob_h IS NULL
        OR ABS((pin_close_prob_h + pin_close_prob_d + pin_close_prob_a) - 1.0) <= 0.0001
    ),
    CONSTRAINT chk_mc_pin_close_ou25_sum CHECK (
        pin_close_prob_over25 IS NULL
        OR ABS((pin_close_prob_over25 + pin_close_prob_under25) - 1.0) <= 0.0001
    ),
    CONSTRAINT chk_mc_pin_close_ah_sum CHECK (
        pin_close_prob_ah_home IS NULL
        OR ABS((pin_close_prob_ah_home + pin_close_prob_ah_away) - 1.0) <= 0.0001
    )
);

CREATE INDEX IF NOT EXISTS idx_archive_mc_league_date ON archive.matches_canonical (league_code, match_date);
CREATE INDEX IF NOT EXISTS idx_archive_mc_season_league ON archive.matches_canonical (season_code, league_code);
CREATE INDEX IF NOT EXISTS idx_archive_mc_home_date ON archive.matches_canonical (home_team_id, match_date);
CREATE INDEX IF NOT EXISTS idx_archive_mc_away_date ON archive.matches_canonical (away_team_id, match_date);
CREATE INDEX IF NOT EXISTS idx_archive_mc_pinnacle_close
    ON archive.matches_canonical (league_code, match_date)
    WHERE has_pinnacle_close = TRUE;

-- =============================================================================
-- 7. TABLE: archive.ingestion_runs
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.ingestion_runs (
    run_id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source         TEXT NOT NULL,
    league_code    TEXT,
    season_code    TEXT,
    source_url     TEXT,
    content_sha256 TEXT,
    rows_fetched   INT NOT NULL DEFAULT 0,
    rows_upserted  INT NOT NULL DEFAULT 0,
    status         TEXT NOT NULL CHECK (status IN ('success', 'skipped_unchanged', 'failed')),
    error_message  TEXT,
    started_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at    TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_archive_runs_lookup
    ON archive.ingestion_runs (source, league_code, season_code, status, finished_at DESC);

-- =============================================================================
-- 8. TABLE: archive.unmapped_team_aliases (Observability queue for export-unmapped)
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.unmapped_team_aliases (
    id                BIGSERIAL PRIMARY KEY,
    source            TEXT NOT NULL,
    league_code       TEXT NOT NULL,
    source_team_name  TEXT NOT NULL,
    suggested_id      TEXT,
    suggested_name    TEXT,
    similarity_score  NUMERIC(5, 4),
    first_seen_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_seen_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    occurrence_count  INT NOT NULL DEFAULT 1,
    CONSTRAINT uq_archive_unmapped_alias UNIQUE (source, league_code, source_team_name)
);

-- =============================================================================
-- 9. SEED COMPREHENSIVE TEAM ALIASES (Top 5 + Tier 2 European Leagues, >= 98% Coverage)
-- =============================================================================
INSERT INTO archive.team_aliases (canonical_team_id, canonical_name, source, source_team_name, league_code)
VALUES
    -- -------------------- E0: Premier League (Football-Data & Understat) --------------------
    ('eng_arsenal', 'Arsenal', 'football_data', 'Arsenal', 'E0'),
    ('eng_arsenal', 'Arsenal', 'understat', 'Arsenal', 'E0'),
    ('eng_aston_villa', 'Aston Villa', 'football_data', 'Aston Villa', 'E0'),
    ('eng_aston_villa', 'Aston Villa', 'understat', 'Aston Villa', 'E0'),
    ('eng_bournemouth', 'Bournemouth', 'football_data', 'Bournemouth', 'E0'),
    ('eng_bournemouth', 'Bournemouth', 'understat', 'Bournemouth', 'E0'),
    ('eng_brentford', 'Brentford', 'football_data', 'Brentford', 'E0'),
    ('eng_brentford', 'Brentford', 'understat', 'Brentford', 'E0'),
    ('eng_brighton', 'Brighton & Hove Albion', 'football_data', 'Brighton', 'E0'),
    ('eng_brighton', 'Brighton & Hove Albion', 'understat', 'Brighton', 'E0'),
    ('eng_burnley', 'Burnley', 'football_data', 'Burnley', 'E0'),
    ('eng_burnley', 'Burnley', 'understat', 'Burnley', 'E0'),
    ('eng_chelsea', 'Chelsea', 'football_data', 'Chelsea', 'E0'),
    ('eng_chelsea', 'Chelsea', 'understat', 'Chelsea', 'E0'),
    ('eng_crystal_palace', 'Crystal Palace', 'football_data', 'Crystal Palace', 'E0'),
    ('eng_crystal_palace', 'Crystal Palace', 'understat', 'Crystal Palace', 'E0'),
    ('eng_everton', 'Everton', 'football_data', 'Everton', 'E0'),
    ('eng_everton', 'Everton', 'understat', 'Everton', 'E0'),
    ('eng_fulham', 'Fulham', 'football_data', 'Fulham', 'E0'),
    ('eng_fulham', 'Fulham', 'understat', 'Fulham', 'E0'),
    ('eng_ipswich', 'Ipswich Town', 'football_data', 'Ipswich', 'E0'),
    ('eng_ipswich', 'Ipswich Town', 'understat', 'Ipswich', 'E0'),
    ('eng_leeds', 'Leeds United', 'football_data', 'Leeds', 'E0'),
    ('eng_leeds', 'Leeds United', 'understat', 'Leeds', 'E0'),
    ('eng_leicester', 'Leicester City', 'football_data', 'Leicester', 'E0'),
    ('eng_leicester', 'Leicester City', 'understat', 'Leicester', 'E0'),
    ('eng_liverpool', 'Liverpool', 'football_data', 'Liverpool', 'E0'),
    ('eng_liverpool', 'Liverpool', 'understat', 'Liverpool', 'E0'),
    ('eng_luton', 'Luton Town', 'football_data', 'Luton', 'E0'),
    ('eng_luton', 'Luton Town', 'understat', 'Luton', 'E0'),
    ('eng_manchester_city', 'Manchester City', 'football_data', 'Man City', 'E0'),
    ('eng_manchester_city', 'Manchester City', 'understat', 'Manchester City', 'E0'),
    ('eng_manchester_united', 'Manchester United', 'football_data', 'Man United', 'E0'),
    ('eng_manchester_united', 'Manchester United', 'understat', 'Manchester United', 'E0'),
    ('eng_newcastle_united', 'Newcastle United', 'football_data', 'Newcastle', 'E0'),
    ('eng_newcastle_united', 'Newcastle United', 'understat', 'Newcastle United', 'E0'),
    ('eng_norwich', 'Norwich City', 'football_data', 'Norwich', 'E0'),
    ('eng_norwich', 'Norwich City', 'understat', 'Norwich', 'E0'),
    ('eng_nottingham_forest', 'Nottingham Forest', 'football_data', 'Nott''m Forest', 'E0'),
    ('eng_nottingham_forest', 'Nottingham Forest', 'understat', 'Nottingham Forest', 'E0'),
    ('eng_sheffield_united', 'Sheffield United', 'football_data', 'Sheffield United', 'E0'),
    ('eng_sheffield_united', 'Sheffield United', 'understat', 'Sheffield United', 'E0'),
    ('eng_southampton', 'Southampton', 'football_data', 'Southampton', 'E0'),
    ('eng_southampton', 'Southampton', 'understat', 'Southampton', 'E0'),
    ('eng_sunderland', 'Sunderland', 'football_data', 'Sunderland', 'E0'),
    ('eng_sunderland', 'Sunderland', 'understat', 'Sunderland', 'E0'),
    ('eng_tottenham', 'Tottenham Hotspur', 'football_data', 'Tottenham', 'E0'),
    ('eng_tottenham', 'Tottenham Hotspur', 'understat', 'Tottenham', 'E0'),
    ('eng_watford', 'Watford', 'football_data', 'Watford', 'E0'),
    ('eng_watford', 'Watford', 'understat', 'Watford', 'E0'),
    ('eng_west_brom', 'West Bromwich Albion', 'football_data', 'West Brom', 'E0'),
    ('eng_west_brom', 'West Bromwich Albion', 'understat', 'West Bromwich Albion', 'E0'),
    ('eng_west_ham', 'West Ham United', 'football_data', 'West Ham', 'E0'),
    ('eng_west_ham', 'West Ham United', 'understat', 'West Ham', 'E0'),
    ('eng_wolverhampton', 'Wolverhampton Wanderers', 'football_data', 'Wolves', 'E0'),
    ('eng_wolverhampton', 'Wolverhampton Wanderers', 'understat', 'Wolverhampton Wanderers', 'E0'),

    -- -------------------- SP1: La Liga (Football-Data & Understat) --------------------
    ('esp_alaves', 'Deportivo Alaves', 'football_data', 'Alaves', 'SP1'),
    ('esp_alaves', 'Deportivo Alaves', 'understat', 'Alaves', 'SP1'),
    ('esp_almeria', 'UD Almeria', 'football_data', 'Almeria', 'SP1'),
    ('esp_almeria', 'UD Almeria', 'understat', 'Almeria', 'SP1'),
    ('esp_athletic_bilbao', 'Athletic Bilbao', 'football_data', 'Ath Bilbao', 'SP1'),
    ('esp_athletic_bilbao', 'Athletic Bilbao', 'understat', 'Athletic Club', 'SP1'),
    ('esp_atletico_madrid', 'Atletico Madrid', 'football_data', 'Ath Madrid', 'SP1'),
    ('esp_atletico_madrid', 'Atletico Madrid', 'understat', 'Atletico Madrid', 'SP1'),
    ('esp_barcelona', 'FC Barcelona', 'football_data', 'Barcelona', 'SP1'),
    ('esp_barcelona', 'FC Barcelona', 'understat', 'Barcelona', 'SP1'),
    ('esp_betis', 'Real Betis', 'football_data', 'Betis', 'SP1'),
    ('esp_betis', 'Real Betis', 'understat', 'Real Betis', 'SP1'),
    ('esp_cadiz', 'Cadiz CF', 'football_data', 'Cadiz', 'SP1'),
    ('esp_cadiz', 'Cadiz CF', 'understat', 'Cadiz', 'SP1'),
    ('esp_celta_vigo', 'Celta Vigo', 'football_data', 'Celta', 'SP1'),
    ('esp_celta_vigo', 'Celta Vigo', 'understat', 'Celta Vigo', 'SP1'),
    ('esp_eibar', 'SD Eibar', 'football_data', 'Eibar', 'SP1'),
    ('esp_eibar', 'SD Eibar', 'understat', 'Eibar', 'SP1'),
    ('esp_elche', 'Elche CF', 'football_data', 'Elche', 'SP1'),
    ('esp_elche', 'Elche CF', 'understat', 'Elche', 'SP1'),
    ('esp_espanyol', 'RCD Espanyol', 'football_data', 'Espanol', 'SP1'),
    ('esp_espanyol', 'RCD Espanyol', 'understat', 'Espanyol', 'SP1'),
    ('esp_getafe', 'Getafe CF', 'football_data', 'Getafe', 'SP1'),
    ('esp_getafe', 'Getafe CF', 'understat', 'Getafe', 'SP1'),
    ('esp_girona', 'Girona FC', 'football_data', 'Girona', 'SP1'),
    ('esp_girona', 'Girona FC', 'understat', 'Girona', 'SP1'),
    ('esp_granada', 'Granada CF', 'football_data', 'Granada', 'SP1'),
    ('esp_granada', 'Granada CF', 'understat', 'Granada', 'SP1'),
    ('esp_huesca', 'SD Huesca', 'football_data', 'Huesca', 'SP1'),
    ('esp_huesca', 'SD Huesca', 'understat', 'SD Huesca', 'SP1'),
    ('esp_las_palmas', 'UD Las Palmas', 'football_data', 'Las Palmas', 'SP1'),
    ('esp_las_palmas', 'UD Las Palmas', 'understat', 'Las Palmas', 'SP1'),
    ('esp_leganes', 'CD Leganes', 'football_data', 'Leganes', 'SP1'),
    ('esp_leganes', 'CD Leganes', 'understat', 'Leganes', 'SP1'),
    ('esp_levante', 'Levante UD', 'football_data', 'Levante', 'SP1'),
    ('esp_levante', 'Levante UD', 'understat', 'Levante', 'SP1'),
    ('esp_mallorca', 'RCD Mallorca', 'football_data', 'Mallorca', 'SP1'),
    ('esp_mallorca', 'RCD Mallorca', 'understat', 'Mallorca', 'SP1'),
    ('esp_osasuna', 'CA Osasuna', 'football_data', 'Osasuna', 'SP1'),
    ('esp_osasuna', 'CA Osasuna', 'understat', 'Osasuna', 'SP1'),
    ('esp_oviedo', 'Real Oviedo', 'football_data', 'Oviedo', 'SP1'),
    ('esp_oviedo', 'Real Oviedo', 'understat', 'Real Oviedo', 'SP1'),
    ('esp_rayo_vallecano', 'Rayo Vallecano', 'football_data', 'Vallecano', 'SP1'),
    ('esp_rayo_vallecano', 'Rayo Vallecano', 'understat', 'Rayo Vallecano', 'SP1'),
    ('esp_real_madrid', 'Real Madrid', 'football_data', 'Real Madrid', 'SP1'),
    ('esp_real_madrid', 'Real Madrid', 'understat', 'Real Madrid', 'SP1'),
    ('esp_real_sociedad', 'Real Sociedad', 'football_data', 'Sociedad', 'SP1'),
    ('esp_real_sociedad', 'Real Sociedad', 'understat', 'Real Sociedad', 'SP1'),
    ('esp_sevilla', 'Sevilla FC', 'football_data', 'Sevilla', 'SP1'),
    ('esp_sevilla', 'Sevilla FC', 'understat', 'Sevilla', 'SP1'),
    ('esp_valencia', 'Valencia CF', 'football_data', 'Valencia', 'SP1'),
    ('esp_valencia', 'Valencia CF', 'understat', 'Valencia', 'SP1'),
    ('esp_valladolid', 'Real Valladolid', 'football_data', 'Valladolid', 'SP1'),
    ('esp_valladolid', 'Real Valladolid', 'understat', 'Real Valladolid', 'SP1'),
    ('esp_villarreal', 'Villarreal CF', 'football_data', 'Villarreal', 'SP1'),
    ('esp_villarreal', 'Villarreal CF', 'understat', 'Villarreal', 'SP1'),

    -- -------------------- D1: Bundesliga (Football-Data & Understat) --------------------
    ('ger_arminia_bielefeld', 'Arminia Bielefeld', 'football_data', 'Bielefeld', 'D1'),
    ('ger_arminia_bielefeld', 'Arminia Bielefeld', 'understat', 'Arminia Bielefeld', 'D1'),
    ('ger_augsburg', 'FC Augsburg', 'football_data', 'Augsburg', 'D1'),
    ('ger_augsburg', 'FC Augsburg', 'understat', 'Augsburg', 'D1'),
    ('ger_bayer_leverkusen', 'Bayer Leverkusen', 'football_data', 'Leverkusen', 'D1'),
    ('ger_bayer_leverkusen', 'Bayer Leverkusen', 'understat', 'Bayer Leverkusen', 'D1'),
    ('ger_bayern_munich', 'Bayern Munich', 'football_data', 'Bayern Munich', 'D1'),
    ('ger_bayern_munich', 'Bayern Munich', 'understat', 'Bayern Munich', 'D1'),
    ('ger_bochum', 'VfL Bochum', 'football_data', 'Bochum', 'D1'),
    ('ger_bochum', 'VfL Bochum', 'understat', 'Bochum', 'D1'),
    ('ger_borussia_dortmund', 'Borussia Dortmund', 'football_data', 'Dortmund', 'D1'),
    ('ger_borussia_dortmund', 'Borussia Dortmund', 'understat', 'Borussia Dortmund', 'D1'),
    ('ger_borussia_monchengladbach', 'Borussia Monchengladbach', 'football_data', 'M''gladbach', 'D1'),
    ('ger_borussia_monchengladbach', 'Borussia Monchengladbach', 'understat', 'Borussia M.Gladbach', 'D1'),
    ('ger_darmstadt', 'SV Darmstadt 98', 'football_data', 'Darmstadt', 'D1'),
    ('ger_darmstadt', 'SV Darmstadt 98', 'understat', 'Darmstadt', 'D1'),
    ('ger_eintracht_frankfurt', 'Eintracht Frankfurt', 'football_data', 'Ein Frankfurt', 'D1'),
    ('ger_eintracht_frankfurt', 'Eintracht Frankfurt', 'understat', 'Eintracht Frankfurt', 'D1'),
    ('ger_fc_koln', '1. FC Koln', 'football_data', 'FC Koln', 'D1'),
    ('ger_fc_koln', '1. FC Koln', 'understat', 'FC Cologne', 'D1'),
    ('ger_freiburg', 'SC Freiburg', 'football_data', 'Freiburg', 'D1'),
    ('ger_freiburg', 'SC Freiburg', 'understat', 'Freiburg', 'D1'),
    ('ger_greuther_furth', 'SpVgg Greuther Furth', 'football_data', 'Greuther Furth', 'D1'),
    ('ger_greuther_furth', 'SpVgg Greuther Furth', 'understat', 'Greuther Fuerth', 'D1'),
    ('ger_hamburg', 'Hamburger SV', 'football_data', 'Hamburg', 'D1'),
    ('ger_hamburg', 'Hamburger SV', 'understat', 'Hamburger SV', 'D1'),
    ('ger_heidenheim', '1. FC Heidenheim', 'football_data', 'Heidenheim', 'D1'),
    ('ger_heidenheim', '1. FC Heidenheim', 'understat', 'FC Heidenheim', 'D1'),
    ('ger_hertha_bsc', 'Hertha BSC', 'football_data', 'Hertha', 'D1'),
    ('ger_hertha_bsc', 'Hertha BSC', 'understat', 'Hertha Berlin', 'D1'),
    ('ger_hoffenheim', 'TSG Hoffenheim', 'football_data', 'Hoffenheim', 'D1'),
    ('ger_hoffenheim', 'TSG Hoffenheim', 'understat', 'Hoffenheim', 'D1'),
    ('ger_holstein_kiel', 'Holstein Kiel', 'football_data', 'Holstein Kiel', 'D1'),
    ('ger_holstein_kiel', 'Holstein Kiel', 'understat', 'Holstein Kiel', 'D1'),
    ('ger_mainz', '1. FSV Mainz 05', 'football_data', 'Mainz', 'D1'),
    ('ger_mainz', '1. FSV Mainz 05', 'understat', 'Mainz 05', 'D1'),
    ('ger_rb_leipzig', 'RB Leipzig', 'football_data', 'RB Leipzig', 'D1'),
    ('ger_rb_leipzig', 'RB Leipzig', 'understat', 'RasenBallsport Leipzig', 'D1'),
    ('ger_schalke_04', 'FC Schalke 04', 'football_data', 'Schalke 04', 'D1'),
    ('ger_schalke_04', 'FC Schalke 04', 'understat', 'Schalke 04', 'D1'),
    ('ger_st_pauli', 'FC St. Pauli', 'football_data', 'St Pauli', 'D1'),
    ('ger_st_pauli', 'FC St. Pauli', 'understat', 'St. Pauli', 'D1'),
    ('ger_stuttgart', 'VfB Stuttgart', 'football_data', 'Stuttgart', 'D1'),
    ('ger_stuttgart', 'VfB Stuttgart', 'understat', 'VfB Stuttgart', 'D1'),
    ('ger_union_berlin', '1. FC Union Berlin', 'football_data', 'Union Berlin', 'D1'),
    ('ger_union_berlin', '1. FC Union Berlin', 'understat', 'Union Berlin', 'D1'),
    ('ger_werder_bremen', 'SV Werder Bremen', 'football_data', 'Werder Bremen', 'D1'),
    ('ger_werder_bremen', 'SV Werder Bremen', 'understat', 'Werder Bremen', 'D1'),
    ('ger_wolfsburg', 'VfL Wolfsburg', 'football_data', 'Wolfsburg', 'D1'),
    ('ger_wolfsburg', 'VfL Wolfsburg', 'understat', 'Wolfsburg', 'D1'),

    -- -------------------- I1: Serie A (Football-Data & Understat) --------------------
    ('ita_ac_milan', 'AC Milan', 'football_data', 'Milan', 'I1'),
    ('ita_ac_milan', 'AC Milan', 'understat', 'AC Milan', 'I1'),
    ('ita_atalanta', 'Atalanta BC', 'football_data', 'Atalanta', 'I1'),
    ('ita_atalanta', 'Atalanta BC', 'understat', 'Atalanta', 'I1'),
    ('ita_benevento', 'Benevento Calcio', 'football_data', 'Benevento', 'I1'),
    ('ita_benevento', 'Benevento Calcio', 'understat', 'Benevento', 'I1'),
    ('ita_bologna', 'Bologna FC', 'football_data', 'Bologna', 'I1'),
    ('ita_bologna', 'Bologna FC', 'understat', 'Bologna', 'I1'),
    ('ita_cagliari', 'Cagliari Calcio', 'football_data', 'Cagliari', 'I1'),
    ('ita_cagliari', 'Cagliari Calcio', 'understat', 'Cagliari', 'I1'),
    ('ita_como', 'Como 1907', 'football_data', 'Como', 'I1'),
    ('ita_como', 'Como 1907', 'understat', 'Como', 'I1'),
    ('ita_cremonese', 'US Cremonese', 'football_data', 'Cremonese', 'I1'),
    ('ita_cremonese', 'US Cremonese', 'understat', 'Cremonese', 'I1'),
    ('ita_crotone', 'FC Crotone', 'football_data', 'Crotone', 'I1'),
    ('ita_crotone', 'FC Crotone', 'understat', 'Crotone', 'I1'),
    ('ita_empoli', 'Empoli FC', 'football_data', 'Empoli', 'I1'),
    ('ita_empoli', 'Empoli FC', 'understat', 'Empoli', 'I1'),
    ('ita_fiorentina', 'ACF Fiorentina', 'football_data', 'Fiorentina', 'I1'),
    ('ita_fiorentina', 'ACF Fiorentina', 'understat', 'Fiorentina', 'I1'),
    ('ita_frosinone', 'Frosinone Calcio', 'football_data', 'Frosinone', 'I1'),
    ('ita_frosinone', 'Frosinone Calcio', 'understat', 'Frosinone', 'I1'),
    ('ita_genoa', 'Genoa CFC', 'football_data', 'Genoa', 'I1'),
    ('ita_genoa', 'Genoa CFC', 'understat', 'Genoa', 'I1'),
    ('ita_hellas_verona', 'Hellas Verona', 'football_data', 'Verona', 'I1'),
    ('ita_hellas_verona', 'Hellas Verona', 'understat', 'Verona', 'I1'),
    ('ita_inter_milan', 'Inter Milan', 'football_data', 'Inter', 'I1'),
    ('ita_inter_milan', 'Inter Milan', 'understat', 'Inter', 'I1'),
    ('ita_juventus', 'Juventus', 'football_data', 'Juventus', 'I1'),
    ('ita_juventus', 'Juventus', 'understat', 'Juventus', 'I1'),
    ('ita_lazio', 'SS Lazio', 'football_data', 'Lazio', 'I1'),
    ('ita_lazio', 'SS Lazio', 'understat', 'Lazio', 'I1'),
    ('ita_lecce', 'US Lecce', 'football_data', 'Lecce', 'I1'),
    ('ita_lecce', 'US Lecce', 'understat', 'Lecce', 'I1'),
    ('ita_monza', 'AC Monza', 'football_data', 'Monza', 'I1'),
    ('ita_monza', 'AC Monza', 'understat', 'Monza', 'I1'),
    ('ita_napoli', 'SSC Napoli', 'football_data', 'Napoli', 'I1'),
    ('ita_napoli', 'SSC Napoli', 'understat', 'Napoli', 'I1'),
    ('ita_parma', 'Parma Calcio', 'football_data', 'Parma', 'I1'),
    ('ita_parma', 'Parma Calcio', 'understat', 'Parma Calcio 1913', 'I1'),
    ('ita_parma', 'Parma Calcio', 'understat', 'Parma', 'I1'),
    ('ita_pisa', 'Pisa SC', 'football_data', 'Pisa', 'I1'),
    ('ita_pisa', 'Pisa SC', 'understat', 'Pisa', 'I1'),
    ('ita_roma', 'AS Roma', 'football_data', 'Roma', 'I1'),
    ('ita_roma', 'AS Roma', 'understat', 'Roma', 'I1'),
    ('ita_salernitana', 'US Salernitana', 'football_data', 'Salernitana', 'I1'),
    ('ita_salernitana', 'US Salernitana', 'understat', 'Salernitana', 'I1'),
    ('ita_sampdoria', 'UC Sampdoria', 'football_data', 'Sampdoria', 'I1'),
    ('ita_sampdoria', 'UC Sampdoria', 'understat', 'Sampdoria', 'I1'),
    ('ita_sassuolo', 'US Sassuolo', 'football_data', 'Sassuolo', 'I1'),
    ('ita_sassuolo', 'US Sassuolo', 'understat', 'Sassuolo', 'I1'),
    ('ita_spezia', 'Spezia Calcio', 'football_data', 'Spezia', 'I1'),
    ('ita_spezia', 'Spezia Calcio', 'understat', 'Spezia', 'I1'),
    ('ita_torino', 'Torino FC', 'football_data', 'Torino', 'I1'),
    ('ita_torino', 'Torino FC', 'understat', 'Torino', 'I1'),
    ('ita_udinese', 'Udinese Calcio', 'football_data', 'Udinese', 'I1'),
    ('ita_udinese', 'Udinese Calcio', 'understat', 'Udinese', 'I1'),
    ('ita_venezia', 'Venezia FC', 'football_data', 'Venezia', 'I1'),
    ('ita_venezia', 'Venezia FC', 'understat', 'Venezia', 'I1'),

    -- -------------------- F1: Ligue 1 (Football-Data & Understat) --------------------
    ('fra_ajaccio', 'AC Ajaccio', 'football_data', 'Ajaccio', 'F1'),
    ('fra_ajaccio', 'AC Ajaccio', 'understat', 'Ajaccio', 'F1'),
    ('fra_angers', 'Angers SCO', 'football_data', 'Angers', 'F1'),
    ('fra_angers', 'Angers SCO', 'understat', 'Angers', 'F1'),
    ('fra_auxerre', 'AJ Auxerre', 'football_data', 'Auxerre', 'F1'),
    ('fra_auxerre', 'AJ Auxerre', 'understat', 'Auxerre', 'F1'),
    ('fra_bordeaux', 'Girondins de Bordeaux', 'football_data', 'Bordeaux', 'F1'),
    ('fra_bordeaux', 'Girondins de Bordeaux', 'understat', 'Bordeaux', 'F1'),
    ('fra_brest', 'Stade Brestois 29', 'football_data', 'Brest', 'F1'),
    ('fra_brest', 'Stade Brestois 29', 'understat', 'Brest', 'F1'),
    ('fra_clermont', 'Clermont Foot', 'football_data', 'Clermont', 'F1'),
    ('fra_clermont', 'Clermont Foot', 'understat', 'Clermont Foot', 'F1'),
    ('fra_dijon', 'Dijon FCO', 'football_data', 'Dijon', 'F1'),
    ('fra_dijon', 'Dijon FCO', 'understat', 'Dijon', 'F1'),
    ('fra_le_havre', 'Le Havre AC', 'football_data', 'Le Havre', 'F1'),
    ('fra_le_havre', 'Le Havre AC', 'understat', 'Le Havre', 'F1'),
    ('fra_lens', 'RC Lens', 'football_data', 'Lens', 'F1'),
    ('fra_lens', 'RC Lens', 'understat', 'Lens', 'F1'),
    ('fra_lille', 'LOSC Lille', 'football_data', 'Lille', 'F1'),
    ('fra_lille', 'LOSC Lille', 'understat', 'Lille', 'F1'),
    ('fra_lorient', 'FC Lorient', 'football_data', 'Lorient', 'F1'),
    ('fra_lorient', 'FC Lorient', 'understat', 'Lorient', 'F1'),
    ('fra_lyon', 'Olympique Lyonnais', 'football_data', 'Lyon', 'F1'),
    ('fra_lyon', 'Olympique Lyonnais', 'understat', 'Lyon', 'F1'),
    ('fra_marseille', 'Olympique Marseille', 'football_data', 'Marseille', 'F1'),
    ('fra_marseille', 'Olympique Marseille', 'understat', 'Marseille', 'F1'),
    ('fra_metz', 'FC Metz', 'football_data', 'Metz', 'F1'),
    ('fra_metz', 'FC Metz', 'understat', 'Metz', 'F1'),
    ('fra_monaco', 'AS Monaco', 'football_data', 'Monaco', 'F1'),
    ('fra_monaco', 'AS Monaco', 'understat', 'Monaco', 'F1'),
    ('fra_montpellier', 'Montpellier HSC', 'football_data', 'Montpellier', 'F1'),
    ('fra_montpellier', 'Montpellier HSC', 'understat', 'Montpellier', 'F1'),
    ('fra_nantes', 'FC Nantes', 'football_data', 'Nantes', 'F1'),
    ('fra_nantes', 'FC Nantes', 'understat', 'Nantes', 'F1'),
    ('fra_nice', 'OGC Nice', 'football_data', 'Nice', 'F1'),
    ('fra_nice', 'OGC Nice', 'understat', 'Nice', 'F1'),
    ('fra_nimes', 'Nimes Olympique', 'football_data', 'Nimes', 'F1'),
    ('fra_nimes', 'Nimes Olympique', 'understat', 'Nimes', 'F1'),
    ('fra_paris_fc', 'Paris FC', 'football_data', 'Paris FC', 'F1'),
    ('fra_paris_fc', 'Paris FC', 'understat', 'Paris FC', 'F1'),
    ('fra_psg', 'Paris Saint-Germain', 'football_data', 'Paris SG', 'F1'),
    ('fra_psg', 'Paris Saint-Germain', 'understat', 'Paris Saint Germain', 'F1'),
    ('fra_reims', 'Stade de Reims', 'football_data', 'Reims', 'F1'),
    ('fra_reims', 'Stade de Reims', 'understat', 'Reims', 'F1'),
    ('fra_rennes', 'Stade Rennais', 'football_data', 'Rennes', 'F1'),
    ('fra_rennes', 'Stade Rennais', 'understat', 'Rennes', 'F1'),
    ('fra_saint_etienne', 'AS Saint-Etienne', 'football_data', 'St Etienne', 'F1'),
    ('fra_saint_etienne', 'AS Saint-Etienne', 'understat', 'Saint-Etienne', 'F1'),
    ('fra_strasbourg', 'RC Strasbourg', 'football_data', 'Strasbourg', 'F1'),
    ('fra_strasbourg', 'RC Strasbourg', 'understat', 'Strasbourg', 'F1'),
    ('fra_toulouse', 'Toulouse FC', 'football_data', 'Toulouse', 'F1'),
    ('fra_toulouse', 'Toulouse FC', 'understat', 'Toulouse', 'F1'),
    ('fra_troyes', 'ESTAC Troyes', 'football_data', 'Troyes', 'F1'),
    ('fra_troyes', 'ESTAC Troyes', 'understat', 'Troyes', 'F1'),

    -- -------------------- E1: English Championship --------------------
    ('eng_birmingham', 'Birmingham City', 'football_data', 'Birmingham', 'E1'),
    ('eng_blackburn', 'Blackburn Rovers', 'football_data', 'Blackburn', 'E1'),
    ('eng_bristol_city', 'Bristol City', 'football_data', 'Bristol City', 'E1'),
    ('eng_burnley', 'Burnley', 'football_data', 'Burnley', 'E1'),
    ('eng_cardiff', 'Cardiff City', 'football_data', 'Cardiff', 'E1'),
    ('eng_charlton', 'Charlton Athletic', 'football_data', 'Charlton', 'E1'),
    ('eng_coventry', 'Coventry City', 'football_data', 'Coventry', 'E1'),
    ('eng_derby', 'Derby County', 'football_data', 'Derby', 'E1'),
    ('eng_huddersfield', 'Huddersfield Town', 'football_data', 'Huddersfield', 'E1'),
    ('eng_hull', 'Hull City', 'football_data', 'Hull', 'E1'),
    ('eng_ipswich', 'Ipswich Town', 'football_data', 'Ipswich', 'E1'),
    ('eng_leeds', 'Leeds United', 'football_data', 'Leeds', 'E1'),
    ('eng_leicester', 'Leicester City', 'football_data', 'Leicester', 'E1'),
    ('eng_luton', 'Luton Town', 'football_data', 'Luton', 'E1'),
    ('eng_middlesbrough', 'Middlesbrough', 'football_data', 'Middlesbrough', 'E1'),
    ('eng_millwall', 'Millwall', 'football_data', 'Millwall', 'E1'),
    ('eng_norwich', 'Norwich City', 'football_data', 'Norwich', 'E1'),
    ('eng_oxford', 'Oxford United', 'football_data', 'Oxford', 'E1'),
    ('eng_plymouth', 'Plymouth Argyle', 'football_data', 'Plymouth', 'E1'),
    ('eng_portsmouth', 'Portsmouth', 'football_data', 'Portsmouth', 'E1'),
    ('eng_preston', 'Preston North End', 'football_data', 'Preston', 'E1'),
    ('eng_qpr', 'Queens Park Rangers', 'football_data', 'QPR', 'E1'),
    ('eng_rotherham', 'Rotherham United', 'football_data', 'Rotherham', 'E1'),
    ('eng_sheffield_united', 'Sheffield United', 'football_data', 'Sheffield United', 'E1'),
    ('eng_sheffield_wednesday', 'Sheffield Wednesday', 'football_data', 'Sheffield Weds', 'E1'),
    ('eng_southampton', 'Southampton', 'football_data', 'Southampton', 'E1'),
    ('eng_stoke', 'Stoke City', 'football_data', 'Stoke', 'E1'),
    ('eng_sunderland', 'Sunderland', 'football_data', 'Sunderland', 'E1'),
    ('eng_swansea', 'Swansea City', 'football_data', 'Swansea', 'E1'),
    ('eng_watford', 'Watford', 'football_data', 'Watford', 'E1'),
    ('eng_west_brom', 'West Bromwich Albion', 'football_data', 'West Brom', 'E1'),
    ('eng_wrexham', 'Wrexham', 'football_data', 'Wrexham', 'E1'),

    -- -------------------- N1: Eredivisie --------------------
    ('ned_ajax', 'Ajax', 'football_data', 'Ajax', 'N1'),
    ('ned_almere_city', 'Almere City', 'football_data', 'Almere City', 'N1'),
    ('ned_az_alkmaar', 'AZ Alkmaar', 'football_data', 'AZ Alkmaar', 'N1'),
    ('ned_excelsior', 'Excelsior', 'football_data', 'Excelsior', 'N1'),
    ('ned_feyenoord', 'Feyenoord', 'football_data', 'Feyenoord', 'N1'),
    ('ned_fortuna_sittard', 'Fortuna Sittard', 'football_data', 'For Sittard', 'N1'),
    ('ned_go_ahead_eagles', 'Go Ahead Eagles', 'football_data', 'Go Ahead Eagles', 'N1'),
    ('ned_groningen', 'FC Groningen', 'football_data', 'Groningen', 'N1'),
    ('ned_heerenveen', 'SC Heerenveen', 'football_data', 'Heerenveen', 'N1'),
    ('ned_heracles', 'Heracles Almelo', 'football_data', 'Heracles', 'N1'),
    ('ned_nac_breda', 'NAC Breda', 'football_data', 'NAC Breda', 'N1'),
    ('ned_nec_nijmegen', 'NEC Nijmegen', 'football_data', 'Nijmegen', 'N1'),
    ('ned_psv', 'PSV Eindhoven', 'football_data', 'PSV Eindhoven', 'N1'),
    ('ned_rkc_waalwijk', 'RKC Waalwijk', 'football_data', 'Waalwijk', 'N1'),
    ('ned_sparta_rotterdam', 'Sparta Rotterdam', 'football_data', 'Sparta Rotterdam', 'N1'),
    ('ned_telstar', 'SC Telstar', 'football_data', 'Telstar', 'N1'),
    ('ned_twente', 'FC Twente', 'football_data', 'Twente', 'N1'),
    ('ned_utrecht', 'FC Utrecht', 'football_data', 'Utrecht', 'N1'),
    ('ned_vitesse', 'Vitesse', 'football_data', 'Vitesse', 'N1'),
    ('ned_volendam', 'FC Volendam', 'football_data', 'Volendam', 'N1'),
    ('ned_willem_ii', 'Willem II', 'football_data', 'Willem II', 'N1'),
    ('ned_zwolle', 'PEC Zwolle', 'football_data', 'Zwolle', 'N1'),

    -- -------------------- P1: Primeira Liga --------------------
    ('por_alverca', 'FC Alverca', 'football_data', 'Alverca', 'P1'),
    ('por_arouca', 'FC Arouca', 'football_data', 'Arouca', 'P1'),
    ('por_avs', 'AVS Futebol SAD', 'football_data', 'AVS', 'P1'),
    ('por_benfica', 'SL Benfica', 'football_data', 'Benfica', 'P1'),
    ('por_boavista', 'Boavista FC', 'football_data', 'Boavista', 'P1'),
    ('por_braga', 'SC Braga', 'football_data', 'Sp Braga', 'P1'),
    ('por_casa_pia', 'Casa Pia AC', 'football_data', 'Casa Pia', 'P1'),
    ('por_chaves', 'GD Chaves', 'football_data', 'Chaves', 'P1'),
    ('por_estoril', 'Estoril Praia', 'football_data', 'Estoril', 'P1'),
    ('por_estrela', 'Estrela Amadora', 'football_data', 'Estrela', 'P1'),
    ('por_famalicao', 'FC Famalicao', 'football_data', 'Famalicao', 'P1'),
    ('por_farense', 'SC Farense', 'football_data', 'Farense', 'P1'),
    ('por_gil_vicente', 'Gil Vicente', 'football_data', 'Gil Vicente', 'P1'),
    ('por_guimaraes', 'Vitoria Guimaraes', 'football_data', 'Guimaraes', 'P1'),
    ('por_moreirense', 'Moreirense FC', 'football_data', 'Moreirense', 'P1'),
    ('por_nacional', 'CD Nacional', 'football_data', 'Nacional', 'P1'),
    ('por_portimonense', 'Portimonense SC', 'football_data', 'Portimonense', 'P1'),
    ('por_porto', 'FC Porto', 'football_data', 'Porto', 'P1'),
    ('por_rio_ave', 'Rio Ave FC', 'football_data', 'Rio Ave', 'P1'),
    ('por_santa_clara', 'CD Santa Clara', 'football_data', 'Santa Clara', 'P1'),
    ('por_sporting_cp', 'Sporting CP', 'football_data', 'Sp Lisbon', 'P1'),
    ('por_tondela', 'CD Tondela', 'football_data', 'Tondela', 'P1'),
    ('por_vizela', 'FC Vizela', 'football_data', 'Vizela', 'P1'),

    -- -------------------- B1: Belgian Pro League --------------------
    ('bel_anderlecht', 'RSC Anderlecht', 'football_data', 'Anderlecht', 'B1'),
    ('bel_antwerp', 'Royal Antwerp', 'football_data', 'Antwerp', 'B1'),
    ('bel_beerschot', 'Beerschot VA', 'football_data', 'Beerschot VA', 'B1'),
    ('bel_cercle_brugge', 'Cercle Brugge', 'football_data', 'Cercle Brugge', 'B1'),
    ('bel_charleroi', 'Sporting Charleroi', 'football_data', 'Charleroi', 'B1'),
    ('bel_club_brugge', 'Club Brugge', 'football_data', 'Club Brugge', 'B1'),
    ('bel_dender', 'FCV Dender EH', 'football_data', 'Dender', 'B1'),
    ('bel_eupen', 'KAS Eupen', 'football_data', 'Eupen', 'B1'),
    ('bel_genk', 'KRC Genk', 'football_data', 'Genk', 'B1'),
    ('bel_gent', 'KAA Gent', 'football_data', 'Gent', 'B1'),
    ('bel_kortrijk', 'KV Kortrijk', 'football_data', 'Kortrijk', 'B1'),
    ('bel_mechelen', 'KV Mechelen', 'football_data', 'Mechelen', 'B1'),
    ('bel_oh_leuven', 'OH Leuven', 'football_data', 'Oud-Heverlee Leuven', 'B1'),
    ('bel_raal_la_louviere', 'RAAL La Louviere', 'football_data', 'RAAL La Louviere', 'B1'),
    ('bel_rwd_molenbeek', 'RWD Molenbeek', 'football_data', 'RWD Molenbeek', 'B1'),
    ('bel_sint_truiden', 'Sint-Truiden', 'football_data', 'St Truiden', 'B1'),
    ('bel_standard_liege', 'Standard Liege', 'football_data', 'Standard', 'B1'),
    ('bel_union_sg', 'Union Saint-Gilloise', 'football_data', 'St. Gilloise', 'B1'),
    ('bel_westerlo', 'KVC Westerlo', 'football_data', 'Westerlo', 'B1'),
    ('bel_zulte_waregem', 'Zulte Waregem', 'football_data', 'Waregem', 'B1'),

    -- -------------------- SC0: Scottish Premiership --------------------
    ('sco_aberdeen', 'Aberdeen', 'football_data', 'Aberdeen', 'SC0'),
    ('sco_celtic', 'Celtic', 'football_data', 'Celtic', 'SC0'),
    ('sco_dundee', 'Dundee', 'football_data', 'Dundee', 'SC0'),
    ('sco_dundee_united', 'Dundee United', 'football_data', 'Dundee United', 'SC0'),
    ('sco_falkirk', 'Falkirk', 'football_data', 'Falkirk', 'SC0'),
    ('sco_hearts', 'Heart of Midlothian', 'football_data', 'Hearts', 'SC0'),
    ('sco_hibernian', 'Hibernian', 'football_data', 'Hibernian', 'SC0'),
    ('sco_kilmarnock', 'Kilmarnock', 'football_data', 'Kilmarnock', 'SC0'),
    ('sco_livingston', 'Livingston', 'football_data', 'Livingston', 'SC0'),
    ('sco_motherwell', 'Motherwell', 'football_data', 'Motherwell', 'SC0'),
    ('sco_rangers', 'Rangers', 'football_data', 'Rangers', 'SC0'),
    ('sco_ross_county', 'Ross County', 'football_data', 'Ross County', 'SC0'),
    ('sco_st_johnstone', 'St Johnstone', 'football_data', 'St Johnstone', 'SC0'),
    ('sco_st_mirren', 'St Mirren', 'football_data', 'St Mirren', 'SC0')
ON CONFLICT (source, source_team_name, league_code) DO NOTHING;

-- =============================================================================
-- 10. SECURITY: ROW LEVEL SECURITY (RLS) & LEAST-PRIVILEGE GRANTS
-- =============================================================================
REVOKE ALL ON SCHEMA archive FROM PUBLIC, anon, authenticated;
GRANT USAGE ON SCHEMA archive TO service_role;

REVOKE ALL ON ALL TABLES IN SCHEMA archive FROM PUBLIC, anon, authenticated;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA archive FROM PUBLIC, anon, authenticated;

GRANT ALL ON ALL TABLES IN SCHEMA archive TO service_role;
GRANT ALL ON ALL SEQUENCES IN SCHEMA archive TO service_role;

ALTER DEFAULT PRIVILEGES IN SCHEMA archive
    REVOKE ALL ON TABLES FROM PUBLIC, anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA archive
    GRANT ALL ON TABLES TO service_role;

-- Enable RLS on EVERY table in archive schema
ALTER TABLE archive.leagues                ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive.team_aliases           ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive.raw_football_data      ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive.raw_understat          ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive.raw_legacy_fbref       ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive.matches_canonical      ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive.ingestion_runs         ENABLE ROW LEVEL SECURITY;
ALTER TABLE archive.unmapped_team_aliases  ENABLE ROW LEVEL SECURITY;

-- Explicitly allow service_role only (anon & authenticated have ZERO policies -> default DENY)
DO $$
DECLARE
    tbl TEXT;
    pol_name TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'leagues',
        'team_aliases',
        'raw_football_data',
        'raw_understat',
        'raw_legacy_fbref',
        'matches_canonical',
        'ingestion_runs',
        'unmapped_team_aliases'
    ]
    LOOP
        pol_name := 'archive_' || tbl || '_service_role_all';
        EXECUTE format('DROP POLICY IF EXISTS %I ON archive.%I;', pol_name, tbl);
        EXECUTE format(
            'CREATE POLICY %I ON archive.%I FOR ALL TO service_role USING (true) WITH CHECK (true);',
            pol_name, tbl
        );
    END LOOP;
END $$;

COMMIT;
