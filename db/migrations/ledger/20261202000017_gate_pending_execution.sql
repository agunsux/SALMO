-- Preserve all rows and settled public RLS access. Pending execution is read server-side.
BEGIN;
ALTER POLICY salmo_public_picks ON public.salmo_picks_ledger
  USING (is_published AND settlement_status <> 'PENDING');
ALTER POLICY pick_offers_public_read ON public.pick_bookmaker_offers
  USING (EXISTS (SELECT 1 FROM public.salmo_picks_ledger p
    WHERE p.pick_id = pick_bookmaker_offers.pick_id AND p.is_published AND p.settlement_status <> 'PENDING'));
COMMIT;
