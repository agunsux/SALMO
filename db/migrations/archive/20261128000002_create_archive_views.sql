-- =============================================================================
-- SALMO / HandicapLab — Historical Football Data Archive Analytical Views
-- Migration: 20261128000002_create_archive_views.sql
-- Properties:
--   - Pure SQL Asian Handicap quarter-line settlement function
--   - De-vigged Pinnacle view with closing line movement & soft-vs-sharp spreads
--   - Strict Point-in-Time (PIT) team rolling features view (ROWS ... 1 PRECEDING)
--   - Coverage summary view for CLI verification & storage telemetry
--   - security_invoker = true so RLS & role grants are never bypassed
-- =============================================================================

BEGIN;

-- =============================================================================
-- 1. PURE FUNCTION: archive.settle_asian_handicap
-- Supports full (0, +/-1), half (+/-0.5, +/-1.5), and quarter (+/-0.25, +/-0.75) lines.
-- Returns outcome ('WIN'|'HALF_WIN'|'PUSH'|'HALF_LOSS'|'LOSS') and stake-unit multiplier.
-- =============================================================================
CREATE OR REPLACE FUNCTION archive.settle_asian_handicap(
    p_home_goals INT,
    p_away_goals INT,
    p_line NUMERIC,
    p_side TEXT
)
RETURNS TABLE(outcome TEXT, pnl_multiplier NUMERIC)
LANGUAGE plpgsql
IMMUTABLE
STRICT
AS $$
DECLARE
    v_side     TEXT := LOWER(TRIM(p_side));
    v_diff     NUMERIC;
    v_eff_line NUMERIC;
    v_quarter  NUMERIC;
    v_adj1     NUMERIC;
    v_adj2     NUMERIC;
    v_r1       INT;
    v_r2       INT;
    v_sum      INT;
BEGIN
    IF v_side NOT IN ('home', 'away') THEN
        RAISE EXCEPTION 'Invalid AH side: %. Expected home or away.', p_side;
    END IF;

    IF v_side = 'home' THEN
        v_diff := (p_home_goals - p_away_goals)::NUMERIC;
        v_eff_line := p_line;
    ELSE
        v_diff := (p_away_goals - p_home_goals)::NUMERIC;
        -- In Football-Data convention, AHh / AHCh is expressed for the home team.
        -- For the away side, if caller passes the away handicap directly, callers must
        -- negate the home line first; here p_line is interpreted as the selected side's line.
        v_eff_line := p_line;
    END IF;

    -- Detect quarter lines (.25 or .75)
    v_quarter := ABS(v_eff_line * 4 - ROUND(v_eff_line * 4));
    IF v_quarter > 0.001 THEN
        RAISE EXCEPTION 'Unsupported AH line increment: % (must be multiple of 0.25)', p_line;
    END IF;

    IF MOD(ROUND(ABS(v_eff_line) * 4)::INT, 2) = 1 THEN
        -- Quarter line splits 50/50 onto (line - 0.25) and (line + 0.25)
        v_adj1 := v_diff + (v_eff_line - 0.25);
        v_adj2 := v_diff + (v_eff_line + 0.25);

        v_r1 := CASE WHEN v_adj1 > 0 THEN 1 WHEN v_adj1 < 0 THEN -1 ELSE 0 END;
        v_r2 := CASE WHEN v_adj2 > 0 THEN 1 WHEN v_adj2 < 0 THEN -1 ELSE 0 END;
        v_sum := v_r1 + v_r2;

        IF v_sum = 2 THEN
            RETURN QUERY SELECT 'WIN'::TEXT, 1.0::NUMERIC;
        ELSIF v_sum = 1 THEN
            RETURN QUERY SELECT 'HALF_WIN'::TEXT, 0.5::NUMERIC;
        ELSIF v_sum = 0 THEN
            RETURN QUERY SELECT 'PUSH'::TEXT, 0.0::NUMERIC;
        ELSIF v_sum = -1 THEN
            RETURN QUERY SELECT 'HALF_LOSS'::TEXT, -0.5::NUMERIC;
        ELSE
            RETURN QUERY SELECT 'LOSS'::TEXT, -1.0::NUMERIC;
        END IF;
    ELSE
        v_adj1 := v_diff + v_eff_line;
        IF v_adj1 > 0 THEN
            RETURN QUERY SELECT 'WIN'::TEXT, 1.0::NUMERIC;
        ELSIF v_adj1 < 0 THEN
            RETURN QUERY SELECT 'LOSS'::TEXT, -1.0::NUMERIC;
        ELSE
            RETURN QUERY SELECT 'PUSH'::TEXT, 0.0::NUMERIC;
        END IF;
    END IF;
END;
$$;

-- =============================================================================
-- 2. VIEW: archive.v_matches_pinnacle_devigged
-- Filtered analytical view for Pinnacle closing markets, CLV/line movement, and settlement
-- =============================================================================
CREATE OR REPLACE VIEW archive.v_matches_pinnacle_devigged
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
    mc.home_npxg,
    mc.away_npxg,
    -- Pinnacle 1X2 (Shin)
    mc.pin_open_h,
    mc.pin_open_d,
    mc.pin_open_a,
    mc.pin_close_h,
    mc.pin_close_d,
    mc.pin_close_a,
    mc.pin_open_prob_h,
    mc.pin_open_prob_d,
    mc.pin_open_prob_a,
    mc.pin_close_prob_h,
    mc.pin_close_prob_d,
    mc.pin_close_prob_a,
    mc.pin_overround_1x2_close,
    (mc.pin_close_prob_h - mc.pin_open_prob_h) AS pin_move_prob_h,
    (mc.pin_close_prob_a - mc.pin_open_prob_a) AS pin_move_prob_a,
    -- Pinnacle OU 2.5 (Power)
    mc.pin_open_over25,
    mc.pin_open_under25,
    mc.pin_close_over25,
    mc.pin_close_under25,
    mc.pin_open_prob_over25,
    mc.pin_open_prob_under25,
    mc.pin_close_prob_over25,
    mc.pin_close_prob_under25,
    mc.pin_overround_ou25_close,
    (mc.pin_close_prob_over25 - mc.pin_open_prob_over25) AS pin_move_prob_over25,
    -- Pinnacle Asian Handicap (Power)
    mc.ah_line_open,
    mc.pin_open_ah_home,
    mc.pin_open_ah_away,
    mc.ah_line_close,
    mc.pin_close_ah_home,
    mc.pin_close_ah_away,
    mc.pin_open_prob_ah_home,
    mc.pin_open_prob_ah_away,
    mc.pin_close_prob_ah_home,
    mc.pin_close_prob_ah_away,
    mc.pin_overround_ah_close,
    -- Soft / Retail vs Pinnacle Close Implied Edge (raw EV at Bet365 odds vs Pinnacle fair prob)
    CASE
        WHEN mc.b365_h > 1.0 AND mc.pin_close_prob_h IS NOT NULL
        THEN ROUND((mc.pin_close_prob_h * mc.b365_h - 1.0)::NUMERIC, 6)
        ELSE NULL
    END AS b365_ev_1x2_home_vs_pin_close,
    CASE
        WHEN mc.b365_over_25 > 1.0 AND mc.pin_close_prob_over25 IS NOT NULL
        THEN ROUND((mc.pin_close_prob_over25 * mc.b365_over_25 - 1.0)::NUMERIC, 6)
        ELSE NULL
    END AS b365_ev_over25_vs_pin_close,
    -- Pre-computed AH closing settlement outcomes (home line = ah_line_close; away line = -ah_line_close)
    ah_h.outcome AS ah_close_home_outcome,
    ah_h.pnl_multiplier AS ah_close_home_multiplier,
    ah_a.outcome AS ah_close_away_outcome,
    ah_a.pnl_multiplier AS ah_close_away_multiplier
FROM archive.matches_canonical mc
JOIN archive.leagues l ON l.league_code = mc.league_code
LEFT JOIN LATERAL archive.settle_asian_handicap(
    mc.home_goals, mc.away_goals, mc.ah_line_close, 'home'
) ah_h ON mc.ah_line_close IS NOT NULL
LEFT JOIN LATERAL archive.settle_asian_handicap(
    mc.home_goals, mc.away_goals, -mc.ah_line_close, 'away'
) ah_a ON mc.ah_line_close IS NOT NULL
WHERE mc.has_pinnacle_close = TRUE;

-- =============================================================================
-- 3. VIEW: archive.v_team_match_history_pit (ZERO LOOK-AHEAD BIAS)
-- Strictly causal rolling windows using ROWS BETWEEN N PRECEDING AND 1 PRECEDING.
-- Current match outcomes NEVER enter the rolling feature columns of the same row.
-- =============================================================================
CREATE OR REPLACE VIEW archive.v_team_match_history_pit
WITH (security_invoker = true) AS
WITH team_matches AS (
    SELECT
        mc.match_uid,
        mc.league_code,
        mc.season_code,
        mc.match_date,
        mc.kickoff_utc,
        mc.home_team_id AS team_id,
        mc.home_team_name AS team_name,
        mc.away_team_id AS opponent_id,
        TRUE AS is_home,
        mc.home_goals AS goals_for,
        mc.away_goals AS goals_against,
        mc.home_xg AS xg_for,
        mc.away_xg AS xg_against,
        mc.home_npxg AS npxg_for,
        mc.away_npxg AS npxg_against,
        mc.home_shots AS shots_for,
        mc.away_shots AS shots_against,
        mc.home_ppda AS ppda,
        CASE
            WHEN mc.home_goals > mc.away_goals THEN 3
            WHEN mc.home_goals = mc.away_goals THEN 1
            ELSE 0
        END AS points
    FROM archive.matches_canonical mc
    UNION ALL
    SELECT
        mc.match_uid,
        mc.league_code,
        mc.season_code,
        mc.match_date,
        mc.kickoff_utc,
        mc.away_team_id AS team_id,
        mc.away_team_name AS team_name,
        mc.home_team_id AS opponent_id,
        FALSE AS is_home,
        mc.away_goals AS goals_for,
        mc.home_goals AS goals_against,
        mc.away_xg AS xg_for,
        mc.home_xg AS xg_against,
        mc.away_npxg AS npxg_for,
        mc.home_npxg AS npxg_against,
        mc.away_shots AS shots_for,
        mc.home_shots AS shots_against,
        mc.away_ppda AS ppda,
        CASE
            WHEN mc.away_goals > mc.home_goals THEN 3
            WHEN mc.away_goals = mc.home_goals THEN 1
            ELSE 0
        END AS points
    FROM archive.matches_canonical mc
)
SELECT
    tm.match_uid,
    tm.league_code,
    tm.season_code,
    tm.match_date,
    tm.kickoff_utc,
    tm.team_id,
    tm.team_name,
    tm.opponent_id,
    tm.is_home,
    tm.goals_for,
    tm.goals_against,
    tm.xg_for,
    tm.xg_against,
    tm.points,
    -- Strictly point-in-time rolling windows (1 PRECEDING excludes current match!)
    COUNT(*) OVER w_all_prior AS prior_matches_played,
    ROUND(AVG(tm.goals_for)     OVER w_prev5, 4) AS pit_rolling5_gf,
    ROUND(AVG(tm.goals_against) OVER w_prev5, 4) AS pit_rolling5_ga,
    ROUND(AVG(tm.xg_for)        OVER w_prev5, 4) AS pit_rolling5_xg_for,
    ROUND(AVG(tm.xg_against)    OVER w_prev5, 4) AS pit_rolling5_xg_against,
    ROUND(AVG(tm.npxg_for)      OVER w_prev5, 4) AS pit_rolling5_npxg_for,
    ROUND(AVG(tm.npxg_against)  OVER w_prev5, 4) AS pit_rolling5_npxg_against,
    ROUND(AVG(tm.points)        OVER w_prev5, 4) AS pit_rolling5_ppg,
    ROUND(AVG(tm.goals_for)     OVER w_prev10, 4) AS pit_rolling10_gf,
    ROUND(AVG(tm.goals_against) OVER w_prev10, 4) AS pit_rolling10_ga,
    ROUND(AVG(tm.xg_for)        OVER w_prev10, 4) AS pit_rolling10_xg_for,
    ROUND(AVG(tm.xg_against)    OVER w_prev10, 4) AS pit_rolling10_xg_against,
    ROUND(AVG(tm.points)        OVER w_prev10, 4) AS pit_rolling10_ppg
FROM team_matches tm
WINDOW
    w_all_prior AS (
        PARTITION BY tm.team_id
        ORDER BY tm.match_date ASC, tm.kickoff_utc ASC NULLS LAST, tm.match_uid ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ),
    w_prev5 AS (
        PARTITION BY tm.team_id
        ORDER BY tm.match_date ASC, tm.kickoff_utc ASC NULLS LAST, tm.match_uid ASC
        ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING
    ),
    w_prev10 AS (
        PARTITION BY tm.team_id
        ORDER BY tm.match_date ASC, tm.kickoff_utc ASC NULLS LAST, tm.match_uid ASC
        ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING
    );

-- =============================================================================
-- 4. VIEW: archive.v_archive_coverage_summary
-- Per-league, per-season diagnostics for `cli.py verify`
-- =============================================================================
-- A later migration may have appended columns. PostgreSQL cannot replace a
-- view with a shorter column list, so preserve that newer definition on replay.
DO $migration$
BEGIN
IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
    WHERE table_schema = 'archive'
      AND table_name = 'v_archive_coverage_summary'
      AND ordinal_position > 13
) THEN
EXECUTE $view$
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
    COUNT(*) FILTER (WHERE mc.pin_close_over25 IS NOT NULL) AS ou25_close_matches
FROM archive.matches_canonical mc
JOIN archive.leagues l ON l.league_code = mc.league_code
GROUP BY mc.league_code, l.league_name, (l.understat_slug IS NOT NULL), mc.season_code
ORDER BY mc.league_code, mc.season_code
$view$;
END IF;
END;
$migration$;

-- =============================================================================
-- 5. VIEW & FUNCTION SECURITY GRANTS
-- =============================================================================
REVOKE ALL ON archive.v_matches_pinnacle_devigged FROM PUBLIC, anon, authenticated;
REVOKE ALL ON archive.v_team_match_history_pit    FROM PUBLIC, anon, authenticated;
REVOKE ALL ON archive.v_archive_coverage_summary  FROM PUBLIC, anon, authenticated;

GRANT SELECT ON archive.v_matches_pinnacle_devigged TO service_role;
GRANT SELECT ON archive.v_team_match_history_pit    TO service_role;
GRANT SELECT ON archive.v_archive_coverage_summary  TO service_role;

REVOKE ALL ON FUNCTION archive.settle_asian_handicap(INT, INT, NUMERIC, TEXT) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION archive.settle_asian_handicap(INT, INT, NUMERIC, TEXT) TO service_role;

COMMIT;
