-- Run as one transaction. No ledger rows, triggers, or per-pick seals are changed.
SET LOCAL lock_timeout = '5s';
ALTER TABLE public.salmo_member_profiles
  ADD COLUMN IF NOT EXISTS signup_at timestamptz,
  ADD COLUMN IF NOT EXISTS member_number bigint,
  ADD COLUMN IF NOT EXISTS member_code text,
  ADD COLUMN IF NOT EXISTS preferred_leagues text[] NOT NULL DEFAULT ARRAY['E0','E1','E2','E3','I1','I2','D1','T1'],
  ADD COLUMN IF NOT EXISTS default_bankroll numeric(12,2) NOT NULL DEFAULT 1000.00,
  ADD COLUMN IF NOT EXISTS default_unit_size numeric(10,2) NOT NULL DEFAULT 10.00;

UPDATE public.salmo_member_profiles p SET signup_at = u.created_at
FROM auth.users u WHERE u.id = p.user_id AND p.signup_at IS NULL AND u.created_at IS NOT NULL;
UPDATE public.salmo_member_profiles SET signup_at = created_at WHERE signup_at IS NULL;

CREATE SEQUENCE IF NOT EXISTS public.salmo_member_number_seq AS bigint;
ALTER SEQUENCE public.salmo_member_number_seq OWNED BY public.salmo_member_profiles.member_number;
WITH numbered AS (
  SELECT user_id, row_number() OVER (ORDER BY signup_at, user_id) +
    (SELECT coalesce(max(member_number), 0) FROM public.salmo_member_profiles) AS n
  FROM public.salmo_member_profiles WHERE member_code IS NULL
)
UPDATE public.salmo_member_profiles p
SET member_number = n, member_code = 'SLM-' || lpad(n::text, greatest(4, length(n::text)), '0')
FROM numbered WHERE p.user_id = numbered.user_id;
SELECT setval('public.salmo_member_number_seq', greatest(1, last_value, max_number), is_called OR max_number > 0)
FROM public.salmo_member_number_seq CROSS JOIN (
  SELECT coalesce(max(member_number), 0) AS max_number FROM public.salmo_member_profiles
) AS members;

ALTER TABLE public.salmo_member_profiles
  ALTER COLUMN signup_at SET NOT NULL,
  ALTER COLUMN member_number SET NOT NULL,
  ALTER COLUMN member_code SET NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS salmo_member_number_unique ON public.salmo_member_profiles(member_number);
CREATE UNIQUE INDEX IF NOT EXISTS salmo_member_code_unique ON public.salmo_member_profiles(member_code);

CREATE OR REPLACE FUNCTION public.assign_salmo_member_identity() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
BEGIN
  IF TG_OP = 'UPDATE' THEN
    NEW.member_number := OLD.member_number;
    NEW.member_code := OLD.member_code;
    NEW.signup_at := OLD.signup_at;
  ELSE
    NEW.member_number := nextval('public.salmo_member_number_seq');
    NEW.member_code := 'SLM-' || lpad(NEW.member_number::text, greatest(4, length(NEW.member_number::text)), '0');
    NEW.signup_at := coalesce((SELECT created_at FROM auth.users WHERE id = NEW.user_id), NEW.created_at);
  END IF;
  IF NOT (NEW.preferred_leagues <@ ARRAY['E0','E1','E2','E3','I1','I2','D1','T1']::text[])
     OR NOT (NEW.default_bankroll BETWEEN 0.01 AND 9999999999.99)
     OR NOT (NEW.default_unit_size BETWEEN 0.01 AND 99999999.99) THEN
    RAISE EXCEPTION 'Invalid member preferences';
  END IF;
  RETURN NEW;
END;
$$;
REVOKE ALL ON FUNCTION public.assign_salmo_member_identity() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS trg_salmo_member_identity ON public.salmo_member_profiles;
CREATE TRIGGER trg_salmo_member_identity BEFORE INSERT OR UPDATE ON public.salmo_member_profiles
FOR EACH ROW EXECUTE FUNCTION public.assign_salmo_member_identity();

CREATE TABLE IF NOT EXISTS public.salmo_member_tracked_picks (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
  pick_id uuid NOT NULL REFERENCES public.salmo_picks_ledger(pick_id) ON DELETE CASCADE,
  stake_units numeric(10,2) NOT NULL DEFAULT 1.00 CHECK (stake_units > 0 AND stake_units <= 100),
  odds_taken numeric(8,3) CHECK (odds_taken BETWEEN 1.01 AND 99999.999),
  notes text CHECK (length(notes) <= 280),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, pick_id)
);
CREATE INDEX IF NOT EXISTS salmo_tracked_user_created_idx ON public.salmo_member_tracked_picks(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS salmo_tracked_pick_idx ON public.salmo_member_tracked_picks(pick_id);
ALTER TABLE public.salmo_member_tracked_picks ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.salmo_member_tracked_picks FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.salmo_member_tracked_picks TO service_role;

-- Genesis: 64 ASCII zeroes. A unique predecessor prevents forks, including at genesis.
CREATE TABLE IF NOT EXISTS public.salmo_public_seal_chain (
  id bigserial PRIMARY KEY,
  seal_date_utc date NOT NULL,
  run_label text NOT NULL,
  prev_chain_hash char(64) NOT NULL UNIQUE CHECK (prev_chain_hash ~ '^[a-f0-9]{64}$'),
  chain_hash char(64) NOT NULL UNIQUE CHECK (chain_hash ~ '^[a-f0-9]{64}$'),
  pick_count int NOT NULL CHECK (pick_count > 0),
  pick_ids jsonb NOT NULL CHECK (jsonb_array_length(pick_ids) = pick_count),
  canonical_payload text NOT NULL,
  telegram_channel_message_id text,
  telegram_delivery_status text NOT NULL DEFAULT 'NOT_CONFIGURED',
  telegram_sent_at timestamptz,
  earliest_kickoff_utc timestamptz NOT NULL,
  telegram_error text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (CASE telegram_delivery_status
    WHEN 'CONFIRMED_PRE_KICKOFF' THEN telegram_channel_message_id IS NOT NULL AND telegram_sent_at IS NOT NULL AND telegram_sent_at < earliest_kickoff_utc
    WHEN 'CONFIRMED_POST_KICKOFF' THEN telegram_channel_message_id IS NOT NULL AND telegram_sent_at IS NOT NULL AND telegram_sent_at >= earliest_kickoff_utc
    WHEN 'FAILED' THEN telegram_channel_message_id IS NULL AND telegram_sent_at IS NULL
    WHEN 'NOT_CONFIGURED' THEN telegram_channel_message_id IS NULL AND telegram_sent_at IS NULL
    ELSE false END)
);
CREATE INDEX IF NOT EXISTS salmo_public_seal_created_idx ON public.salmo_public_seal_chain(created_at DESC);
ALTER TABLE public.salmo_public_seal_chain ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.salmo_public_seal_chain FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT ON public.salmo_public_seal_chain TO service_role;
GRANT UPDATE (telegram_channel_message_id, telegram_delivery_status, telegram_sent_at, telegram_error)
  ON public.salmo_public_seal_chain TO service_role;
GRANT USAGE ON SEQUENCE public.salmo_public_seal_chain_id_seq TO service_role;

CREATE OR REPLACE VIEW public.v_salmo_chain_seal_audit WITH (security_invoker = true) AS
SELECT telegram_delivery_status AS status, count(*) AS batches, sum(pick_count) AS picks
FROM public.salmo_public_seal_chain GROUP BY telegram_delivery_status;
REVOKE ALL ON public.v_salmo_chain_seal_audit FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT ON public.v_salmo_chain_seal_audit TO service_role;
NOTIFY pgrst, 'reload schema';