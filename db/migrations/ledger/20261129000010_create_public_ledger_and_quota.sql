CREATE TABLE public.api_quota_ledger (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  provider text NOT NULL CHECK (provider IN ('oddspapi','api_football','the_odds_api')),
  endpoint text NOT NULL,
  month_key date NOT NULL,
  scan_id uuid NOT NULL,
  cost_units integer NOT NULL CHECK (cost_units >= 0),
  http_status integer CHECK (http_status BETWEEN 100 AND 599),
  reported_count integer CHECK (reported_count >= 0),
  reported_limit integer CHECK (reported_limit > 0),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX ON public.api_quota_ledger (provider, month_key);
CREATE INDEX ON public.api_quota_ledger (provider, scan_id);

CREATE TABLE public.salmo_picks_ledger (
  pick_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  fixture_key text NOT NULL,
  provider_fixture_id text NOT NULL,
  api_football_fixture_id integer,
  league_code text NOT NULL,
  league_name text NOT NULL,
  league_group text NOT NULL CHECK (league_group IN ('HIGH_DISPARITY','POPULAR')),
  home_team text NOT NULL,
  away_team text NOT NULL,
  kickoff_utc timestamptz NOT NULL,
  market text NOT NULL CHECK (market IN ('ML','AH','OU','BTTS')),
  line numeric(5,2),
  selection text NOT NULL,
  confidence_tier text NOT NULL CHECK (confidence_tier IN ('HIGH_CONFIDENCE','STANDARD_VALUE','SHADOW')),
  strategy_tag text NOT NULL CHECK (strategy_tag IN ('M4_TOPDOWN_SHARP','M4_TOPDOWN_CONSENSUS','M3_HYBRID_ASIAN')),
  sharp_source text NOT NULL CHECK (sharp_source IN ('pinnacle','pinnacle+30','betfair_exchange','singbet','sbobet','sharp_consensus_devig')),
  sharp_fair_prob numeric(13,12) NOT NULL CHECK (sharp_fair_prob > 0 AND sharp_fair_prob < 1),
  sharp_fair_odds numeric(20,10) NOT NULL CHECK (sharp_fair_odds > 1 AND sharp_fair_odds < 'Infinity'::numeric),
  best_bookmaker text NOT NULL,
  best_odds numeric(12,8) NOT NULL CHECK (best_odds BETWEEN 1.50 AND 4.50),
  ev_pct numeric(12,8) NOT NULL CHECK (ev_pct BETWEEN 2 AND 15),
  model_prob numeric(13,12) CHECK (model_prob BETWEEN 0 AND 1),
  regime text NOT NULL CHECK (regime IN ('EARLY_SEASON','MID_SEASON','LATE_SEASON')),
  stake_units numeric NOT NULL DEFAULT 1.00 CHECK (stake_units = 1.00),
  sealed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  seal_hash text NOT NULL CHECK (seal_hash ~ '^[a-f0-9]{64}$'),
  seal_payload text NOT NULL,
  settlement_status text NOT NULL DEFAULT 'PENDING' CHECK (settlement_status IN ('PENDING','WIN','HALF_WIN','PUSH','HALF_LOSS','LOSS','VOID')),
  final_home_goals integer CHECK (final_home_goals >= 0),
  final_away_goals integer CHECK (final_away_goals >= 0),
  pnl_units numeric,
  closing_sharp_prob numeric CHECK (closing_sharp_prob > 0 AND closing_sharp_prob < 1),
  clv_pct numeric,
  settled_at timestamptz,
  is_published boolean NOT NULL DEFAULT false,
  UNIQUE (fixture_key, market),
  CHECK (sealed_at < kickoff_utc),
  CHECK ((market = 'ML' AND line IS NULL AND selection IN ('HOME','DRAW','AWAY')) OR
         (market = 'BTTS' AND line IS NULL AND selection IN ('YES','NO')) OR
         (market = 'AH' AND line IS NOT NULL AND mod(line * 4, 1) = 0 AND selection IN ('HOME','AWAY')) OR
         (market = 'OU' AND line IS NOT NULL AND line BETWEEN .5 AND 4.5 AND mod(line * 4, 1) = 0 AND selection IN ('OVER','UNDER'))),
  CHECK (market <> 'OU' OR line <> 2.50 OR ev_pct >= 4),
  CHECK (NOT is_published OR confidence_tier <> 'SHADOW'),
  CONSTRAINT salmo_picks_ledger_standard_value_ev_check CHECK (
    confidence_tier <> 'STANDARD_VALUE'
    OR (ev_pct >= 2.0 AND ev_pct < CASE WHEN league_code IN ('E0','SP1','D1','F1') THEN 3.5 ELSE 3.0 END)
  ),
  CHECK (confidence_tier <> 'HIGH_CONFIDENCE' OR
        (regime <> 'LATE_SEASON' AND sharp_source <> 'sharp_consensus_devig' AND
         ev_pct >= CASE WHEN league_code IN ('E0','SP1','D1','F1') THEN 3.5 ELSE 3 END)),
  CHECK (CASE WHEN settlement_status = 'PENDING' THEN
      num_nonnulls(final_home_goals,final_away_goals,pnl_units,settled_at,closing_sharp_prob,clv_pct) = 0
    ELSE settled_at IS NOT NULL AND settled_at >= kickoff_utc AND pnl_units IS NOT NULL AND
      (settlement_status = 'VOID' OR num_nonnulls(final_home_goals,final_away_goals) = 2) AND
      pnl_units = CASE settlement_status WHEN 'WIN' THEN best_odds - 1 WHEN 'HALF_WIN' THEN (best_odds - 1)/2
        WHEN 'HALF_LOSS' THEN -.5 WHEN 'LOSS' THEN -1 ELSE 0 END END)
);
CREATE INDEX ON public.salmo_picks_ledger (kickoff_utc) WHERE settlement_status = 'PENDING';
CREATE INDEX ON public.salmo_picks_ledger (settled_at, kickoff_utc, pick_id) WHERE is_published;

CREATE FUNCTION public.salmo_guard_sealed_pick() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
DECLARE expected text;
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF NEW.kickoff_utc <= clock_timestamp() + interval '15 minutes' OR NEW.sealed_at < statement_timestamp()
       OR NEW.sealed_at > clock_timestamp() OR NEW.settlement_status <> 'PENDING' THEN
      RAISE EXCEPTION 'Pick must be sealed by the current statement at least 15 minutes before kickoff';
    END IF;
    IF array_to_string(ARRAY[NEW.fixture_key,NEW.league_code,NEW.selection,NEW.best_bookmaker], '') ~ '[|\r\n]' THEN
      RAISE EXCEPTION 'Invalid canonical field delimiter';
    END IF;
    expected := concat_ws('|', NEW.fixture_key, NEW.league_code,
      to_char(NEW.kickoff_utc AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'), NEW.market,
      coalesce(NEW.line::text,''), NEW.selection, NEW.best_bookmaker, NEW.best_odds::text,
      NEW.sharp_fair_prob::text, NEW.ev_pct::text,
      to_char(NEW.sealed_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'));
    IF NEW.seal_payload <> expected OR NEW.seal_hash <> encode(sha256(convert_to(expected,'UTF8')),'hex') THEN
      RAISE EXCEPTION 'Canonical SHA-256 seal mismatch';
    END IF;
    RETURN NEW;
  END IF;
  IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'Sealed picks are append-only'; END IF;
  IF (to_jsonb(NEW) - ARRAY['final_home_goals','final_away_goals','settlement_status','pnl_units','closing_sharp_prob','clv_pct','settled_at'])
     IS DISTINCT FROM (to_jsonb(OLD) - ARRAY['final_home_goals','final_away_goals','settlement_status','pnl_units','closing_sharp_prob','clv_pct','settled_at']) THEN
    RAISE EXCEPTION 'Sealed prediction fields are immutable';
  END IF;
  IF OLD.settlement_status <> 'PENDING' OR NEW.settlement_status = 'PENDING' OR
     OLD.kickoff_utc > clock_timestamp() OR NEW.settled_at > clock_timestamp() THEN
    RAISE EXCEPTION 'Only one post-kickoff settlement is allowed';
  END IF;
  RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION public.salmo_guard_sealed_pick() FROM PUBLIC, anon, authenticated;
CREATE TRIGGER salmo_guard_sealed_pick BEFORE INSERT OR UPDATE OR DELETE ON public.salmo_picks_ledger
  FOR EACH ROW EXECUTE FUNCTION public.salmo_guard_sealed_pick();

ALTER TABLE public.salmo_picks_ledger ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.api_quota_ledger ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.salmo_picks_ledger, public.api_quota_ledger FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.salmo_picks_ledger TO anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.salmo_picks_ledger, public.api_quota_ledger TO service_role;
CREATE POLICY salmo_public_picks ON public.salmo_picks_ledger FOR SELECT TO anon, authenticated USING (is_published);
CREATE POLICY salmo_service_picks ON public.salmo_picks_ledger FOR ALL TO service_role USING (true) WITH CHECK (true);
CREATE POLICY salmo_service_quota ON public.api_quota_ledger FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE VIEW public.v_salmo_ledger_kpis WITH (security_invoker = true) AS
SELECT CASE WHEN grouping(market) = 0 THEN 'MARKET' WHEN grouping(league_code) = 0 THEN 'LEAGUE' ELSE 'OVERALL' END AS scope,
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
  coalesce(sum(pnl_units),0) AS net_profit_units,
  100 * sum(pnl_units) / nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')),0) AS roi_yield_pct,
  coalesce(sum(pnl_units) > 0,false) AS is_positive_yield,
  100.0 * (count(*) FILTER (WHERE settlement_status = 'WIN') + .5 * count(*) FILTER (WHERE settlement_status = 'HALF_WIN')) /
    nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID','PENDING')),0) AS win_rate_pct,
  avg(best_odds) FILTER (WHERE settlement_status <> 'PENDING') AS avg_odds,
  avg(clv_pct) FILTER (WHERE settlement_status <> 'PENDING') AS mean_clv_pct,
  avg(ev_pct) FILTER (WHERE settlement_status <> 'PENDING') AS avg_ev_pct
FROM public.salmo_picks_ledger WHERE is_published
GROUP BY GROUPING SETS ((), (market), (league_code));

CREATE VIEW public.v_salmo_equity_curve WITH (security_invoker = true) AS
SELECT pick_id, settled_at, kickoff_utc, pnl_units,
  sum(pnl_units) OVER (ORDER BY settled_at,kickoff_utc,pick_id ROWS UNBOUNDED PRECEDING) AS equity_units
FROM public.salmo_picks_ledger WHERE is_published AND settlement_status <> 'PENDING';
REVOKE ALL ON public.v_salmo_ledger_kpis, public.v_salmo_equity_curve FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.v_salmo_ledger_kpis, public.v_salmo_equity_curve TO anon, authenticated, service_role;