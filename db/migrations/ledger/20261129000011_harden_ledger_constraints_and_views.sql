-- 20261129000011_harden_ledger_constraints_and_views.sql
-- SALMO Forward Ledger Hardening:
--   1. Align STANDARD_VALUE EV upper bound with Popular league High-Confidence floor (3.5% for E0/SP1/D1/F1, 3.0% otherwise).
--   2. Allow 'pinnacle+30' in sharp_source CHECK for self-serve OddsPapi compatibility.
--   3. Guarantee v_salmo_ledger_kpis ALWAYS returns an OVERALL KPI row even when 0 published rows exist.

DO $$
DECLARE
  rec record;
BEGIN
  -- Replace STANDARD_VALUE EV cap constraint (fix 3.0%..3.5% gap on Popular leagues)
  FOR rec IN
    SELECT conname
    FROM pg_constraint
    WHERE conrelid = 'public.salmo_picks_ledger'::regclass
      AND contype = 'c'
      AND pg_get_constraintdef(oid) LIKE '%STANDARD_VALUE%'
  LOOP
    EXECUTE format('ALTER TABLE public.salmo_picks_ledger DROP CONSTRAINT %I', rec.conname);
  END LOOP;

  ALTER TABLE public.salmo_picks_ledger
    ADD CONSTRAINT salmo_picks_ledger_standard_value_ev_check
    CHECK (
      confidence_tier <> 'STANDARD_VALUE'
      OR ev_pct < CASE WHEN league_code IN ('E0','SP1','D1','F1') THEN 3.5 ELSE 3.0 END
    );

  -- Expand sharp_source to permit pinnacle+30 alongside pinnacle/betfair_exchange/singbet/sbobet/sharp_consensus_devig
  FOR rec IN
    SELECT conname
    FROM pg_constraint
    WHERE conrelid = 'public.salmo_picks_ledger'::regclass
      AND contype = 'c'
      AND pg_get_constraintdef(oid) LIKE '%sharp_source%'
      AND pg_get_constraintdef(oid) NOT LIKE '%HIGH_CONFIDENCE%'
  LOOP
    EXECUTE format('ALTER TABLE public.salmo_picks_ledger DROP CONSTRAINT %I', rec.conname);
  END LOOP;

  ALTER TABLE public.salmo_picks_ledger
    ADD CONSTRAINT salmo_picks_ledger_sharp_source_check
    CHECK (sharp_source IN ('pinnacle','pinnacle+30','betfair_exchange','singbet','sbobet','sharp_consensus_devig'));
END $$;

CREATE OR REPLACE VIEW public.v_salmo_ledger_kpis WITH (security_invoker = true) AS
WITH published AS (
  SELECT * FROM public.salmo_picks_ledger WHERE is_published
)
SELECT
  'OVERALL'::text AS scope,
  NULL::text AS market,
  NULL::text AS league_code,
  count(*) FILTER (WHERE settlement_status <> 'PENDING') AS total_settled_bets,
  count(*) FILTER (WHERE settlement_status = 'PENDING') AS pending_bets,
  count(*) FILTER (WHERE settlement_status = 'WIN') AS wins,
  count(*) FILTER (WHERE settlement_status = 'HALF_WIN') AS half_wins,
  count(*) FILTER (WHERE settlement_status = 'PUSH') AS pushes,
  count(*) FILTER (WHERE settlement_status = 'HALF_LOSS') AS half_losses,
  count(*) FILTER (WHERE settlement_status = 'LOSS') AS losses,
  count(*) FILTER (WHERE settlement_status = 'VOID') AS voids,
  count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')) AS total_staked_units,
  coalesce(sum(pnl_units), 0) AS net_profit_units,
  100.0 * sum(pnl_units) / nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')), 0) AS roi_yield_pct,
  coalesce(sum(pnl_units) > 0, false) AS is_positive_yield,
  100.0 * (count(*) FILTER (WHERE settlement_status = 'WIN') + 0.5 * count(*) FILTER (WHERE settlement_status = 'HALF_WIN')) /
    nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')), 0) AS win_rate_pct,
  avg(best_odds) FILTER (WHERE settlement_status <> 'PENDING') AS avg_odds,
  avg(clv_pct) FILTER (WHERE settlement_status <> 'PENDING') AS mean_clv_pct,
  avg(ev_pct) FILTER (WHERE settlement_status <> 'PENDING') AS avg_ev_pct
FROM published
UNION ALL
SELECT
  'MARKET'::text AS scope,
  market,
  NULL::text AS league_code,
  count(*) FILTER (WHERE settlement_status <> 'PENDING'),
  count(*) FILTER (WHERE settlement_status = 'PENDING'),
  count(*) FILTER (WHERE settlement_status = 'WIN'),
  count(*) FILTER (WHERE settlement_status = 'HALF_WIN'),
  count(*) FILTER (WHERE settlement_status = 'PUSH'),
  count(*) FILTER (WHERE settlement_status = 'HALF_LOSS'),
  count(*) FILTER (WHERE settlement_status = 'LOSS'),
  count(*) FILTER (WHERE settlement_status = 'VOID'),
  count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')),
  coalesce(sum(pnl_units), 0),
  100.0 * sum(pnl_units) / nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')), 0),
  coalesce(sum(pnl_units) > 0, false),
  100.0 * (count(*) FILTER (WHERE settlement_status = 'WIN') + 0.5 * count(*) FILTER (WHERE settlement_status = 'HALF_WIN')) /
    nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')), 0),
  avg(best_odds) FILTER (WHERE settlement_status <> 'PENDING'),
  avg(clv_pct) FILTER (WHERE settlement_status <> 'PENDING'),
  avg(ev_pct) FILTER (WHERE settlement_status <> 'PENDING')
FROM published
GROUP BY market
UNION ALL
SELECT
  'LEAGUE'::text AS scope,
  NULL::text AS market,
  league_code,
  count(*) FILTER (WHERE settlement_status <> 'PENDING'),
  count(*) FILTER (WHERE settlement_status = 'PENDING'),
  count(*) FILTER (WHERE settlement_status = 'WIN'),
  count(*) FILTER (WHERE settlement_status = 'HALF_WIN'),
  count(*) FILTER (WHERE settlement_status = 'PUSH'),
  count(*) FILTER (WHERE settlement_status = 'HALF_LOSS'),
  count(*) FILTER (WHERE settlement_status = 'LOSS'),
  count(*) FILTER (WHERE settlement_status = 'VOID'),
  count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')),
  coalesce(sum(pnl_units), 0),
  100.0 * sum(pnl_units) / nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')), 0),
  coalesce(sum(pnl_units) > 0, false),
  100.0 * (count(*) FILTER (WHERE settlement_status = 'WIN') + 0.5 * count(*) FILTER (WHERE settlement_status = 'HALF_WIN')) /
    nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')), 0),
  avg(best_odds) FILTER (WHERE settlement_status <> 'PENDING'),
  avg(clv_pct) FILTER (WHERE settlement_status <> 'PENDING'),
  avg(ev_pct) FILTER (WHERE settlement_status <> 'PENDING')
FROM published
GROUP BY league_code;

REVOKE ALL ON public.v_salmo_ledger_kpis FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.v_salmo_ledger_kpis TO anon, authenticated, service_role;
