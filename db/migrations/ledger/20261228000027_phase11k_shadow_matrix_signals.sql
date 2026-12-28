-- Phase 11K: Isolated SHADOW-Only Multi-Market Signal Logger (DIRECT_SHARP + MATRIX_DERIVED).
-- Strictly idempotent and additive. Zero DDL/DML/trigger touches on public ledger tables.
-- Review-only artifact until explicitly approved for production apply.

CREATE TABLE IF NOT EXISTS public.salmo_shadow_matrix_signals (
    signal_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    observed_at timestamptz NOT NULL,
    fixture_key text NOT NULL,
    league_code text NOT NULL,
    home_team text NOT NULL,
    away_team text NOT NULL,
    kickoff_utc timestamptz NOT NULL,
    provider text NOT NULL CHECK (provider IN ('the-odds-api', 'oddspapi')),
    market text NOT NULL CHECK (market IN ('ML', 'AH', 'OU', 'BTTS')),
    selection text NOT NULL,
    line numeric(6,3),
    line_key text NOT NULL DEFAULT 'NONE',
    experiment_rule_version text NOT NULL DEFAULT 'phase11k_v1',
    pricing_type text NOT NULL CHECK (pricing_type IN ('DIRECT_SHARP', 'MATRIX_DERIVED')),
    pricing_source text NOT NULL,
    sharp_source text NOT NULL CHECK (sharp_source = 'pinnacle'),
    best_bookmaker text NOT NULL,
    best_soft_odds numeric NOT NULL CHECK (best_soft_odds > 1 AND best_soft_odds < 'Infinity'::numeric),
    soft_median_odds numeric CHECK (soft_median_odds > 1 AND soft_median_odds < 'Infinity'::numeric),
    soft_book_count integer NOT NULL CHECK (soft_book_count > 0),
    is_outlier boolean NOT NULL,
    median_premium_pct numeric,
    pinnacle_quote_at timestamptz,
    soft_quote_at timestamptz,
    quote_ts_source text NOT NULL CHECK (
        quote_ts_source IN ('provider_bookmaker_changed_at', 'partial_provider_timestamp', 'unavailable')
    ),
    fair_odds numeric NOT NULL CHECK (fair_odds > 1 AND fair_odds < 'Infinity'::numeric),
    fair_prob numeric NOT NULL CHECK (fair_prob > 0 AND fair_prob < 1),
    active_stake_r numeric NOT NULL CHECK (active_stake_r > 0 AND active_stake_r <= 1),
    true_ev_pct numeric NOT NULL CHECK (true_ev_pct >= 2.0 AND true_ev_pct <= 15.0),
    naive_ev_pct numeric NOT NULL,
    quarter_kelly_pct numeric NOT NULL CHECK (quarter_kelly_pct >= 0),
    fit_rmse numeric CHECK (fit_rmse IS NULL OR fit_rmse >= 0),
    implied_lh numeric(8,5),
    implied_la numeric(8,5),
    archive_lh numeric(8,5),
    archive_la numeric(8,5),
    closing_sharp_fair_odds numeric CHECK (
        closing_sharp_fair_odds IS NULL
        OR (closing_sharp_fair_odds > 1 AND closing_sharp_fair_odds < 'Infinity'::numeric)
    ),
    closing_source text CHECK (
        closing_source IS NULL
        OR closing_source IN ('oddspapi_historical_pinnacle', 'shadow_ev_last_pinnacle', 'archive_pinnacle_close')
    ),
    closing_captured_at timestamptz,
    clv_pct numeric,
    naive_clv_pct numeric,
    final_home_goals integer CHECK (final_home_goals IS NULL OR final_home_goals >= 0),
    final_away_goals integer CHECK (final_away_goals IS NULL OR final_away_goals >= 0),
    settled_result text CHECK (
        settled_result IS NULL
        OR settled_result IN ('WIN', 'HALF_WIN', 'PUSH', 'HALF_LOSS', 'LOSS', 'VOID')
    ),
    pnl_units numeric,
    settled_at timestamptz,
    CHECK (line_key = CASE WHEN line IS NULL THEN 'NONE' ELSE line::text END),
    CHECK (observed_at < kickoff_utc),
    CHECK (
        soft_book_count >= 3
        OR (soft_median_odds IS NULL AND median_premium_pct IS NULL AND is_outlier = false)
    ),
    CHECK (NOT (pricing_type = 'MATRIX_DERIVED') OR true_ev_pct >= 3.0),
    CHECK (NOT (market = 'BTTS' AND selection = 'NO' AND pricing_type = 'MATRIX_DERIVED') OR true_ev_pct >= 5.0),
    UNIQUE (fixture_key, market, selection, line_key, pricing_type, provider, observed_at)
);

CREATE INDEX IF NOT EXISTS salmo_shadow_matrix_kickoff_idx
    ON public.salmo_shadow_matrix_signals(kickoff_utc);
CREATE INDEX IF NOT EXISTS salmo_shadow_matrix_group_idx
    ON public.salmo_shadow_matrix_signals(experiment_rule_version, market, pricing_type, is_outlier);
CREATE INDEX IF NOT EXISTS salmo_shadow_matrix_pending_idx
    ON public.salmo_shadow_matrix_signals(kickoff_utc)
    WHERE settled_at IS NULL;
CREATE INDEX IF NOT EXISTS salmo_shadow_matrix_fixture_idx
    ON public.salmo_shadow_matrix_signals(fixture_key);

ALTER TABLE public.salmo_shadow_matrix_signals ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.salmo_shadow_matrix_signals FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE ON public.salmo_shadow_matrix_signals TO service_role;

CREATE OR REPLACE FUNCTION public.salmo_phase11k_guard_shadow_matrix() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' OR TG_OP = 'TRUNCATE' THEN
        RAISE EXCEPTION 'Phase 11K shadow matrix signals are immutable: % is forbidden', TG_OP;
    END IF;

    IF OLD.settled_at IS NOT NULL THEN
        RAISE EXCEPTION 'Phase 11K shadow matrix signal % is already settled and immutable', OLD.signal_id;
    END IF;

    IF NEW.settled_at IS NULL THEN
        RAISE EXCEPTION 'Phase 11K shadow matrix UPDATE must populate settled_at';
    END IF;

    IF NEW.signal_id IS DISTINCT FROM OLD.signal_id
       OR NEW.observed_at IS DISTINCT FROM OLD.observed_at
       OR NEW.fixture_key IS DISTINCT FROM OLD.fixture_key
       OR NEW.league_code IS DISTINCT FROM OLD.league_code
       OR NEW.home_team IS DISTINCT FROM OLD.home_team
       OR NEW.away_team IS DISTINCT FROM OLD.away_team
       OR NEW.kickoff_utc IS DISTINCT FROM OLD.kickoff_utc
       OR NEW.provider IS DISTINCT FROM OLD.provider
       OR NEW.market IS DISTINCT FROM OLD.market
       OR NEW.selection IS DISTINCT FROM OLD.selection
       OR NEW.line IS DISTINCT FROM OLD.line
       OR NEW.line_key IS DISTINCT FROM OLD.line_key
       OR NEW.experiment_rule_version IS DISTINCT FROM OLD.experiment_rule_version
       OR NEW.pricing_type IS DISTINCT FROM OLD.pricing_type
       OR NEW.pricing_source IS DISTINCT FROM OLD.pricing_source
       OR NEW.sharp_source IS DISTINCT FROM OLD.sharp_source
       OR NEW.best_bookmaker IS DISTINCT FROM OLD.best_bookmaker
       OR NEW.best_soft_odds IS DISTINCT FROM OLD.best_soft_odds
       OR NEW.soft_median_odds IS DISTINCT FROM OLD.soft_median_odds
       OR NEW.soft_book_count IS DISTINCT FROM OLD.soft_book_count
       OR NEW.is_outlier IS DISTINCT FROM OLD.is_outlier
       OR NEW.median_premium_pct IS DISTINCT FROM OLD.median_premium_pct
       OR NEW.pinnacle_quote_at IS DISTINCT FROM OLD.pinnacle_quote_at
       OR NEW.soft_quote_at IS DISTINCT FROM OLD.soft_quote_at
       OR NEW.quote_ts_source IS DISTINCT FROM OLD.quote_ts_source
       OR NEW.fair_odds IS DISTINCT FROM OLD.fair_odds
       OR NEW.fair_prob IS DISTINCT FROM OLD.fair_prob
       OR NEW.active_stake_r IS DISTINCT FROM OLD.active_stake_r
       OR NEW.true_ev_pct IS DISTINCT FROM OLD.true_ev_pct
       OR NEW.naive_ev_pct IS DISTINCT FROM OLD.naive_ev_pct
       OR NEW.quarter_kelly_pct IS DISTINCT FROM OLD.quarter_kelly_pct
       OR NEW.fit_rmse IS DISTINCT FROM OLD.fit_rmse
       OR NEW.implied_lh IS DISTINCT FROM OLD.implied_lh
       OR NEW.implied_la IS DISTINCT FROM OLD.implied_la
       OR NEW.archive_lh IS DISTINCT FROM OLD.archive_lh
       OR NEW.archive_la IS DISTINCT FROM OLD.archive_la THEN
        RAISE EXCEPTION 'Phase 11K pre-match signal fields are immutable on settlement';
    END IF;

    RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION public.salmo_phase11k_guard_shadow_matrix() FROM PUBLIC, anon, authenticated;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgrelid = 'public.salmo_shadow_matrix_signals'::regclass
          AND tgname = 'salmo_phase11k_shadow_matrix_immutable'
          AND NOT tgisinternal
    ) THEN
        CREATE TRIGGER salmo_phase11k_shadow_matrix_immutable
            BEFORE UPDATE OR DELETE ON public.salmo_shadow_matrix_signals
            FOR EACH ROW
            EXECUTE FUNCTION public.salmo_phase11k_guard_shadow_matrix();
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_trigger
        WHERE tgrelid = 'public.salmo_shadow_matrix_signals'::regclass
          AND tgname = 'salmo_phase11k_shadow_matrix_no_truncate'
          AND NOT tgisinternal
    ) THEN
        CREATE TRIGGER salmo_phase11k_shadow_matrix_no_truncate
            BEFORE TRUNCATE ON public.salmo_shadow_matrix_signals
            FOR EACH STATEMENT
            EXECUTE FUNCTION public.salmo_phase11k_guard_shadow_matrix();
    END IF;
END;
$$;
