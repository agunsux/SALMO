-- 000020: Expand salmo_analytics_events for AI / LLM traffic source, magic_link funnel tracking, and utm_campaign index.
-- Idempotent; safely drops existing event_type/source_group CHECK constraints before re-adding.
-- Never touches public.salmo_picks_ledger or auth.users.

DO $$
DECLARE
  r RECORD;
BEGIN
  FOR r IN
    SELECT c.conname
    FROM pg_constraint c
    JOIN pg_class t ON t.oid = c.conrelid
    JOIN pg_namespace n ON n.oid = t.relnamespace
    WHERE n.nspname = 'public'
      AND t.relname = 'salmo_analytics_events'
      AND c.contype = 'c'
      AND (
        pg_get_constraintdef(c.oid) ILIKE '%event_type%'
        OR pg_get_constraintdef(c.oid) ILIKE '%source_group%'
      )
  LOOP
    EXECUTE format('ALTER TABLE public.salmo_analytics_events DROP CONSTRAINT IF EXISTS %I', r.conname);
  END LOOP;
END $$;

ALTER TABLE public.salmo_analytics_events
  ADD CONSTRAINT salmo_analytics_events_event_type_check
  CHECK (event_type IN ('pageview', 'signup', 'magic_link'));

ALTER TABLE public.salmo_analytics_events
  ADD CONSTRAINT salmo_analytics_events_source_group_check
  CHECK (
    source_group IN (
      'Reddit',
      'Telegram',
      'Discord',
      'X / Twitter',
      'Google Search',
      'AI / LLM',
      'Direct',
      'Other'
    )
  );

CREATE INDEX IF NOT EXISTS idx_salmo_analytics_campaign
  ON public.salmo_analytics_events (utm_campaign, created_at DESC)
  WHERE utm_campaign IS NOT NULL;
