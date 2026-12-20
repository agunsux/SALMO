-- =============================================================================
-- SALMO / HandicapLab — Phase 10.8A: Seed Batch-3 /new/*.csv Candidate Leagues
-- Migration: 20261220000001_seed_batch3_archive_leagues.sql
-- Scope: archive.leagues ONLY (never touches public production tables or live scanner)
-- =============================================================================

BEGIN;

INSERT INTO archive.leagues (league_code, league_name, country, tier, understat_slug, api_football_league_id, is_active)
VALUES
    ('AUT', 'Bundesliga',   'Austria',     1, NULL, 218, TRUE),
    ('DNK', 'Superliga',    'Denmark',     1, NULL, 119, TRUE),
    ('JPN', 'J1 League',    'Japan',       1, NULL,  98, TRUE),
    ('POL', 'Ekstraklasa',  'Poland',      1, NULL, 106, TRUE),
    ('SWZ', 'Super League', 'Switzerland', 1, NULL, 207, TRUE)
ON CONFLICT (league_code) DO NOTHING;

COMMIT;
