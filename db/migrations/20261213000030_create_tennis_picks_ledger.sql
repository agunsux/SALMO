-- Phase 9B: Isolated SALMO Tennis Beta Ledger, Organic Cold-Start Elo Ratings & Quota Schema
-- Strictly isolated from football tables (salmo_picks_ledger, api_quota_ledger, archive.*).

BEGIN;

CREATE OR REPLACE FUNCTION public.salmo_tennis_url_quote(val text)
RETURNS text
LANGUAGE plpgsql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
DECLARE
  raw bytea := convert_to(val, 'UTF8');
  out text := '';
  i integer;
  b integer;
BEGIN
  FOR i IN 0 .. octet_length(raw) - 1 LOOP
    b := get_byte(raw, i);
    IF (b BETWEEN 48 AND 57)
       OR (b BETWEEN 65 AND 90)
       OR (b BETWEEN 97 AND 122)
       OR b IN (45, 46, 95, 126, 58) THEN
      out := out || chr(b);
    ELSE
      out := out || '%' || upper(lpad(to_hex(b), 2, '0'));
    END IF;
  END LOOP;
  RETURN out;
END;
$$;

CREATE OR REPLACE FUNCTION public.salmo_tennis_fmt_num(val numeric)
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
  SELECT CASE
    WHEN val = 0 THEN '0'
    WHEN position('.' IN val::text) > 0 THEN coalesce(nullif(rtrim(rtrim(val::text, '0'), '.'), ''), '0')
    ELSE val::text
  END;
$$;

CREATE TABLE IF NOT EXISTS public.salmo_tennis_picks_ledger (
  pick_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tour text NOT NULL CHECK (tour IN ('ATP', 'WTA')),
  sport_key text NOT NULL CHECK (sport_key ~ '^tennis_(atp|wta)_[a-z0-9_]+_singles$'),
  tournament_name text NOT NULL CHECK (length(btrim(tournament_name)) > 0),
  event_id text NOT NULL CHECK (length(btrim(event_id)) > 0),
  player_a text NOT NULL CHECK (length(btrim(player_a)) > 0),
  player_b text NOT NULL CHECK (length(btrim(player_b)) > 0),
  selection text NOT NULL CHECK (length(btrim(selection)) > 0),
  surface text NOT NULL CHECK (surface IN ('Hard', 'Clay', 'Grass')),
  best_of smallint NOT NULL CHECK (best_of IN (3, 5) AND (tour <> 'WTA' OR best_of = 3)),
  market text NOT NULL DEFAULT 'h2h' CHECK (market = 'h2h'),
  retirement_rule text NOT NULL CHECK (
    retirement_rule IN ('ONE_SET_COMPLETED', 'ONE_BALL_PLAYED', 'FULL_MATCH_COMPLETED')
  ),
  soft_book text NOT NULL CHECK (soft_book = lower(btrim(soft_book)) AND length(soft_book) > 0),
  soft_odds numeric(12,6) NOT NULL CHECK (soft_odds >= 1.45 AND soft_odds <= 3.50),
  sharp_book text NOT NULL DEFAULT 'pinnacle' CHECK (sharp_book = 'pinnacle'),
  elo_prob numeric(13,12) NOT NULL CHECK (elo_prob >= 0 AND elo_prob <= 1),
  sharp_prob numeric(13,12) NOT NULL CHECK (sharp_prob > 0 AND sharp_prob < 1),
  sharp_fair_odds numeric(12,6) NOT NULL CHECK (sharp_fair_odds > 1),
  -- Fractional EV per 1U staked (0.025 = +2.5%, 0.120 = +12.0%)
  ev_pct numeric(12,8) NOT NULL CHECK (ev_pct >= 0.025 AND ev_pct <= 0.120),
  elo_status text NOT NULL CHECK (elo_status IN ('ACTIVE', 'WARMING_UP')),
  player_a_matches integer NOT NULL DEFAULT 0 CHECK (player_a_matches >= 0),
  player_b_matches integer NOT NULL DEFAULT 0 CHECK (player_b_matches >= 0),
  quoted_at timestamptz NOT NULL,
  starts_at timestamptz NOT NULL,
  sealed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  inserted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  model_version text NOT NULL CHECK (length(btrim(model_version)) > 0),
  stake_units numeric(4,2) NOT NULL DEFAULT 1.00 CHECK (stake_units = 1.00),
  seal_payload text NOT NULL,
  seal_hash text NOT NULL UNIQUE CHECK (seal_hash ~ '^[a-f0-9]{64}$'),
  is_published boolean NOT NULL DEFAULT true,
  settlement_status text NOT NULL DEFAULT 'PENDING' CHECK (
    settlement_status IN ('PENDING', 'WIN', 'LOSS', 'VOID')
  ),
  match_status text CHECK (match_status IN ('COMPLETED', 'RET', 'W/O')),
  winner text,
  score_summary text,
  sets_completed smallint CHECK (sets_completed IS NULL OR sets_completed >= 0),
  pnl_units numeric(12,6),
  settled_at timestamptz,
  elo_updated boolean NOT NULL DEFAULT false,
  UNIQUE (event_id, quoted_at, market, selection, soft_book),
  CHECK (player_a <> player_b AND selection IN (player_a, player_b)),
  CHECK (quoted_at < starts_at AND sealed_at < starts_at),
  CHECK (elo_status = 'WARMING_UP' OR abs(elo_prob - sharp_prob) <= 0.120000000001),
  CHECK (
    CASE
      WHEN settlement_status = 'PENDING' THEN
        num_nonnulls(match_status, winner, score_summary, sets_completed, pnl_units, settled_at) = 0
        AND elo_updated = false
      ELSE
        settled_at IS NOT NULL
        AND settled_at >= starts_at
        AND pnl_units IS NOT NULL
        AND (settlement_status = 'VOID' OR winner IN (player_a, player_b))
        AND pnl_units = CASE settlement_status
          WHEN 'WIN' THEN round(soft_odds - 1, 6)
          WHEN 'LOSS' THEN -1
          ELSE 0
        END
    END
  )
);

CREATE INDEX IF NOT EXISTS salmo_tennis_picks_tour_starts_idx
  ON public.salmo_tennis_picks_ledger (tour, starts_at DESC);
CREATE INDEX IF NOT EXISTS salmo_tennis_picks_pending_idx
  ON public.salmo_tennis_picks_ledger (starts_at)
  WHERE settlement_status = 'PENDING';
CREATE INDEX IF NOT EXISTS salmo_tennis_picks_settled_idx
  ON public.salmo_tennis_picks_ledger (settled_at DESC, starts_at DESC, pick_id)
  WHERE is_published AND settlement_status <> 'PENDING';
CREATE UNIQUE INDEX IF NOT EXISTS salmo_tennis_picks_active_event_uidx
  ON public.salmo_tennis_picks_ledger (event_id)
  WHERE settlement_status = 'PENDING';

CREATE OR REPLACE FUNCTION public.salmo_guard_tennis_sealed_pick()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
DECLARE
  expected text;
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF NEW.starts_at <= clock_timestamp() + interval '15 minutes'
       OR NEW.quoted_at >= NEW.starts_at
       OR NEW.sealed_at < statement_timestamp()
       OR NEW.sealed_at > clock_timestamp()
       OR NEW.sealed_at >= NEW.starts_at
       OR NEW.settlement_status <> 'PENDING' THEN
      RAISE EXCEPTION 'Tennis pick must be sealed strictly before match start with >= 15 min lead';
    END IF;

    expected := concat_ws('|',
      'sport=TENNIS',
      'tour=' || public.salmo_tennis_url_quote(NEW.tour),
      'surface=' || public.salmo_tennis_url_quote(NEW.surface),
      'best_of=' || NEW.best_of::text,
      'retirement_rule=' || public.salmo_tennis_url_quote(NEW.retirement_rule),
      'schema=' || public.salmo_tennis_url_quote(NEW.model_version),
      'market=' || public.salmo_tennis_url_quote(NEW.market),
      'event_id=' || public.salmo_tennis_url_quote(NEW.event_id),
      'player_a=' || public.salmo_tennis_url_quote(NEW.player_a),
      'player_b=' || public.salmo_tennis_url_quote(NEW.player_b),
      'selection=' || public.salmo_tennis_url_quote(NEW.selection),
      'soft_book=' || public.salmo_tennis_url_quote(NEW.soft_book),
      'soft_odds=' || public.salmo_tennis_fmt_num(NEW.soft_odds),
      'elo_prob=' || public.salmo_tennis_fmt_num(NEW.elo_prob),
      'sharp_prob=' || public.salmo_tennis_fmt_num(NEW.sharp_prob),
      'ev_pct=' || public.salmo_tennis_fmt_num(NEW.ev_pct),
      'quoted_at=' || public.salmo_tennis_url_quote(to_char(NEW.quoted_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"+00:00"')),
      'starts_at=' || public.salmo_tennis_url_quote(to_char(NEW.starts_at AT TIME ZONE 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS.US"+00:00"'))
    );

    IF NEW.seal_payload <> expected
       OR NEW.seal_hash <> encode(sha256(convert_to(expected, 'UTF8')), 'hex') THEN
      RAISE EXCEPTION 'Tennis canonical SHA-256 seal mismatch';
    END IF;
    RETURN NEW;
  END IF;

  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'Tennis sealed picks are append-only';
  END IF;

  IF (to_jsonb(NEW) - ARRAY['settlement_status', 'match_status', 'winner', 'score_summary', 'sets_completed', 'pnl_units', 'settled_at', 'elo_updated'])
     IS DISTINCT FROM
     (to_jsonb(OLD) - ARRAY['settlement_status', 'match_status', 'winner', 'score_summary', 'sets_completed', 'pnl_units', 'settled_at', 'elo_updated']) THEN
    RAISE EXCEPTION 'Tennis sealed prediction fields are immutable';
  END IF;

  IF OLD.settlement_status <> 'PENDING'
     OR NEW.settlement_status = 'PENDING'
     OR OLD.starts_at > clock_timestamp()
     OR NEW.settled_at > clock_timestamp() THEN
    RAISE EXCEPTION 'Only one post-match tennis settlement is allowed';
  END IF;

  RETURN NEW;
END;
$$;

REVOKE ALL ON FUNCTION public.salmo_tennis_url_quote(text) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.salmo_tennis_fmt_num(numeric) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.salmo_guard_tennis_sealed_pick() FROM PUBLIC, anon, authenticated;

DROP TRIGGER IF EXISTS salmo_guard_tennis_sealed_pick ON public.salmo_tennis_picks_ledger;
CREATE TRIGGER salmo_guard_tennis_sealed_pick
  BEFORE INSERT OR UPDATE OR DELETE ON public.salmo_tennis_picks_ledger
  FOR EACH ROW EXECUTE FUNCTION public.salmo_guard_tennis_sealed_pick();

-- Lightweight organic cold-start Elo state (zero non-commercial Jeff Sackmann imports)
CREATE TABLE IF NOT EXISTS public.salmo_tennis_player_ratings (
  tour text NOT NULL CHECK (tour IN ('ATP', 'WTA')),
  player_name text NOT NULL CHECK (length(btrim(player_name)) > 0),
  elo_rating numeric(10,4) NOT NULL DEFAULT 1500.0,
  matches_played integer NOT NULL DEFAULT 0 CHECK (matches_played >= 0),
  last_match_at timestamptz,
  last_match_retired boolean NOT NULL DEFAULT false,
  updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY (tour, player_name)
);

-- Isolated tennis quota ledger (never writes to football public.api_quota_ledger)
CREATE TABLE IF NOT EXISTS public.salmo_tennis_quota_ledger (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  provider text NOT NULL DEFAULT 'the_odds_api' CHECK (provider = 'the_odds_api'),
  endpoint text NOT NULL,
  month_key date NOT NULL,
  run_id uuid NOT NULL,
  cost_units integer NOT NULL CHECK (cost_units >= 0),
  http_status integer CHECK (http_status BETWEEN 100 AND 599),
  reported_used integer CHECK (reported_used >= 0),
  reported_remaining integer CHECK (reported_remaining >= 0),
  created_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX IF NOT EXISTS salmo_tennis_quota_month_idx
  ON public.salmo_tennis_quota_ledger (month_key, created_at DESC);

-- Strict Row-Level Security
ALTER TABLE public.salmo_tennis_picks_ledger ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.salmo_tennis_player_ratings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.salmo_tennis_quota_ledger ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.salmo_tennis_picks_ledger, public.salmo_tennis_player_ratings, public.salmo_tennis_quota_ledger
  FROM PUBLIC, anon, authenticated, service_role;

GRANT SELECT ON public.salmo_tennis_picks_ledger, public.salmo_tennis_player_ratings TO anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.salmo_tennis_picks_ledger, public.salmo_tennis_player_ratings, public.salmo_tennis_quota_ledger TO service_role;

DROP POLICY IF EXISTS salmo_tennis_public_picks ON public.salmo_tennis_picks_ledger;
CREATE POLICY salmo_tennis_public_picks
  ON public.salmo_tennis_picks_ledger FOR SELECT TO anon, authenticated USING (is_published);

DROP POLICY IF EXISTS salmo_tennis_service_picks ON public.salmo_tennis_picks_ledger;
CREATE POLICY salmo_tennis_service_picks
  ON public.salmo_tennis_picks_ledger FOR ALL TO service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS salmo_tennis_ratings_public_read ON public.salmo_tennis_player_ratings;
CREATE POLICY salmo_tennis_ratings_public_read
  ON public.salmo_tennis_player_ratings FOR SELECT TO anon, authenticated USING (true);

DROP POLICY IF EXISTS salmo_tennis_ratings_service_write ON public.salmo_tennis_player_ratings;
CREATE POLICY salmo_tennis_ratings_service_write
  ON public.salmo_tennis_player_ratings FOR ALL TO service_role USING (true) WITH CHECK (true);

DROP POLICY IF EXISTS salmo_tennis_quota_service ON public.salmo_tennis_quota_ledger;
CREATE POLICY salmo_tennis_quota_service
  ON public.salmo_tennis_quota_ledger FOR ALL TO service_role USING (true) WITH CHECK (true);

-- Isolated Tennis KPI & Equity Curve Views
CREATE OR REPLACE VIEW public.v_salmo_tennis_kpis
WITH (security_invoker = true) AS
WITH published AS (
  SELECT * FROM public.salmo_tennis_picks_ledger WHERE is_published
)
SELECT
  'OVERALL'::text AS scope,
  NULL::text AS tour,
  count(*) FILTER (WHERE settlement_status <> 'PENDING') AS total_settled_bets,
  count(*) FILTER (WHERE settlement_status = 'PENDING') AS pending_bets,
  count(*) FILTER (WHERE settlement_status = 'WIN') AS wins,
  count(*) FILTER (WHERE settlement_status = 'LOSS') AS losses,
  count(*) FILTER (WHERE settlement_status = 'VOID') AS voids,
  count(*) FILTER (WHERE settlement_status NOT IN ('VOID', 'PENDING')) AS total_staked_units,
  coalesce(sum(pnl_units), 0) AS net_profit_units,
  100.0 * sum(pnl_units) / nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID', 'PENDING')), 0) AS roi_yield_pct,
  100.0 * count(*) FILTER (WHERE settlement_status = 'WIN') /
    nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID', 'PENDING')), 0) AS win_rate_pct,
  avg(soft_odds) FILTER (WHERE settlement_status <> 'PENDING') AS avg_odds,
  avg(ev_pct) FILTER (WHERE settlement_status <> 'PENDING') AS avg_ev_pct,
  count(*) FILTER (WHERE elo_status = 'ACTIVE') AS active_elo_picks,
  count(*) FILTER (WHERE elo_status = 'WARMING_UP') AS warming_up_elo_picks
FROM published
UNION ALL
SELECT
  'TOUR'::text AS scope,
  tour,
  count(*) FILTER (WHERE settlement_status <> 'PENDING'),
  count(*) FILTER (WHERE settlement_status = 'PENDING'),
  count(*) FILTER (WHERE settlement_status = 'WIN'),
  count(*) FILTER (WHERE settlement_status = 'LOSS'),
  count(*) FILTER (WHERE settlement_status = 'VOID'),
  count(*) FILTER (WHERE settlement_status NOT IN ('VOID', 'PENDING')),
  coalesce(sum(pnl_units), 0),
  100.0 * sum(pnl_units) / nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID', 'PENDING')), 0),
  100.0 * count(*) FILTER (WHERE settlement_status = 'WIN') /
    nullif(count(*) FILTER (WHERE settlement_status NOT IN ('VOID', 'PENDING')), 0),
  avg(soft_odds) FILTER (WHERE settlement_status <> 'PENDING'),
  avg(ev_pct) FILTER (WHERE settlement_status <> 'PENDING'),
  count(*) FILTER (WHERE elo_status = 'ACTIVE'),
  count(*) FILTER (WHERE elo_status = 'WARMING_UP')
FROM published
GROUP BY tour;

CREATE OR REPLACE VIEW public.v_salmo_tennis_equity_curve
WITH (security_invoker = true) AS
SELECT
  pick_id,
  tour,
  settled_at,
  starts_at,
  pnl_units,
  sum(pnl_units) OVER (ORDER BY settled_at, starts_at, pick_id ROWS UNBOUNDED PRECEDING) AS equity_units
FROM public.salmo_tennis_picks_ledger
WHERE is_published AND settlement_status <> 'PENDING';

REVOKE ALL ON public.v_salmo_tennis_kpis, public.v_salmo_tennis_equity_curve
  FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.v_salmo_tennis_kpis, public.v_salmo_tennis_equity_curve
  TO anon, authenticated, service_role;

COMMIT;
