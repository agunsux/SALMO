import { UnlockCard } from '@/components/editorial/MemberAccess';
import type { Metadata } from 'next';
import { headers } from 'next/headers';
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
    title: `${dict.nav.pricing} — SALMO`,
    description: dict.pricing.subtitle,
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
      <JsonLd data={buildSoftwareAppJsonLd(ppp, locale)} />
      <JsonLd data={buildFaqJsonLd(dict)} />

      <aside className="bento-card space-y-4 p-5"><h2 className="font-display text-xl font-bold">{dict.member.beta}</h2><UnlockCard locale={locale} dict={dict} /></aside>
      <PricingSection locale={locale} dict={dict} showComparison />
      <EditorialFaqSection dict={dict} />
    </div>
  );
}
