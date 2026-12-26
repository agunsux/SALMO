import type { Metadata } from 'next';
import Link from 'next/link';
import { getB2BCopy } from '@/i18n/b2b';
import { headers } from 'next/headers';
import { MONETIZATION_ENABLED } from '@/config/entitlements';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { detectCountryFromHeaders, getPppPricing } from '@/lib/pricing/pppEngine';
import {
  buildFaqJsonLd,
  buildLocalizedMetadata,
  buildSoftwareAppJsonLd,
} from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { PricingSection } from '@/components/editorial/PricingSection';
import { EditorialFaqSection } from '@/components/editorial/EditorialFaqSection';

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  return buildLocalizedMetadata({
    locale,
    pathSuffix: '/pricing',
    title: MONETIZATION_ENABLED ? `${dict.nav.pricing} — SALMO` : 'Pro Plans Coming Soon — SALMO',
    description: MONETIZATION_ENABLED
      ? dict.pricing.subtitle
      : 'Pro Plans Coming Soon — 100% Free for Registered Members during Public Beta. Independent 18+ football analytics.',
  });
}

export default async function LocalizedPricingPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const hdrs = await headers();
  const countryCode = detectCountryFromHeaders((n) => hdrs.get(n), locale);
  const ppp = getPppPricing(countryCode);
  const hybrid = getB2BCopy(locale);

  return (
    <div className="space-y-16">
      {MONETIZATION_ENABLED && <JsonLd data={buildSoftwareAppJsonLd(ppp, locale)} />}
      <JsonLd data={buildFaqJsonLd(dict)} />

      <header className="space-y-2">
        <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
          {dict.phase11d.pricingEyebrow}
        </p>
        <h1 className="font-display text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {dict.phase11d.pricingTitle}
        </h1>
      </header>

      <section
        data-testid="pricing-track-institutional"
        className="rounded-2xl border-2 border-[var(--accent-terracotta)] bg-[#1C1E21] p-6 text-[#ecfff3] space-y-4 sm:p-8"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="rounded-full bg-[var(--accent-terracotta)] px-3 py-1 font-quant text-[10px] font-bold uppercase tracking-wider text-white">
            {dict.phase11d.pricingTrack1Badge}
          </span>
          <span className="font-quant text-xs text-[#a8d9c1]">
            <span translate="no" className="notranslate">$150–$300 USD</span> / {new Intl.DisplayNames(locale, { type: 'dateTimeField' }).of('month')}
          </span>
        </div>
        <h2 className="font-display text-2xl font-extrabold text-[#ecfff3]">
          {dict.phase11d.pricingTrack1Title}
        </h2>
        <p className="text-sm text-[#c4ddd2]">{hybrid.b2bTrack} · {hybrid.allocation}</p>
        <div className="flex flex-wrap items-center gap-3 pt-1">
          <Link
            className="inline-flex min-h-[42px] items-center rounded-full bg-[var(--accent-terracotta)] px-5 py-2 text-xs font-bold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            href={`/${locale}/b2b`}
          >
            {hybrid.inspect} →
          </Link>
          <Link
            className="inline-flex min-h-[42px] items-center rounded-full border border-[#3F434A] bg-[#24272B] px-4 py-2 font-quant text-xs font-semibold text-[#ecfff3] hover:border-[#a8d9c1]"
            href={`/${locale}/ledger`}
          >
            {dict.phase11d.ctaPrimaryProof}
          </Link>
        </div>
      </section>

      <section data-testid="pricing-track-public" className="space-y-4">
        <div className="space-y-1.5">
          <span className="inline-block rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 py-0.5 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--text-secondary)]">
            {dict.phase11d.pricingTrack2Badge}
          </span>
          <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">{dict.phase11d.pricingTrack2Title}</h2>
          <p className="text-sm text-[var(--text-secondary)]">{hybrid.retail} · {hybrid.retailTerms}</p>
          <p className="text-xs text-[var(--text-tertiary)]">{dict.phase11d.pricingTrack2Note}</p>
        </div>
        <PricingSection locale={locale} dict={dict} showComparison={MONETIZATION_ENABLED} />
      </section>
      <EditorialFaqSection dict={dict} />
    </div>
  );
}
