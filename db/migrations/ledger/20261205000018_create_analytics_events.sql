-- 000018: Lightweight Privacy-First Geo & Traffic Analytics Events Table (YouTube Studio MVP).
-- Strict RLS: zero direct access for anon/authenticated; server routes write/read exclusively via service_role.
-- Stores ONLY daily salted anonymous visitor hashes (no raw IP addresses or PII).
-- Idempotent; never touches public.salmo_picks_ledger or existing triggers.

CREATE TABLE IF NOT EXISTS public.salmo_analytics_events (
  id            BIGSERIAL PRIMARY KEY,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  event_date    DATE NOT NULL DEFAULT ((NOW() AT TIME ZONE 'UTC')::date),
  event_type    TEXT NOT NULL CHECK (event_type IN ('pageview', 'signup')),
  visitor_hash  TEXT NOT NULL CHECK (length(visitor_hash) BETWEEN 16 AND 64),
  path          TEXT NOT NULL CHECK (length(path) BETWEEN 1 AND 255),
  country_code  CHAR(2) NOT NULL DEFAULT 'XX' CHECK (country_code ~ '^[A-Z]{2}$'),
  source_group  TEXT NOT NULL DEFAULT 'Direct' CHECK (
                  source_group IN ('Reddit', 'Telegram', 'Discord', 'X / Twitter', 'Google Search', 'Direct', 'Other')
                ),
  source_detail TEXT,
  utm_source    TEXT,
  utm_medium    TEXT,
  utm_campaign  TEXT
);

CREATE INDEX IF NOT EXISTS idx_salmo_analytics_created_at
  ON public.salmo_analytics_events (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_salmo_analytics_date_type
  ON public.salmo_analytics_events (event_date DESC, event_type);

CREATE INDEX IF NOT EXISTS idx_salmo_analytics_country
  ON public.salmo_analytics_events (country_code, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_salmo_analytics_source
  ON public.salmo_analytics_events (source_group, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_salmo_analytics_path
  ON public.salmo_analytics_events (path, created_at DESC);

ALTER TABLE public.salmo_analytics_events ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON public.salmo_analytics_events FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT ON public.salmo_analytics_events TO service_role;
GRANT USAGE, SELECT ON SEQUENCE public.salmo_analytics_events_id_seq TO service_role;

DROP POLICY IF EXISTS salmo_analytics_service ON public.salmo_analytics_events;
CREATE POLICY salmo_analytics_service
  ON public.salmo_analytics_events
  FOR ALL
  TO service_role
  USING (true)
  WITH CHECK (true);
