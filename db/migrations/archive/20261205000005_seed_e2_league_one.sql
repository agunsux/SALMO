-- =============================================================================
-- SALMO / HandicapLab — Seed E2 (England League One) into Isolated Archive Schema
-- Migration: 20261205000005_seed_e2_league_one.sql
-- Scope: archive.leagues ONLY (never touches public production tables or live scanner)
-- =============================================================================

BEGIN;

INSERT INTO archive.leagues (league_code, league_name, country, tier, understat_slug, api_football_league_id, is_active)
VALUES
    ('E2', 'League One', 'England', 2, NULL, 41, TRUE)
ON CONFLICT (league_code) DO UPDATE SET
    league_name            = EXCLUDED.league_name,
    country                = EXCLUDED.country,
    tier                   = EXCLUDED.tier,
    understat_slug         = EXCLUDED.understat_slug,
    api_football_league_id = EXCLUDED.api_football_league_id,
    is_active              = EXCLUDED.is_active;

COMMIT;
