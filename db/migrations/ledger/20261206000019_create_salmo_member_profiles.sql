-- 000019: Member Profiles, Geo/PPP Tier & 1-Time Onboarding Survey Table.
-- Idempotent; never touches public.salmo_picks_ledger or existing triggers.
-- RLS: authenticated users can read/insert/update ONLY their own row (auth.uid() = user_id);
--      service_role has full access for server auth callback & Admin GTM Analytics.

CREATE TABLE IF NOT EXISTS public.salmo_member_profiles (
  user_id                 UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  email                   TEXT NOT NULL CHECK (email = lower(btrim(email)) AND length(email) > 0),
  country_code            TEXT NOT NULL DEFAULT 'UNKNOWN' CHECK (length(country_code) BETWEEN 2 AND 16),
  city                    TEXT,
  ppp_tier                SMALLINT NOT NULL DEFAULT 4 CHECK (ppp_tier IN (1, 2, 3, 4)),
  device_type             TEXT NOT NULL DEFAULT 'desktop' CHECK (device_type IN ('mobile', 'desktop', 'tablet')),
  discovery_source        TEXT,
  favorite_market         TEXT,
  experience_level        TEXT,
  primary_goal            TEXT,
  willingness_to_pay      TEXT,
  login_count             INTEGER NOT NULL DEFAULT 1 CHECK (login_count >= 1),
  last_login_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  onboarding_completed_at TIMESTAMPTZ,
  onboarding_skipped      BOOLEAN NOT NULL DEFAULT false,
  created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_salmo_member_profiles_email
  ON public.salmo_member_profiles (email);

CREATE INDEX IF NOT EXISTS idx_salmo_member_profiles_last_login
  ON public.salmo_member_profiles (last_login_at DESC);

CREATE INDEX IF NOT EXISTS idx_salmo_member_profiles_country_tier
  ON public.salmo_member_profiles (country_code, ppp_tier);

CREATE INDEX IF NOT EXISTS idx_salmo_member_profiles_onboarding_state
  ON public.salmo_member_profiles (onboarding_completed_at, onboarding_skipped);

CREATE OR REPLACE FUNCTION public.set_salmo_member_profiles_updated_at()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_salmo_member_profiles_updated_at ON public.salmo_member_profiles;
CREATE TRIGGER trg_salmo_member_profiles_updated_at
  BEFORE UPDATE ON public.salmo_member_profiles
  FOR EACH ROW
  EXECUTE FUNCTION public.set_salmo_member_profiles_updated_at();

ALTER TABLE public.salmo_member_profiles ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.salmo_member_profiles FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE ON public.salmo_member_profiles TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON public.salmo_member_profiles TO service_role;

DROP POLICY IF EXISTS salmo_member_profiles_select_own ON public.salmo_member_profiles;
CREATE POLICY salmo_member_profiles_select_own
  ON public.salmo_member_profiles
  FOR SELECT
  TO authenticated
  USING (auth.uid() = user_id);

DROP POLICY IF EXISTS salmo_member_profiles_insert_own ON public.salmo_member_profiles;
CREATE POLICY salmo_member_profiles_insert_own
  ON public.salmo_member_profiles
  FOR INSERT
  TO authenticated
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS salmo_member_profiles_update_own ON public.salmo_member_profiles;
CREATE POLICY salmo_member_profiles_update_own
  ON public.salmo_member_profiles
  FOR UPDATE
  TO authenticated
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS salmo_member_profiles_service_all ON public.salmo_member_profiles;
CREATE POLICY salmo_member_profiles_service_all
  ON public.salmo_member_profiles
  FOR ALL
  TO service_role
  USING (true)
  WITH CHECK (true);

NOTIFY pgrst, 'reload schema';
