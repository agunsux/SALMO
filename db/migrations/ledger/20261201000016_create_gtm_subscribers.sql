-- 000016: Zero-friction Freemium Lead Capture & PPP Early-Access Waitlist table.
-- Strict RLS: zero access for anon/authenticated; writes exclusively via service_role.
-- Idempotent; never touches public.salmo_picks_ledger or existing triggers.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS public.salmo_subscribers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email text NOT NULL UNIQUE CHECK (email = lower(btrim(email)) AND email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  locale text NOT NULL DEFAULT 'en',
  country_code text CHECK (country_code IS NULL OR country_code ~ '^[A-Z]{2}$'),
  channel_preference text NOT NULL DEFAULT 'email' CHECK (channel_preference IN ('email', 'telegram', 'whatsapp')),
  intent text NOT NULL DEFAULT 'weekly_digest' CHECK (intent IN ('weekly_digest', 'pro_early_access', 'api_waitlist')),
  source_path text,
  is_active boolean NOT NULL DEFAULT true,
  unsubscribe_token text NOT NULL UNIQUE DEFAULT encode(extensions.gen_random_bytes(16), 'hex'),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS salmo_subscribers_active_intent_idx
  ON public.salmo_subscribers (is_active, intent, created_at DESC);

ALTER TABLE public.salmo_subscribers ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.salmo_subscribers FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE ON public.salmo_subscribers TO service_role;

DROP POLICY IF EXISTS salmo_service_subscribers ON public.salmo_subscribers;
CREATE POLICY salmo_service_subscribers ON public.salmo_subscribers
  FOR ALL TO service_role USING (true) WITH CHECK (true);
