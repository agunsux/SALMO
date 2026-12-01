-- 000015: KPI / equity-curve parity with the Transparent Settled Ledger cohort.
-- Cohort (single source of truth) = is_published AND coalesce(status, 'ACTIVE') = 'ACTIVE'.
-- Legacy sealed rows have status NULL and must count as ACTIVE; SHADOW rows are never published.
-- Idempotent (CREATE OR REPLACE, same column list). Never touches rows in salmo_picks_ledger.

CREATE OR REPLACE VIEW public.v_salmo_ledger_kpis WITH (security_invoker = true) AS
SELECT CASE WHEN grouping(league_code) = 0 THEN 'LEAGUE'
            WHEN grouping(market) = 0 THEN 'MARKET' ELSE 'OVERALL' END::text AS scope,
  market, league_code,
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
FROM public.salmo_picks_ledger
WHERE is_published AND coalesce(status, 'ACTIVE') = 'ACTIVE'
GROUP BY GROUPING SETS ((), (market), (league_code));

CREATE OR REPLACE VIEW public.v_salmo_equity_curve WITH (security_invoker = true) AS
SELECT pick_id, settled_at, kickoff_utc, pnl_units,
  sum(pnl_units) OVER (ORDER BY settled_at, kickoff_utc, pick_id ROWS UNBOUNDED PRECEDING) AS equity_units
FROM public.salmo_picks_ledger
WHERE is_published AND coalesce(status, 'ACTIVE') = 'ACTIVE' AND settlement_status <> 'PENDING';

GRANT SELECT ON public.v_salmo_ledger_kpis, public.v_salmo_equity_curve TO anon, authenticated, service_role;
