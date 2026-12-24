'use client';

import { useState } from 'react';
import Link from 'next/link';
import { AlertCircle, Check, Clock, CreditCard, Globe2, ShieldCheck, Sparkles } from 'lucide-react';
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

  // Zero-payment Public Beta mode: no prices, no payment buttons, no checkout gateway
  if (!MONETIZATION_ENABLED) {
    return (
      <section className="space-y-8" data-pricing-mode="coming-soon">
        <div className="bento-card border-t-2 border-t-[var(--accent-terracotta)] p-6 sm:p-9">
          <div className="inline-flex items-center gap-2 rounded-full border border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] px-3.5 py-1 font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--quant-positive)]">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Public Beta · Zero Payment Active</span>
          </div>

          <h2 className="font-display mt-4 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
            Pro Plans Coming Soon — 100% Free for Registered Members during Public Beta
          </h2>
          <p className="mt-3 max-w-3xl text-sm leading-relaxed text-[var(--text-secondary)]">
            Paid tiers, billing, and payment gateways are intentionally disabled while <span translate="no" className="notranslate">SALMO</span> validates its live forward track record in public. Create a free account with a one-click Magic Link to unlock every active prematch pick — zero credit card, zero subscription, zero hidden paywall.
          </p>

          <div className="mt-7 grid gap-5 md:grid-cols-2">
            {/* Active Free Member Card */}
            <article className="rounded-2xl border border-[var(--quant-positive-border)] bg-[var(--bg-canvas)] p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <p className="font-quant text-xs font-semibold uppercase tracking-wider text-[var(--quant-positive)]">
                    Registered Beta Member
                  </p>
                  <span className="rounded-full bg-[var(--quant-positive-soft)] px-2.5 py-0.5 font-quant text-[10px] font-semibold uppercase text-[var(--quant-positive)]">
                    Active · Free
                  </span>
                </div>
                <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                  Full access to <span translate="no" className="notranslate">SALMO</span>&apos;s quantitative prematch intelligence at zero cost during Public Beta.
                </p>
                <ul className="mt-5 space-y-2.5 text-xs text-[var(--text-primary)]">
                  {[
                    '100% unlocked 7-day prematch +EV slate (Moneyline, quarter-line Asian Handicap, Over/Under 0.75–4.25)',
                    '100% open Verified Public 1-Unit Ledger, KPIs & Equity Curve (no login needed)',
                    'SHA-256 pre-kickoff cryptographic seal verification on every signal',
                    'Free De-Vig, 5-Outcome Asian Quarter-Line Calculators & League Efficiency Hubs',
                  ].map((feat) => (
                    <li key={feat} className="flex items-start gap-2">
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--quant-positive)]" />
                      <span>{feat}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-6 flex flex-wrap gap-2.5">
                <Link
                  href={`/${locale}/login?next=${encodeURIComponent(`/${locale}/picks`)}`}
                  className="inline-flex min-h-[40px] flex-1 items-center justify-center rounded-full bg-[var(--accent-terracotta)] px-5 py-2 text-center text-xs font-bold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
                >
                  Sign up / Log in Free
                </Link>
                <Link
                  href={`/${locale}/ledger`}
                  className="inline-flex min-h-[40px] items-center justify-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
                >
                  {dict.nav.ledger} →
                </Link>
              </div>
            </article>

            {/* Future Pro Plans Card (Coming Soon, No Checkout) */}
            <article className="rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <p className="font-quant text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                    Pro & Quant Tiers
                  </p>
                  <span className="inline-flex items-center gap-1 rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 py-0.5 font-quant text-[10px] font-semibold uppercase text-[var(--text-secondary)]">
                    <Clock className="h-3 w-3 text-[var(--accent-terracotta)]" aria-hidden="true" />
                    Coming Soon
                  </span>
                </div>
                <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                  Future optional plans will launch only after our live forward sample proves sustained positive CLV and yield — with fair regional pricing and zero auto-renew traps.
                </p>
                <ul className="mt-5 space-y-2.5 text-xs text-[var(--text-secondary)]">
                  {[
                    'Instant T-60m Starting-XI Lineup Shock alerts (Telegram & Email)',
                    'Custom Sharp-vs-Soft EV threshold & league alert rules',
                    'Full 1-Unit CSV ledger & CLV telemetry export',
                    'Quantitative API access for independent researchers',
                  ].map((feat) => (
                    <li key={feat} className="flex items-start gap-2">
                      <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--text-tertiary)]" />
                      <span>{feat}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-6 rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] px-4 py-3 text-center font-quant text-[11px] font-medium text-[var(--text-secondary)]">
                Not available for purchase yet · No payment gateway active
              </div>
            </article>
          </div>
        </div>

        {/* 18+ Informational & Analytical Disclaimer */}
        <aside className="rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-5 text-xs text-[var(--text-secondary)]">
          <div className="flex items-start gap-3">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent-terracotta)]" aria-hidden="true" />
            <div className="space-y-1">
              <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                18+ Informational & Quantitative Analytics Disclaimer
              </p>
              <p className="leading-relaxed">
                <span translate="no" className="notranslate">SALMO</span> is an independent sports analytics, statistical modeling, and data visualization platform strictly for informational, educational, and research purposes (18+). <span translate="no" className="notranslate">SALMO</span> is NOT a bookmaker, does not accept or place wagers, does not handle gambling deposits, and holds zero bookmaker affiliation. Historical walk-forward backtests and prior CLV/ROI performance do not guarantee future outcomes.
              </p>
            </div>
          </div>
        </aside>
      </section>
    );
  }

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
          PPP Tier {pricing.tier} · <span translate="no" className="notranslate">{pricing.multiplier.toFixed(2)}</span>x · {pricing.currency}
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
                dict.member.beta,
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
                'Moneyline, quarter-line Asian Handicap (-0.25/-0.75) & Asian Totals (0.75–4.25)',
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
                <th className="py-2.5"><span translate="no" className="notranslate">SHA-256</span> Public 1U Ledger</th>
                <th className="py-2.5">Asian Quarter Totals (0.75–4.25)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-hairline)]">
              <tr className="bg-[var(--accent-terracotta-soft)]">
                <td className="py-3 font-bold text-[var(--accent-terracotta)]"><span translate="no" className="notranslate">SALMO</span> Pro Pass</td>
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
