BEGIN;

CREATE TABLE IF NOT EXISTS public.salmo_b2b_inquiries (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  email text NOT NULL,
  name_or_org text,
  role_type text CHECK (role_type IN ('pro_bettor','quant_group','researcher','platform_media','other')),
  target_tier text CHECK (target_tier IN ('entry_150','pro_250','syndicate_300','custom')),
  use_case text CHECK (char_length(use_case) <= 1000),
  country_code text NOT NULL DEFAULT 'XX',
  source_group text,
  utm_source text,
  utm_medium text,
  utm_campaign text,
  status text NOT NULL DEFAULT 'new' CHECK (status IN ('new','contacted','pilot_approved','active_client','archived')),
  notes text
);
CREATE INDEX IF NOT EXISTS salmo_b2b_inquiries_created_idx ON public.salmo_b2b_inquiries (created_at DESC, id DESC);
CREATE INDEX IF NOT EXISTS salmo_b2b_inquiries_status_idx ON public.salmo_b2b_inquiries (status);

CREATE TABLE IF NOT EXISTS public.salmo_b2b_api_keys (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  client_label text NOT NULL,
  client_email text NOT NULL,
  tier text NOT NULL,
  key_prefix text NOT NULL,
  key_hash_sha256 text UNIQUE NOT NULL CHECK (key_hash_sha256 ~ '^[a-f0-9]{64}$'),
  rate_limit_rpm int NOT NULL DEFAULT 60 CHECK (rate_limit_rpm > 0),
  is_active boolean NOT NULL DEFAULT false,
  expires_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  last_used_at timestamptz
);

CREATE TABLE IF NOT EXISTS public.salmo_compliance_checklist (
  gate_key text PRIMARY KEY,
  category text NOT NULL,
  title text NOT NULL,
  description text NOT NULL,
  is_completed boolean NOT NULL DEFAULT false,
  completed_at timestamptz,
  owner_note text,
  updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.salmo_b2b_inquiries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.salmo_b2b_api_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.salmo_compliance_checklist ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.salmo_b2b_inquiries, public.salmo_b2b_api_keys, public.salmo_compliance_checklist FROM PUBLIC, anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON public.salmo_b2b_inquiries, public.salmo_b2b_api_keys, public.salmo_compliance_checklist TO service_role;

INSERT INTO public.salmo_compliance_checklist (gate_key, category, title, description) VALUES
  ('nm_llc_formation','formation','New Mexico LLC','Verify the $50 filing estimate, registered agent, EIN and US business account (Mercury / Relay).'),
  ('us_cpa_form_5472','us_tax','US CPA: Form 5472 + pro forma 1120','Confirm reporting duties and deadlines with a US CPA, including exposure to the $25,000 penalty. Validate the $600 setup and $50/month planning estimates.'),
  ('id_tax_cfc_review','id_tax','Indonesia tax, treaty and CFC review','Have an Indonesian tax adviser review worldwide income, applicability of the US–Indonesia treaty, and CFC rules.'),
  ('legal_analytics_tos','legal','Analytics-only legal review','Finalize and review Terms of Service, Privacy Policy, 18+ disclaimer and the analytics-only, non-gambling position.'),
  ('billing_rails_ready','billing','Billing rails verification','Verify US LLC invoicing via ACH / wire / USDC and retail high-risk payment provider eligibility. No standard Stripe, Paddle or Lemon Squeezy setup.')
ON CONFLICT (gate_key) DO NOTHING;

COMMIT;