-- Separate immutable evidence; the sealed ledger and its guard are untouched.
CREATE TABLE IF NOT EXISTS public.salmo_pick_clv_evidence (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    pick_id uuid NOT NULL REFERENCES public.salmo_picks_ledger(pick_id) ON DELETE RESTRICT,
    benchmark_source text NOT NULL CHECK (benchmark_source IN ('betfair_exchange_close', 'pinnacle_close_archive')),
    source_dataset text NOT NULL,
    market text NOT NULL CHECK (market IN ('ML', 'OU25', 'AH')),
    devig_method text NOT NULL CHECK (devig_method IN ('shin_3way_gross_exchange', 'proportional_3way_gross_exchange', 'power_2way_gross_exchange', 'proportional_2way_gross_exchange')),
    raw_close_odds jsonb NOT NULL,
    closing_fair_prob numeric(10,6) NOT NULL CHECK (closing_fair_prob > 0 AND closing_fair_prob < 1),
    sealed_odds_used numeric(10,4) NOT NULL CHECK (sealed_odds_used > 1),
    clv_pct numeric(8,4) NOT NULL,
    matched_fixture_date date NOT NULL,
    matched_home_team text NOT NULL,
    matched_away_team text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (pick_id, benchmark_source)
);
CREATE INDEX IF NOT EXISTS salmo_clv_evidence_pick_idx ON public.salmo_pick_clv_evidence (pick_id);
CREATE INDEX IF NOT EXISTS salmo_clv_evidence_source_created_idx ON public.salmo_pick_clv_evidence (benchmark_source, created_at DESC);
ALTER TABLE public.salmo_pick_clv_evidence ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.salmo_pick_clv_evidence FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT ON public.salmo_pick_clv_evidence TO service_role;
CREATE OR REPLACE FUNCTION public.salmo_guard_clv_evidence_append_only() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'CLV evidence is append-only: % is forbidden', TG_OP;
END;
$$;
REVOKE ALL ON FUNCTION public.salmo_guard_clv_evidence_append_only() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS salmo_guard_clv_evidence_append_only ON public.salmo_pick_clv_evidence;
CREATE TRIGGER salmo_guard_clv_evidence_append_only BEFORE UPDATE OR DELETE
ON public.salmo_pick_clv_evidence FOR EACH ROW EXECUTE FUNCTION public.salmo_guard_clv_evidence_append_only();
