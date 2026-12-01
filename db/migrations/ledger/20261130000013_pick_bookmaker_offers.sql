-- best_bookmaker already exists; the ledger primary key is pick_id.
ALTER TABLE public.salmo_picks_ledger
  ADD COLUMN fair_odds numeric(6,3),
  ADD COLUMN min_playable_odds numeric(6,3),
  ADD COLUMN playable_books_count smallint,
  ADD COLUMN total_books_quoted smallint,
  ADD CONSTRAINT salmo_offer_summary_check CHECK (
    num_nonnulls(fair_odds, min_playable_odds, playable_books_count, total_books_quoted) = 0 OR
    (num_nonnulls(fair_odds, min_playable_odds, playable_books_count, total_books_quoted) = 4
      AND fair_odds > 1 AND min_playable_odds >= fair_odds
      AND playable_books_count BETWEEN 1 AND total_books_quoted));

CREATE TABLE public.pick_bookmaker_offers (
  offer_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  pick_id uuid NOT NULL REFERENCES public.salmo_picks_ledger(pick_id),
  bookmaker_key text NOT NULL,
  bookmaker_label text NOT NULL,
  bookmaker_role text NOT NULL CHECK (bookmaker_role IN ('SHARP_ANCHOR','EXCHANGE','SOFT_RETAIL')),
  decimal_odds numeric(20,8) NOT NULL CHECK (decimal_odds > 1),
  net_odds numeric(20,8) NOT NULL CHECK (net_odds > 1 AND net_odds <= decimal_odds),
  ev_pct numeric(24,8) NOT NULL,
  execution_band text NOT NULL CHECK (execution_band IN ('PLAYABLE','MARGINAL','SKIP','OUTLIER_REJECTED')),
  is_best_price boolean NOT NULL DEFAULT false CHECK (NOT is_best_price OR execution_band = 'PLAYABLE'),
  quoted_at timestamptz NOT NULL,
  UNIQUE (pick_id, bookmaker_key)
);
CREATE INDEX pick_bookmaker_offers_rank ON public.pick_bookmaker_offers (pick_id, net_odds DESC, bookmaker_key);
CREATE UNIQUE INDEX pick_bookmaker_offers_one_best ON public.pick_bookmaker_offers (pick_id) WHERE is_best_price;

ALTER TABLE public.pick_bookmaker_offers ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.pick_bookmaker_offers FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.pick_bookmaker_offers TO anon, authenticated, service_role;
GRANT INSERT ON public.pick_bookmaker_offers TO service_role;
CREATE POLICY pick_offers_public_read ON public.pick_bookmaker_offers FOR SELECT TO anon, authenticated
  USING (EXISTS (SELECT 1 FROM public.salmo_picks_ledger p WHERE p.pick_id = pick_bookmaker_offers.pick_id AND p.is_published));
CREATE POLICY pick_offers_service_read ON public.pick_bookmaker_offers FOR SELECT TO service_role USING (true);
CREATE POLICY pick_offers_service_append ON public.pick_bookmaker_offers FOR INSERT TO service_role WITH CHECK (true);

CREATE FUNCTION public.salmo_guard_bookmaker_offer() RETURNS trigger LANGUAGE plpgsql SET search_path = '' AS $$
BEGIN
  IF TG_OP <> 'INSERT' THEN RAISE EXCEPTION 'Bookmaker offers are append-only'; END IF;
  IF NOT EXISTS (SELECT 1 FROM public.salmo_picks_ledger p WHERE p.pick_id = NEW.pick_id
                  AND p.fair_odds IS NOT NULL AND p.sealed_at >= statement_timestamp()
                  AND NEW.quoted_at < p.kickoff_utc
                  AND (NOT NEW.is_best_price OR (p.best_bookmaker = NEW.bookmaker_key
                       AND p.best_odds = NEW.net_odds AND p.ev_pct = NEW.ev_pct))) THEN
    RAISE EXCEPTION 'Offers must be written in the same statement as their sealed pick';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER salmo_guard_bookmaker_offer BEFORE INSERT OR UPDATE OR DELETE ON public.pick_bookmaker_offers
  FOR EACH ROW EXECUTE FUNCTION public.salmo_guard_bookmaker_offer();

-- Keep validating both historical envelope formats, then bind the new summary.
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
    IF NEW.fair_odds IS NOT NULL THEN
      expected := concat_ws('|', expected, NEW.fair_odds::text, NEW.min_playable_odds::text,
                            NEW.playable_books_count::text, NEW.total_books_quoted::text);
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