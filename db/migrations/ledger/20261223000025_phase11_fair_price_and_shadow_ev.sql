-- Phase 11: derived-only Radar and isolated append-only research.
-- Apply this file inside one caller-owned transaction. No legacy ledger DDL/DML.
CREATE TABLE IF NOT EXISTS public.salmo_fair_price_snapshots (
    fixture_key text NOT NULL,
    slug text NOT NULL,
    league_code text NOT NULL CHECK (league_code IN ('E0','E1','E2','E3','I1','I2','D1','T1')),
    home_team text NOT NULL,
    away_team text NOT NULL,
    kickoff_utc timestamptz NOT NULL,
    market text NOT NULL CHECK (market IN ('ML','AH')),
    selection text NOT NULL,
    line numeric(6,3),
    line_key text NOT NULL DEFAULT 'NONE',
    sharp_fair_odds numeric NOT NULL CHECK (sharp_fair_odds > 1 AND sharp_fair_odds < 'Infinity'::numeric),
    fair_prob numeric NOT NULL CHECK (fair_prob > 0 AND fair_prob < 1),
    min_playable_odds numeric NOT NULL,
    strong_value_odds numeric NOT NULL,
    model_fair_odds numeric,
    model_prob numeric CHECK (model_prob > 0 AND model_prob < 1),
    model_prob_source text NOT NULL CHECK (model_prob_source IN ('archive_dc_elo','sharp_grid_fallback','unavailable')),
    soft_median_spread_pct numeric,
    status text NOT NULL DEFAULT 'MONITORING' CHECK (status IN ('MONITORING','SIGNAL_ACTIVE')),
    linked_pick_id uuid REFERENCES public.salmo_picks_ledger(pick_id) ON DELETE RESTRICT,
    source_provider text NOT NULL CHECK (source_provider = 'the-odds-api'),
    updated_at timestamptz NOT NULL,
    UNIQUE (fixture_key, market, selection, line_key),
    CHECK ((market = 'ML' AND line IS NULL AND selection IN ('HOME','DRAW','AWAY'))
        OR (market = 'AH' AND line IS NOT NULL AND selection IN ('HOME','AWAY'))),
    CHECK (line_key = CASE WHEN line IS NULL THEN 'NONE' ELSE line::text END),
    CHECK (abs(min_playable_odds - sharp_fair_odds * 1.02) < 0.00000001),
    CHECK (abs(strong_value_odds - sharp_fair_odds * 1.05) < 0.00000001),
    CHECK ((status = 'SIGNAL_ACTIVE') = (linked_pick_id IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS salmo_radar_kickoff_idx ON public.salmo_fair_price_snapshots(kickoff_utc);
CREATE INDEX IF NOT EXISTS salmo_radar_league_idx ON public.salmo_fair_price_snapshots(league_code, kickoff_utc);
CREATE INDEX IF NOT EXISTS salmo_radar_slug_idx ON public.salmo_fair_price_snapshots(slug);

CREATE TABLE IF NOT EXISTS public.salmo_shadow_ev_candidates (
    candidate_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    observed_at timestamptz NOT NULL,
    fixture_key text NOT NULL,
    league_code text NOT NULL,
    is_public_league boolean NOT NULL,
    home_team text NOT NULL,
    away_team text NOT NULL,
    kickoff_utc timestamptz NOT NULL,
    market text NOT NULL CHECK (market IN ('ML','AH','OU','BTTS')),
    selection text NOT NULL,
    line numeric(6,3),
    line_key text NOT NULL DEFAULT 'NONE',
    provider text NOT NULL CHECK (provider IN ('the-odds-api','oddspapi')),
    sharp_fair_odds numeric NOT NULL CHECK (sharp_fair_odds > 1 AND sharp_fair_odds < 'Infinity'::numeric),
    sharp_prob numeric NOT NULL CHECK (sharp_prob > 0 AND sharp_prob < 1),
    model_prob numeric CHECK (model_prob > 0 AND model_prob < 1),
    model_prob_source text NOT NULL CHECK (model_prob_source IN ('archive_dc_elo','sharp_grid_fallback','unavailable')),
    model_vs_sharp_diff_pp numeric,
    best_soft_odds numeric NOT NULL CHECK (best_soft_odds > 1 AND best_soft_odds < 'Infinity'::numeric),
    soft_median_odds numeric,
    soft_book_count integer NOT NULL CHECK (soft_book_count > 0),
    soft_median_spread_pct numeric,
    ev_vs_sharp_pct numeric NOT NULL,
    ev_vs_model_pct numeric,
    ev_bucket text NOT NULL CHECK (ev_bucket IN ('LT_0','EV_0_05','EV_05_10','EV_10_15','EV_15_20','EV_20_30','EV_30_50','EV_GT_50')),
    hours_to_kickoff numeric NOT NULL CHECK (hours_to_kickoff > 0),
    timing_bucket text NOT NULL CHECK (timing_bucket IN ('GT_72H','H48_72','H24_48','LT_24H')),
    scan_slot_day date NOT NULL,
    CHECK (line_key = CASE WHEN line IS NULL THEN 'NONE' ELSE line::text END),
    CHECK (is_public_league = (league_code IN ('E0','E1','E2','E3','I1','I2','D1','T1'))),
    CHECK (observed_at < kickoff_utc),
    CHECK (soft_book_count >= 3 OR (soft_median_odds IS NULL AND soft_median_spread_pct IS NULL)),
    UNIQUE (fixture_key, market, selection, line_key, provider, observed_at)
);
CREATE INDEX IF NOT EXISTS salmo_shadow_ev_kickoff_idx ON public.salmo_shadow_ev_candidates(kickoff_utc);
CREATE INDEX IF NOT EXISTS salmo_shadow_ev_league_idx ON public.salmo_shadow_ev_candidates(league_code);
CREATE INDEX IF NOT EXISTS salmo_shadow_ev_bucket_idx ON public.salmo_shadow_ev_candidates(ev_bucket, timing_bucket);
CREATE INDEX IF NOT EXISTS salmo_shadow_ev_fixture_idx ON public.salmo_shadow_ev_candidates(fixture_key);

CREATE TABLE IF NOT EXISTS public.salmo_shadow_ev_settlements (
    settlement_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    candidate_id uuid NOT NULL REFERENCES public.salmo_shadow_ev_candidates(candidate_id) ON DELETE RESTRICT,
    benchmark_source text NOT NULL CHECK (benchmark_source IN ('PIN','BFE')),
    closing_sharp_odds numeric NOT NULL CHECK (closing_sharp_odds > 1 AND closing_sharp_odds < 'Infinity'::numeric),
    closing_fair_prob numeric NOT NULL CHECK (closing_fair_prob > 0 AND closing_fair_prob < 1),
    clv_pct numeric NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('WIN','HALF_WIN','PUSH','HALF_LOSS','LOSS','VOID')),
    unit_pnl numeric NOT NULL,
    settled_at timestamptz NOT NULL DEFAULT now(),
    source_dataset text NOT NULL,
    UNIQUE (candidate_id, benchmark_source)
);
CREATE INDEX IF NOT EXISTS salmo_shadow_settlement_benchmark_idx ON public.salmo_shadow_ev_settlements(benchmark_source, settled_at);

ALTER TABLE public.salmo_fair_price_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.salmo_shadow_ev_candidates ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.salmo_shadow_ev_settlements ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.salmo_fair_price_snapshots, public.salmo_shadow_ev_candidates,
    public.salmo_shadow_ev_settlements FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE ON public.salmo_fair_price_snapshots TO service_role;
GRANT SELECT ON public.salmo_fair_price_snapshots TO anon, authenticated;
GRANT SELECT, INSERT ON public.salmo_shadow_ev_candidates, public.salmo_shadow_ev_settlements TO service_role;
-- Radar has only derived, explicitly approved columns; direct public reads are safe.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_policies WHERE schemaname = 'public'
        AND tablename = 'salmo_fair_price_snapshots' AND policyname = 'salmo_radar_public_read') THEN
        EXECUTE 'CREATE POLICY salmo_radar_public_read ON public.salmo_fair_price_snapshots '
            'FOR SELECT TO anon, authenticated USING (true)';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.salmo_phase11_guard_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'Phase 11 research is append-only: % is forbidden', TG_OP;
END;
$$;
REVOKE ALL ON FUNCTION public.salmo_phase11_guard_append_only() FROM PUBLIC, anon, authenticated;
DO $$
DECLARE tab text;
BEGIN
    FOREACH tab IN ARRAY ARRAY['salmo_shadow_ev_candidates', 'salmo_shadow_ev_settlements'] LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid = ('public.' || tab)::regclass
            AND tgname = 'salmo_phase11_append_only' AND NOT tgisinternal) THEN
            EXECUTE format('CREATE TRIGGER salmo_phase11_append_only BEFORE UPDATE OR DELETE ON public.%I FOR EACH ROW EXECUTE FUNCTION public.salmo_phase11_guard_append_only()', tab);
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_trigger WHERE tgrelid = ('public.' || tab)::regclass
            AND tgname = 'salmo_phase11_no_truncate' AND NOT tgisinternal) THEN
            EXECUTE format('CREATE TRIGGER salmo_phase11_no_truncate BEFORE TRUNCATE ON public.%I FOR EACH STATEMENT EXECUTE FUNCTION public.salmo_phase11_guard_append_only()', tab);
        END IF;
    END LOOP;
END;
$$;
