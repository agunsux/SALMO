import type { Metadata } from 'next';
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

  return (
    <div className="space-y-16">
      {MONETIZATION_ENABLED && <JsonLd data={buildSoftwareAppJsonLd(ppp, locale)} />}
      <JsonLd data={buildFaqJsonLd(dict)} />

      <PricingSection locale={locale} dict={dict} showComparison={MONETIZATION_ENABLED} />
      <EditorialFaqSection dict={dict} />
    </div>
  );
}
