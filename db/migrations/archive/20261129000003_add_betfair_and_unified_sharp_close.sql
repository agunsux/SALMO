-- =============================================================================
-- SALMO / HandicapLab — Phase 1: Betfair Exchange 2026+ Fallback & Unified Sharp Close
-- Migration: 20261129000003_add_betfair_and_unified_sharp_close.sql
-- Properties:
--   - Adds Betfair Exchange opening/closing columns (1X2, O/U 2.5, AH) and closing
--     market Max/Avg/Bet365 columns to archive.raw_football_data & matches_canonical
--   - Adds unified sharp benchmarks with strict precedence:
--       Pinnacle -> Betfair Exchange -> Closing Market Average
--   - Creates archive.backtest_runs (isolated from public schema, RLS enabled)
--   - Updates coverage & sharp-devigged views idempotently with security_invoker=true
-- =============================================================================

BEGIN;

-- =============================================================================
-- 1. EXTEND archive.raw_football_data
-- =============================================================================
ALTER TABLE archive.raw_football_data
    -- Betfair Exchange Opening Odds (1X2, O/U 2.5, AH)
    ADD COLUMN IF NOT EXISTS bfeh            NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfed            NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfea            NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfe_over_25     NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfe_under_25    NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfeahh          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfeaha          NUMERIC(8, 4),
    -- Betfair Exchange Closing Odds (1X2, O/U 2.5, AH)
    ADD COLUMN IF NOT EXISTS bfech           NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfecd           NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfeca           NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfec_over_25    NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfec_under_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfecahh         NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfecaha         NUMERIC(8, 4),
    -- Market Opening Averages (O/U 2.5 & AH)
    ADD COLUMN IF NOT EXISTS avg_over_25     NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_under_25    NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_ahh         NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_aha         NUMERIC(8, 4),
    -- Market Closing Max/Avg & Bet365 Closing O/U 2.5 + AH
    ADD COLUMN IF NOT EXISTS max_ch          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_cd          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_ca          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_ch          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_cd          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_ca          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365c_over_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365c_under_25  NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_c_over_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_c_under_25  NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_c_over_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_c_under_25  NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365cahh        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365caha        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_cahh        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_caha        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_cahh        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_caha        NUMERIC(8, 4),
    -- Optional Football-Data 2627+ xG columns
    ADD COLUMN IF NOT EXISTS fd_hxg          NUMERIC(6, 4),
    ADD COLUMN IF NOT EXISTS fd_axg          NUMERIC(6, 4);

-- =============================================================================
-- 2. EXTEND archive.matches_canonical WITH BETFAIR, CLOSING SOFT & UNIFIED SHARP
-- =============================================================================
ALTER TABLE archive.matches_canonical
    -- Betfair Exchange & Closing Market Execution Columns
    ADD COLUMN IF NOT EXISTS bfeh            NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfed            NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfea            NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfech           NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfecd           NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfeca           NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfe_over_25     NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfe_under_25    NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfec_over_25    NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfec_under_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfeahh          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfeaha          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfecahh         NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS bfecaha         NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_over_25     NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_under_25    NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_ahh         NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_aha         NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_ch          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_cd          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_ca          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_ch          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_cd          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_ca          NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365c_over_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365c_under_25  NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_c_over_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_c_under_25  NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_c_over_25   NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_c_under_25  NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365cahh        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS b365caha        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_cahh        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS max_caha        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_cahh        NUMERIC(8, 4),
    ADD COLUMN IF NOT EXISTS avg_caha        NUMERIC(8, 4),
    -- Unified Sharp Opening Probabilities (Pinnacle -> Betfair Exchange -> Market Avg)
    ADD COLUMN IF NOT EXISTS sharp_open_source_1x2      TEXT,
    ADD COLUMN IF NOT EXISTS sharp_open_prob_h          NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_open_prob_d          NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_open_prob_a          NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_open_source_ou25     TEXT,
    ADD COLUMN IF NOT EXISTS sharp_open_prob_over25     NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_open_prob_under25    NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_open_source_ah       TEXT,
    ADD COLUMN IF NOT EXISTS sharp_open_ah_line         NUMERIC(5, 2),
    ADD COLUMN IF NOT EXISTS sharp_open_prob_ah_home    NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_open_prob_ah_away    NUMERIC(7, 6),
    -- Unified Sharp Closing Probabilities (Pinnacle -> Betfair Exchange -> Closing Market Avg)
    ADD COLUMN IF NOT EXISTS sharp_close_source_1x2     TEXT,
    ADD COLUMN IF NOT EXISTS sharp_close_prob_h         NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_close_prob_d         NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_close_prob_a         NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_close_overround_1x2  NUMERIC(7, 5),
    ADD COLUMN IF NOT EXISTS sharp_close_source_ou25    TEXT,
    ADD COLUMN IF NOT EXISTS sharp_close_prob_over25    NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_close_prob_under25   NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_close_overround_ou25 NUMERIC(7, 5),
    ADD COLUMN IF NOT EXISTS sharp_close_source_ah      TEXT,
    ADD COLUMN IF NOT EXISTS sharp_close_ah_line        NUMERIC(5, 2),
    ADD COLUMN IF NOT EXISTS sharp_close_prob_ah_home   NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_close_prob_ah_away   NUMERIC(7, 6),
    ADD COLUMN IF NOT EXISTS sharp_close_overround_ah   NUMERIC(7, 5),
    ADD COLUMN IF NOT EXISTS has_sharp_close            BOOLEAN NOT NULL DEFAULT FALSE;

-- Add source enum and simplex invariants idempotently
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_mc_sharp_close_src_1x2') THEN
        ALTER TABLE archive.matches_canonical
            ADD CONSTRAINT chk_mc_sharp_close_src_1x2
            CHECK (sharp_close_source_1x2 IS NULL OR sharp_close_source_1x2 IN ('pinnacle', 'betfair_exchange', 'market_avg'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_mc_sharp_close_src_ou25') THEN
        ALTER TABLE archive.matches_canonical
            ADD CONSTRAINT chk_mc_sharp_close_src_ou25
            CHECK (sharp_close_source_ou25 IS NULL OR sharp_close_source_ou25 IN ('pinnacle', 'betfair_exchange', 'market_avg'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_mc_sharp_close_src_ah') THEN
        ALTER TABLE archive.matches_canonical
            ADD CONSTRAINT chk_mc_sharp_close_src_ah
            CHECK (sharp_close_source_ah IS NULL OR sharp_close_source_ah IN ('pinnacle', 'betfair_exchange', 'market_avg'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_mc_sharp_close_1x2_sum') THEN
        ALTER TABLE archive.matches_canonical
            ADD CONSTRAINT chk_mc_sharp_close_1x2_sum
            CHECK (sharp_close_prob_h IS NULL OR ABS((sharp_close_prob_h + sharp_close_prob_d + sharp_close_prob_a) - 1.0) <= 0.0001);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_mc_sharp_close_ou25_sum') THEN
        ALTER TABLE archive.matches_canonical
            ADD CONSTRAINT chk_mc_sharp_close_ou25_sum
            CHECK (sharp_close_prob_over25 IS NULL OR ABS((sharp_close_prob_over25 + sharp_close_prob_under25) - 1.0) <= 0.0001);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_mc_sharp_close_ah_sum') THEN
        ALTER TABLE archive.matches_canonical
            ADD CONSTRAINT chk_mc_sharp_close_ah_sum
            CHECK (sharp_close_prob_ah_home IS NULL OR ABS((sharp_close_prob_ah_home + sharp_close_prob_ah_away) - 1.0) <= 0.0001);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_archive_mc_sharp_close
    ON archive.matches_canonical (league_code, match_date)
    WHERE has_sharp_close = TRUE;

-- =============================================================================
-- 3. TABLE: archive.backtest_runs (Isolated quant experiment persistence)
-- =============================================================================
CREATE TABLE IF NOT EXISTS archive.backtest_runs (
    run_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experiment_name TEXT NOT NULL,
    split_type      TEXT NOT NULL,
    train_seasons   TEXT[] NOT NULL,
    val_seasons     TEXT[] NOT NULL,
    test_seasons    TEXT[] NOT NULL,
    total_matches   INT NOT NULL DEFAULT 0,
    summary_json    JSONB NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

REVOKE ALL ON archive.backtest_runs FROM PUBLIC, anon, authenticated;
GRANT ALL ON archive.backtest_runs TO service_role;
ALTER TABLE archive.backtest_runs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS archive_backtest_runs_service_role_all ON archive.backtest_runs;
CREATE POLICY archive_backtest_runs_service_role_all
    ON archive.backtest_runs FOR ALL TO service_role USING (true) WITH CHECK (true);

-- =============================================================================
-- 4. ANALYTICAL VIEWS: v_matches_sharp_devigged & updated v_archive_coverage_summary
-- =============================================================================
CREATE OR REPLACE VIEW archive.v_matches_sharp_devigged
WITH (security_invoker = true) AS
SELECT
    mc.match_uid,
    mc.league_code,
    l.league_name,
    l.country,
    l.tier,
    mc.season_code,
    mc.match_date,
    mc.kickoff_utc,
    mc.home_team_id,
    mc.away_team_id,
    mc.home_team_name,
    mc.away_team_name,
    mc.home_goals,
    mc.away_goals,
    (mc.home_goals + mc.away_goals) AS total_goals,
    mc.goal_diff,
    mc.outcome_1x2,
    mc.btts_yes,
    mc.over_25,
    mc.has_xg,
    mc.home_xg,
    mc.away_xg,
    mc.sharp_open_source_1x2,
    mc.sharp_open_prob_h,
    mc.sharp_open_prob_d,
    mc.sharp_open_prob_a,
    mc.sharp_close_source_1x2,
    mc.sharp_close_prob_h,
    mc.sharp_close_prob_d,
    mc.sharp_close_prob_a,
    mc.sharp_close_overround_1x2,
    (mc.sharp_close_prob_h - mc.sharp_open_prob_h) AS sharp_move_prob_h,
    mc.sharp_open_source_ou25,
    mc.sharp_open_prob_over25,
    mc.sharp_open_prob_under25,
    mc.sharp_close_source_ou25,
    mc.sharp_close_prob_over25,
    mc.sharp_close_prob_under25,
    mc.sharp_close_overround_ou25,
    mc.sharp_open_source_ah,
    mc.sharp_open_ah_line,
    mc.sharp_open_prob_ah_home,
    mc.sharp_open_prob_ah_away,
    mc.sharp_close_source_ah,
    mc.sharp_close_ah_line,
    mc.sharp_close_prob_ah_home,
    mc.sharp_close_prob_ah_away,
    mc.sharp_close_overround_ah,
    mc.b365_h,
    mc.b365_d,
    mc.b365_a,
    mc.b365_over_25,
    mc.b365_under_25,
    mc.b365_ahh,
    mc.b365_aha,
    mc.max_h,
    mc.max_d,
    mc.max_a,
    mc.max_over_25,
    mc.max_under_25,
    mc.max_ahh,
    mc.max_aha,
    mc.max_ch,
    mc.max_cd,
    mc.max_ca,
    mc.max_c_over_25,
    mc.max_c_under_25,
    mc.max_cahh,
    mc.max_caha,
    ah_h.outcome AS ah_close_home_outcome,
    ah_h.pnl_multiplier AS ah_close_home_multiplier,
    ah_a.outcome AS ah_close_away_outcome,
    ah_a.pnl_multiplier AS ah_close_away_multiplier
FROM archive.matches_canonical mc
JOIN archive.leagues l ON l.league_code = mc.league_code
LEFT JOIN LATERAL archive.settle_asian_handicap(
    mc.home_goals, mc.away_goals, mc.sharp_close_ah_line, 'home'
) ah_h ON mc.sharp_close_ah_line IS NOT NULL
LEFT JOIN LATERAL archive.settle_asian_handicap(
    mc.home_goals, mc.away_goals, -mc.sharp_close_ah_line, 'away'
) ah_a ON mc.sharp_close_ah_line IS NOT NULL
WHERE mc.has_sharp_close = TRUE;

-- Append unified sharp coverage columns at end of existing view definition
CREATE OR REPLACE VIEW archive.v_archive_coverage_summary
WITH (security_invoker = true) AS
SELECT
    mc.league_code,
    l.league_name,
    l.understat_slug IS NOT NULL AS expects_xg,
    mc.season_code,
    COUNT(*) AS total_matches,
    MIN(mc.match_date) AS first_match_date,
    MAX(mc.match_date) AS last_match_date,
    COUNT(*) FILTER (WHERE mc.has_pinnacle_close) AS pinnacle_close_matches,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE mc.has_pinnacle_close) / NULLIF(COUNT(*), 0),
        2
    ) AS pinnacle_close_pct,
    COUNT(*) FILTER (WHERE mc.has_xg) AS xg_matches,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE mc.has_xg) / NULLIF(COUNT(*), 0),
        2
    ) AS xg_coverage_pct,
    COUNT(*) FILTER (WHERE mc.ah_line_close IS NOT NULL) AS ah_close_matches,
    COUNT(*) FILTER (WHERE mc.pin_close_over25 IS NOT NULL) AS ou25_close_matches,
    COUNT(*) FILTER (WHERE mc.has_sharp_close) AS sharp_close_matches,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE mc.has_sharp_close) / NULLIF(COUNT(*), 0),
        2
    ) AS sharp_close_pct
FROM archive.matches_canonical mc
JOIN archive.leagues l ON l.league_code = mc.league_code
GROUP BY mc.league_code, l.league_name, (l.understat_slug IS NOT NULL), mc.season_code
ORDER BY mc.league_code, mc.season_code;

REVOKE ALL ON archive.v_matches_sharp_devigged    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON archive.v_archive_coverage_summary  FROM PUBLIC, anon, authenticated;
GRANT SELECT ON archive.v_matches_sharp_devigged   TO service_role;
GRANT SELECT ON archive.v_archive_coverage_summary TO service_role;

COMMIT;
