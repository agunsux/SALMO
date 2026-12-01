ALTER TABLE public.salmo_picks_ledger
  ADD COLUMN IF NOT EXISTS model_version text,
  ADD COLUMN IF NOT EXISTS policy_version text,
  ADD COLUMN IF NOT EXISTS git_sha text,
  ADD COLUMN IF NOT EXISTS snapshot_hash text,
  ADD COLUMN IF NOT EXISTS risk_tier text CHECK (risk_tier IN ('CORE', 'HIGH_VARIANCE')),
  ADD COLUMN IF NOT EXISTS status text,
  ADD COLUMN IF NOT EXISTS ref_stake_u numeric(4,2),
  ADD COLUMN IF NOT EXISTS model_metadata jsonb;

ALTER TABLE public.salmo_picks_ledger DROP CONSTRAINT IF EXISTS salmo_picks_ledger_best_odds_check;
ALTER TABLE public.salmo_picks_ledger ADD CONSTRAINT salmo_picks_ledger_best_odds_check
  CHECK (best_odds BETWEEN 1.45 AND 4.50);

-- Preserve legacy seals byte-for-byte. New versioned rows must supply the full envelope.
CREATE OR REPLACE FUNCTION public.salmo_guard_sealed_pick() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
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
    IF num_nonnulls(NEW.model_version, NEW.policy_version, NEW.git_sha, NEW.snapshot_hash,
                    NEW.risk_tier, NEW.status, NEW.ref_stake_u, NEW.model_metadata) > 0 THEN
      IF (NEW.model_version ~ '^[a-zA-Z0-9._-]+$' AND NEW.policy_version ~ '^[a-zA-Z0-9._-]+$'
          AND NEW.git_sha ~ '^([a-f0-9]{40}|[a-f0-9]{64})$' AND NEW.snapshot_hash ~ '^[a-f0-9]{64}$'
          AND NEW.status = CASE WHEN NEW.is_published THEN 'ACTIVE' ELSE 'SHADOW' END
          AND (NEW.status = 'SHADOW') = (NEW.confidence_tier = 'SHADOW')
          AND NEW.risk_tier = CASE WHEN NEW.best_odds >= 2.80 THEN 'HIGH_VARIANCE' ELSE 'CORE' END
          AND NEW.ref_stake_u = CASE WHEN NEW.risk_tier = 'HIGH_VARIANCE' THEN 0.50 ELSE 1.00 END
          AND jsonb_typeof(NEW.model_metadata) = 'object'
          AND NEW.model_metadata ?& ARRAY['mu','home_elo','away_elo','rho','lam_3']) IS NOT TRUE THEN
        RAISE EXCEPTION 'Invalid versioned seal envelope';
      END IF;
      expected := concat_ws('|', expected, NEW.model_version, NEW.policy_version, NEW.git_sha,
        NEW.snapshot_hash, NEW.risk_tier, NEW.status, NEW.ref_stake_u::text, NEW.model_metadata::text);
    END IF;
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

CREATE TABLE IF NOT EXISTS public.salmo_ops_runs (
  run_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  job text NOT NULL CHECK (job IN ('scanner','settlement')),
  finished_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  row_count integer NOT NULL CHECK (row_count >= 0),
  model_version text,
  policy_version text
);
CREATE INDEX IF NOT EXISTS salmo_ops_runs_latest ON public.salmo_ops_runs (job, finished_at DESC);
ALTER TABLE public.salmo_ops_runs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.salmo_ops_runs FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT ON public.salmo_ops_runs TO service_role;
DROP POLICY IF EXISTS salmo_ops_service ON public.salmo_ops_runs;
CREATE POLICY salmo_ops_service ON public.salmo_ops_runs TO service_role USING (true) WITH CHECK (true);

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
  SELECT *, settlement_status NOT IN ('VOID','PENDING') AS settled,
    CASE settlement_status WHEN 'WIN' THEN 1 WHEN 'LOSS' THEN 0 END AS binary_outcome
  FROM public.salmo_picks_ledger
), league_counts AS (
  SELECT league_code, count(*) FILTER (WHERE is_published) AS active,
    count(*) FILTER (WHERE NOT is_published) AS shadow
  FROM results GROUP BY league_code
)
SELECT (SELECT greatest(reported_count + coalesce((SELECT sum(cost_units) FROM monthly WHERE monthly.created_at >= account.created_at), 0),
                         (SELECT sum(cost_units) FROM monthly)) FROM account) AS quota_used,
  (SELECT reported_limit FROM account) AS quota_cap,
  (SELECT finished_at FROM scanner) AS scanner_at, (SELECT row_count FROM scanner) AS scanner_rows,
  (SELECT finished_at FROM settlement) AS settlement_at, (SELECT row_count FROM settlement) AS settlement_rows,
  (SELECT model_version FROM scanner) AS model_version, (SELECT policy_version FROM scanner) AS policy_version,
  count(*) FILTER (WHERE is_published) AS active_count,
  count(*) FILTER (WHERE NOT is_published) AS shadow_count,
  count(*) FILTER (WHERE is_published AND settled) AS settled_count,
  avg(clv_pct) FILTER (WHERE is_published AND settled) AS average_clv_pct,
  100 * avg(pnl_units) FILTER (WHERE is_published AND settled) AS flat_roi_pct,
  -- Score like-for-like on the same binary selections; pushes/partial outcomes are not binary.
  count(*) FILTER (WHERE is_published AND binary_outcome IS NOT NULL AND market IN ('ML','BTTS')
                    AND model_prob IS NOT NULL AND closing_sharp_prob IS NOT NULL) AS brier_sample,
  1 - sum((model_prob - binary_outcome)^2) FILTER (WHERE is_published AND market IN ('ML','BTTS')
                    AND model_prob IS NOT NULL AND closing_sharp_prob IS NOT NULL)
    / nullif(sum((closing_sharp_prob - binary_outcome)^2) FILTER (WHERE is_published AND market IN ('ML','BTTS')
                    AND model_prob IS NOT NULL AND closing_sharp_prob IS NOT NULL), 0) AS brier_skill,
  (SELECT coalesce(jsonb_object_agg(league_code, jsonb_build_object('active', active, 'shadow', shadow)), '{}')
   FROM league_counts) AS league_counts
FROM results;
REVOKE ALL ON public.v_salmo_admin_ops FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.v_salmo_admin_ops TO service_role;