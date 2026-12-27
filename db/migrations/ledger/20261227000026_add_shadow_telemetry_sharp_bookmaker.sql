-- Phase 11G: Additive nullable telemetry columns on public.salmo_shadow_ev_candidates.
-- Strictly non-breaking and idempotent; zero changes to salmo_picks_ledger or existing triggers/RLS.
ALTER TABLE public.salmo_shadow_ev_candidates
  ADD COLUMN IF NOT EXISTS sharp_source TEXT,
  ADD COLUMN IF NOT EXISTS best_bookmaker TEXT,
  ADD COLUMN IF NOT EXISTS lam_home NUMERIC(8,5),
  ADD COLUMN IF NOT EXISTS lam_away NUMERIC(8,5);

COMMENT ON COLUMN public.salmo_shadow_ev_candidates.sharp_source IS 'Exact sharp reference key used for de-vig (e.g., pinnacle vs pinnacle+30)';
COMMENT ON COLUMN public.salmo_shadow_ev_candidates.best_bookmaker IS 'Soft bookmaker key quoting best_soft_odds';
COMMENT ON COLUMN public.salmo_shadow_ev_candidates.lam_home IS 'Optional Dixon-Coles home expected goals lambda for exact push-adjusted R calculation';
COMMENT ON COLUMN public.salmo_shadow_ev_candidates.lam_away IS 'Optional Dixon-Coles away expected goals lambda for exact push-adjusted R calculation';
