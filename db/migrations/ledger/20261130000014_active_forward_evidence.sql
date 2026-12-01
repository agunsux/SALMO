-- Preserve legacy seals and visibility, but exclude unversioned rows from forward evidence.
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
FROM public.salmo_picks_ledger WHERE is_published AND status = 'ACTIVE'
GROUP BY GROUPING SETS ((), (market), (league_code));

CREATE OR REPLACE VIEW public.v_salmo_equity_curve WITH (security_invoker = true) AS
SELECT pick_id, settled_at, kickoff_utc, pnl_units,
  sum(pnl_units) OVER (ORDER BY settled_at,kickoff_utc,pick_id ROWS UNBOUNDED PRECEDING) AS equity_units
FROM public.salmo_picks_ledger WHERE is_published AND status = 'ACTIVE' AND settlement_status <> 'PENDING';

CREATE OR REPLACE VIEW public.v_salmo_admin_ops WITH (security_invoker = true) AS
WITH monthly AS (
  SELECT * FROM public.api_quota_ledger WHERE provider = 'oddspapi'
    AND month_key = date_trunc('month', now() AT TIME ZONE 'UTC')::date
), account AS (
  SELECT reported_count, reported_limit, created_at FROM monthly WHERE endpoint = '/account'
    AND reported_count IS NOT NULL AND reported_limit IS NOT NULL ORDER BY created_at DESC LIMIT 1
), scanner AS (
  SELECT * FROM public.salmo_ops_runs WHERE job = 'scanner' ORDER BY finished_at DESC LIMIT 1
), settlement AS (
  SELECT * FROM public.salmo_ops_runs WHERE job = 'settlement' ORDER BY finished_at DESC LIMIT 1
), results AS (
  SELECT *, is_published AND status = 'ACTIVE' AS active,
    NOT is_published AND status = 'SHADOW' AS shadow,
    settlement_status NOT IN ('VOID','PENDING') AS settled,
    CASE settlement_status WHEN 'WIN' THEN 1 WHEN 'LOSS' THEN 0 END AS binary_outcome
  FROM public.salmo_picks_ledger
), league_counts AS (
  SELECT league_code, count(*) FILTER (WHERE active) AS active,
    count(*) FILTER (WHERE shadow) AS shadow
  FROM results GROUP BY league_code
), evidence AS (
  SELECT *, active AND binary_outcome IS NOT NULL AND market IN ('ML','BTTS')
    AND model_prob IS NOT NULL AND closing_sharp_prob IS NOT NULL AS paired
  FROM results
)
SELECT (SELECT greatest(reported_count + coalesce((SELECT sum(cost_units) FROM monthly WHERE monthly.created_at >= account.created_at), 0),
                         (SELECT sum(cost_units) FROM monthly)) FROM account) AS quota_used,
  (SELECT reported_limit FROM account) AS quota_cap,
  (SELECT finished_at FROM scanner) AS scanner_at, (SELECT row_count FROM scanner) AS scanner_rows,
  (SELECT finished_at FROM settlement) AS settlement_at, (SELECT row_count FROM settlement) AS settlement_rows,
  (SELECT model_version FROM scanner) AS model_version, (SELECT policy_version FROM scanner) AS policy_version,
  count(*) FILTER (WHERE active) AS active_count,
  count(*) FILTER (WHERE shadow) AS shadow_count,
  count(*) FILTER (WHERE active AND settled) AS settled_count,
  avg(clv_pct) FILTER (WHERE active AND settled) AS average_clv_pct,
  100 * avg(pnl_units) FILTER (WHERE active AND settled) AS flat_roi_pct,
  count(*) FILTER (WHERE paired) AS brier_sample,
  1 - sum((model_prob - binary_outcome)^2) FILTER (WHERE paired)
    / nullif(sum((closing_sharp_prob - binary_outcome)^2) FILTER (WHERE paired), 0) AS brier_skill,
  (SELECT coalesce(jsonb_object_agg(league_code, jsonb_build_object('active', active, 'shadow', shadow)), '{}')
   FROM league_counts) AS league_counts
FROM evidence;