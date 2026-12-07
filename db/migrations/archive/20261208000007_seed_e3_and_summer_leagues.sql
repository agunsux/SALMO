-- =============================================================================
-- SALMO / HandicapLab — Seed E3 & Summer Candidate Leagues into Isolated Archive Schema
-- Migration: 20261208000007_seed_e3_and_summer_leagues.sql
-- Scope: archive.leagues ONLY (never touches public production tables or live scanner)
-- =============================================================================

BEGIN;

INSERT INTO archive.leagues (league_code, league_name, country, tier, understat_slug, api_football_league_id, is_active)
VALUES
    ('E3',  'League Two',           'England', 2, NULL, 42,  TRUE),
    ('USA', 'Major League Soccer',  'USA',     1, NULL, 253, TRUE),
    ('BRA', 'Serie A',              'Brazil',  1, NULL, 71,  TRUE),
    ('SWE', 'Allsvenskan',          'Sweden',  1, NULL, 113, TRUE),
    ('NOR', 'Eliteserien',          'Norway',  1, NULL, 103, TRUE),
    ('DNK', 'Superliga',            'Denmark', 1, NULL, 119, TRUE)
ON CONFLICT (league_code) DO UPDATE SET
    league_name            = EXCLUDED.league_name,
    country                = EXCLUDED.country,
    tier                   = EXCLUDED.tier,
    understat_slug         = EXCLUDED.understat_slug,
    api_football_league_id = EXCLUDED.api_football_league_id,
    is_active              = EXCLUDED.is_active;

COMMIT;
