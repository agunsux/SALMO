'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Check, CreditCard, Globe2, ShieldCheck, Sparkles } from 'lucide-react';
import { MONETIZATION_ENABLED } from '@/config/entitlements';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { SELECTABLE_PPP_COUNTRIES, type PlanId } from '@/lib/pricing/pppEngine';
import type { SubscriberIntent } from '@/lib/gtm/subscribeValidation';
import { useEditorial } from './EditorialContext';
import { PppEarlyAccessModal } from './LeadCaptureCard';

export function PricingSection({
  locale,
  dict,
  showComparison = false,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  showComparison?: boolean;
}) {
  const { countryCode, setCountryCode, pricing } = useEditorial();
  const [annual, setAnnual] = useState(false);
  const [checkoutFeedback, setCheckoutFeedback] = useState<string | null>(null);
  const [loadingPlan, setLoadingPlan] = useState<PlanId | null>(null);
  const [earlyAccessModal, setEarlyAccessModal] = useState<{
    planLabel: string;
    priceDisplay: string;
    intent: SubscriberIntent;
  } | null>(null);

  async function handleCheckout(plan: PlanId) {
    if (!MONETIZATION_ENABLED) {
      const isQuant = plan === 'quant_pro';
      const priceDisplay = isQuant
        ? pricing.quantProLocalDisplay
        : plan === 'pro_pass_annual'
        ? `${pricing.proPassAnnualMonthlyDisplay} (${pricing.proPassAnnualTotalDisplay})`
        : pricing.proPassLocalDisplay;
      setEarlyAccessModal({
        planLabel: isQuant ? dict.pricing.quantName : dict.pricing.proName,
        priceDisplay,
        intent: isQuant ? 'api_waitlist' : 'pro_early_access',
      });
      return;
    }

    setLoadingPlan(plan);
    setCheckoutFeedback(null);
    try {
      const res = await fetch('/api/checkout/session', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ plan, countryCode: pricing.countryCode, locale }),
      });
      const data = await res.json();
      setCheckoutFeedback(
        data?.message ||
          `Session prepared (${pricing.countryName}, Tier ${pricing.tier} PPP · ${data?.quotedDisplay ?? pricing.proPassLocalDisplay}).`
      );
    } catch {
      setCheckoutFeedback('Unable to initialize checkout preview right now.');
    } finally {
      setLoadingPlan(null);
    }
  }

  const bannerText = pricing.isPppAdjusted
    ? dict.pricing.pppBanner.replace('{country}', pricing.countryName)
    : dict.pricing.pppStandard.replace('{country}', pricing.countryName);

  const proPrice = annual ? pricing.proPassAnnualMonthlyDisplay : pricing.proPassLocalDisplay;
  const proPeriod = annual ? dict.pricing.proPeriodAnnual : dict.pricing.proPeriod30d;

  return (
    <section className="space-y-8">
      {/* Section Header */}
      <div className="flex flex-col gap-5 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
            {dict.pricing.eyebrow}
          </p>
          <h2 className="font-display mt-2 text-3xl font-extrabold text-[var(--text-primary)] sm:text-4xl">
            {dict.pricing.title}
          </h2>
          <p className="mt-2.5 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.pricing.subtitle}
          </p>
        </div>

        {/* Unobtrusive Region Selector + Billing Toggle */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1.5">
            <Globe2 className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            <label htmlFor="ppp-region-select" className="sr-only">
              {dict.pricing.regionLabel}
            </label>
            <select
              id="ppp-region-select"
              value={countryCode}
              onChange={(e) => setCountryCode(e.target.value)}
              className="bg-transparent font-quant text-xs font-medium text-[var(--text-primary)] outline-none"
            >
              {SELECTABLE_PPP_COUNTRIES.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div className="inline-flex rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
            <button
              type="button"
              onClick={() => setAnnual(false)}
              className={`rounded-full px-3 py-1 transition-colors ${
                !annual ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm' : 'text-[var(--text-secondary)]'
              }`}
            >
              {dict.pricing.billingPass}
            </button>
            <button
              type="button"
              onClick={() => setAnnual(true)}
              className={`rounded-full px-3 py-1 transition-colors ${
                annual ? 'bg-[var(--bg-surface)] font-semibold text-[var(--text-primary)] shadow-sm' : 'text-[var(--text-secondary)]'
              }`}
            >
              {dict.pricing.billingAnnual}
            </button>
          </div>
        </div>
      </div>

      {/* Calm Architectural Terracotta Fair-Access Pill (NO cheap "70% OFF SALE!" strikethroughs) */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-4 py-3">
        <div className="flex items-center gap-2.5 text-xs font-medium text-[var(--text-primary)]">
          <Sparkles className="h-4 w-4 shrink-0 text-[var(--accent-terracotta)]" />
          <span>{bannerText}</span>
        </div>
        <span className="font-quant text-[11px] text-[var(--text-secondary)]">
          PPP Tier {pricing.tier} · {pricing.multiplier.toFixed(2)}x · {pricing.currency}
        </span>
      </div>

      {/* 3-Tier Bento Pricing Grid */}
      <div className="grid gap-5 lg:grid-cols-3">
        {/* Plan 1: Free Explorer */}
        <article className="bento-card flex flex-col justify-between p-6">
          <div>
            <p className="font-quant text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              {dict.pricing.freeName}
            </p>
            <div className="mt-4 flex items-baseline gap-2">
              <span className="font-quant text-4xl font-bold text-[var(--text-primary)]">
                {dict.pricing.freePrice}
              </span>
              <span className="text-xs text-[var(--text-secondary)]">{dict.pricing.freePeriod}</span>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
              {dict.pricing.freeDesc}
            </p>

            <ul className="mt-6 space-y-2.5 text-xs text-[var(--text-primary)]">
              {[
                '2–3 daily unlocked High Confidence picks',
                '100% unrestricted Public Verified 1-Unit Ledger',
                'Free De-Vig & 5-Outcome Asian Quarter-Line Calculators',
                'SHA-256 pre-kickoff cryptographic seal verifier',
              ].map((feat) => (
                <li key={feat} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--quant-positive)]" />
                  <span>{feat}</span>
                </li>
              ))}
            </ul>
          </div>

          <Link
            href={`/${locale}/picks`}
            className="mt-8 block w-full rounded-full border border-[var(--border-strong)] bg-[var(--bg-subtle)] py-2.5 text-center text-xs font-semibold text-[var(--text-primary)] transition-colors hover:bg-[var(--bg-canvas)]"
          >
            {dict.pricing.freeCta}
          </Link>
        </article>

        {/* Plan 2: 30-Day Pro Pass (Hero / Most Popular — Non-Recurring) */}
        <article className="bento-card relative flex flex-col justify-between border-2 border-[var(--accent-terracotta)] p-6">
          <span className="absolute -top-3 right-6 rounded-full bg-[var(--accent-terracotta)] px-3 py-0.5 font-quant text-[10px] font-semibold uppercase tracking-wider text-white">
            {dict.pricing.popularBadge}
          </span>

          <div>
            <p className="font-quant text-xs font-semibold uppercase tracking-wider text-[var(--accent-terracotta)]">
              {dict.pricing.proName}
            </p>
            <div className="mt-4 flex items-baseline gap-2">
              <span className="font-quant text-4xl font-bold text-[var(--text-primary)]">{proPrice}</span>
              <span className="text-xs text-[var(--text-secondary)]">{proPeriod}</span>
            </div>
            {annual && (
              <p className="font-quant mt-1 text-[11px] text-[var(--quant-positive)]">
                Annual total: {pricing.proPassAnnualTotalDisplay} (30% savings)
              </p>
            )}
            <p className="font-quant mt-1.5 text-[11px] font-medium text-[var(--accent-terracotta)]">
              {dict.pricing.noAutoRenew}
            </p>
            <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
              {dict.pricing.proDesc}
            </p>

            <ul className="mt-6 space-y-2.5 text-xs text-[var(--text-primary)]">
              {[
                'Full 10-league 7-day prematch +EV slate',
                'ML, quarter-line AH (-0.25/-0.75) & Asian Totals (0.75–4.25)',
                'Pinnacle sharp fair odds vs. 5 non-clone soft bookmakers',
                'Odds Format switcher (Decimal · HK · Indo · Malay · US)',
                'Full Match & 5-Outcome Settlement Audit Drawer',
              ].map((feat) => (
                <li key={feat} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--accent-terracotta)]" />
                  <span>{feat}</span>
                </li>
              ))}
            </ul>
          </div>

          <button
            type="button"
            disabled={loadingPlan !== null}
            onClick={() => handleCheckout(annual ? 'pro_pass_annual' : 'pro_pass_30d')}
            className="mt-8 w-full rounded-full bg-[var(--accent-terracotta)] py-2.5 text-center text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)] disabled:opacity-60"
          >
            {loadingPlan === 'pro_pass_30d' || loadingPlan === 'pro_pass_annual'
              ? 'Preparing session...'
              : `${dict.pricing.proCta} — ${proPrice}`}
          </button>
        </article>

        {/* Plan 3: Quant Pro */}
        <article className="bento-card flex flex-col justify-between p-6">
          <div>
            <p className="font-quant text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              {dict.pricing.quantName}
            </p>
            <div className="mt-4 flex items-baseline gap-2">
              <span className="font-quant text-4xl font-bold text-[var(--text-primary)]">
                {pricing.quantProLocalDisplay}
              </span>
              <span className="text-xs text-[var(--text-secondary)]">{dict.pricing.quantPeriod}</span>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
              {dict.pricing.quantDesc}
            </p>

            <ul className="mt-6 space-y-2.5 text-xs text-[var(--text-primary)]">
              {[
                'Everything in 30-Day Pro Pass',
                'Instant T-60m Starting-XI Lineup Shock alerts (Telegram/Email)',
                'Custom Sharp-vs-Soft EV threshold & league filters',
                'Full 1-Unit CSV ledger export + CLV telemetry',
                'Priority API access waitlist for quantitative syndicates',
              ].map((feat) => (
                <li key={feat} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--quant-positive)]" />
                  <span>{feat}</span>
                </li>
              ))}
            </ul>
          </div>

          <button
            type="button"
            disabled={loadingPlan !== null}
            onClick={() => handleCheckout('quant_pro')}
            className="mt-8 w-full rounded-full border border-[var(--text-primary)] bg-[var(--text-primary)] py-2.5 text-center text-xs font-semibold text-[var(--bg-surface)] transition-opacity hover:opacity-90 disabled:opacity-60"
          >
            {loadingPlan === 'quant_pro'
              ? 'Preparing session...'
              : `${dict.pricing.quantCta} — ${pricing.quantProLocalDisplay}`}
          </button>
        </article>
      </div>

      {checkoutFeedback && (
        <div className="bento-subtle flex items-center gap-2.5 px-4 py-3 font-quant text-xs text-[var(--text-primary)]">
          <ShieldCheck className="h-4 w-4 shrink-0 text-[var(--quant-positive)]" />
          <span>{checkoutFeedback}</span>
        </div>
      )}

      {/* Regional Payment Methods + BIN Anti-Arbitrage Note */}
      <div className="bento-card flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <CreditCard className="h-4 w-4 text-[var(--accent-terracotta)]" />
          <span className="text-xs font-semibold text-[var(--text-primary)]">
            {dict.pricing.paymentsTitle}:
          </span>
          {pricing.paymentMethods.map((pm) => (
            <span
              key={pm}
              className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-0.5 font-quant text-[11px] text-[var(--text-secondary)]"
            >
              {pm}
            </span>
          ))}
        </div>
        <p className="font-quant text-[11px] text-[var(--text-tertiary)]">{dict.pricing.checkoutNotice}</p>
      </div>

      {/* Optional Transparent Market Comparison Table (shown on dedicated /pricing page) */}
      {showComparison && (
        <div className="bento-card overflow-x-auto p-6">
          <h3 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {dict.pricing.compareTitle}
          </h3>
          <table className="mt-4 w-full min-w-[640px] text-left text-xs">
            <thead className="border-b border-[var(--border-hairline)] font-quant text-[11px] uppercase text-[var(--text-secondary)]">
              <tr>
                <th className="py-2.5">Platform</th>
                <th className="py-2.5">Monthly Cost</th>
                <th className="py-2.5">PPP Regional Pricing</th>
                <th className="py-2.5">SHA-256 Public 1U Ledger</th>
                <th className="py-2.5">Asian Quarter Totals (0.75–4.25)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-hairline)]">
              <tr className="bg-[var(--accent-terracotta-soft)]">
                <td className="py-3 font-bold text-[var(--accent-terracotta)]">SALMO Pro Pass</td>
                <td className="py-3 font-quant font-semibold text-[var(--text-primary)]">
                  {pricing.proPassLocalDisplay} (No Auto-Renew)
                </td>
                <td className="py-3 font-quant text-[var(--quant-positive)]">4-Tier PPP (0.30x–1.00x)</td>
                <td className="py-3 font-quant text-[var(--quant-positive)]">100% Free & Immutable</td>
                <td className="py-3 font-quant text-[var(--quant-positive)]">Full 5-Outcome Split EV</td>
              </tr>
              <tr>
                <td className="py-3 font-medium text-[var(--text-primary)]">ExPrysm</td>
                <td className="py-3 font-quant text-[var(--text-secondary)]">$79 – $99 / mo</td>
                <td className="py-3 text-[var(--text-secondary)]">USD Only</td>
                <td className="py-3 text-[var(--text-secondary)]">Dashboard summary</td>
                <td className="py-3 text-[var(--text-secondary)]">Standard 2.5 focus</td>
              </tr>
              <tr>
                <td className="py-3 font-medium text-[var(--text-primary)]">OddsJam</td>
                <td className="py-3 font-quant text-[var(--text-secondary)]">$199 – $499 / mo</td>
                <td className="py-3 text-[var(--text-secondary)]">USD Only</td>
                <td className="py-3 text-[var(--text-secondary)]">User-tracked only</td>
                <td className="py-3 text-[var(--text-secondary)]">US sportsbook focus</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}

      <PppEarlyAccessModal
        open={earlyAccessModal !== null}
        onClose={() => setEarlyAccessModal(null)}
        locale={locale}
        dict={dict}
        planLabel={earlyAccessModal?.planLabel ?? dict.pricing.proName}
        lockedPriceDisplay={earlyAccessModal?.priceDisplay ?? pricing.proPassLocalDisplay}
        countryName={pricing.countryName}
        pppTier={pricing.tier}
        intent={earlyAccessModal?.intent ?? 'pro_early_access'}
        sourcePath={`/${locale}/pricing`}
      />
    </section>
  );
}
