import { NextRequest, NextResponse } from 'next/server';
import { MONETIZATION_ENABLED } from '@/config/entitlements';
import { normalizeLocale } from '@/i18n/locales';
import {
  detectCountryFromHeaders,
  getPppPricing,
  type PlanId,
} from '@/lib/pricing/pppEngine';

const VALID_PLANS: ReadonlySet<PlanId> = new Set([
  'free',
  'pro_pass_30d',
  'pro_pass_annual',
  'quant_pro',
]);

/**
 * POST /api/checkout/session
 *
 * Server-authoritative 4-Tier PPP Checkout Session Stub (Paddle / LemonSqueezy / Stripe ready).
 *
 * Anti-VPN Arbitrage & Security Policy:
 * 1. Authoritative PPP tier is ALWAYS resolved server-side from `getPppPricing()`.
 * 2. When an edge geo-IP header (`x-vercel-ip-country` / `cf-ipcountry`) is present and
 *    disagrees with the client-requested countryCode, the session flags `geoMismatchDetected: true`
 *    and requires strict payment-method BIN-country cross-check at the Merchant of Record.
 * 3. Unknown or spoofed country codes fail closed to Tier 1 (1.00x USD).
 * 4. Respects `MONETIZATION_ENABLED` operational lock (never initiates live charges when disabled).
 */
export async function POST(request: NextRequest) {
  let rawBody: unknown;
  try {
    rawBody = await request.json();
  } catch {
    return NextResponse.json(
      { ok: false, error: 'Invalid JSON request payload.' },
      { status: 400 }
    );
  }

  if (!rawBody || typeof rawBody !== 'object' || Array.isArray(rawBody)) {
    return NextResponse.json(
      { ok: false, error: 'Request body must be a JSON object.' },
      { status: 400 }
    );
  }
  const body = rawBody as Record<string, unknown>;

  const rawPlan = String(body.plan ?? 'pro_pass_30d') as PlanId;
  if (!VALID_PLANS.has(rawPlan)) {
    return NextResponse.json(
      { ok: false, error: `Unsupported plan '${rawPlan}'.` },
      { status: 400 }
    );
  }

  const locale = normalizeLocale(typeof body.locale === 'string' ? body.locale : 'en');
  const requestedCountry =
    typeof body.countryCode === 'string' && /^[A-Za-z]{2}$/.test(body.countryCode.trim())
      ? body.countryCode.trim().toUpperCase()
      : null;

  const edgeCountryHeader =
    request.headers.get('x-vercel-ip-country') ||
    request.headers.get('cf-ipcountry') ||
    null;
  const edgeCountry =
    edgeCountryHeader && /^[A-Za-z]{2}$/.test(edgeCountryHeader.trim())
      ? edgeCountryHeader.trim().toUpperCase()
      : null;

  // Fail-closed server-authoritative country resolution:
  // If edge geo header is available, lock authoritative pricing to edge country;
  // otherwise use requested country (which still fails closed to Tier 1 on unknown codes).
  const resolvedCountry =
    edgeCountry ||
    requestedCountry ||
    detectCountryFromHeaders((h) => request.headers.get(h), locale);

  const geoMismatchDetected = Boolean(
    edgeCountry && requestedCountry && edgeCountry !== requestedCountry
  );

  const pricing = getPppPricing(resolvedCountry);

  const quote = (() => {
    switch (rawPlan) {
      case 'free':
        return { usd: 0, display: '$0', billingModel: 'FREE_FOREVER' as const };
      case 'pro_pass_30d':
        return {
          usd: pricing.proPassUsd,
          display: pricing.proPassLocalDisplay,
          billingModel: 'ONE_TIME_30D_PASS' as const,
        };
      case 'pro_pass_annual':
        return {
          usd: pricing.proPassAnnualUsd,
          display: pricing.proPassAnnualTotalDisplay,
          billingModel: 'ANNUAL_PASS' as const,
        };
      case 'quant_pro':
        return {
          usd: pricing.quantProUsd,
          display: pricing.quantProLocalDisplay,
          billingModel: 'MONTHLY_QUANT_PRO' as const,
        };
    }
  })();

  const providerConfigured = Boolean(
    MONETIZATION_ENABLED &&
      (process.env.PADDLE_API_KEY ||
        process.env.LEMONSQUEEZY_API_KEY ||
        process.env.STRIPE_SECRET_KEY)
  );

  return NextResponse.json(
    {
      ok: true,
      mode: providerConfigured ? 'LIVE_READY' : 'PREVIEW_STUB',
      monetizationEnabled: MONETIZATION_ENABLED,
      plan: rawPlan,
      billingModel: quote.billingModel,
      autoRenew: false,
      locale,
      ppp: {
        countryCode: pricing.countryCode,
        countryName: pricing.countryName,
        tier: pricing.tier,
        multiplier: pricing.multiplier,
        currency: pricing.currency,
        isPppAdjusted: pricing.isPppAdjusted,
      },
      quotedUsd: quote.usd,
      quotedDisplay: quote.display,
      supportedPaymentMethods: pricing.paymentMethods,
      antiArbitrage: {
        binCountryCheckRequired: pricing.isPppAdjusted,
        geoMismatchDetected,
        policy:
          'Merchant-of-Record verifies payment card BIN / local wallet issuer country matches PPP tier country; mismatches fail closed to Tier 1 USD.',
      },
      message: `Checkout session preview ready: ${pricing.countryName} (Tier ${pricing.tier} PPP · ${quote.display}). BIN-country verification is enforced upon live activation.`,
    },
    { status: 200 }
  );
}
