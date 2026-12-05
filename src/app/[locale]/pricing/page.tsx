import Link from 'next/link';
import { ShieldCheck } from 'lucide-react';
import { UnlockCard } from '@/components/editorial/MemberAccess';
import { isPublicOpenAccess } from '@/lib/ledger/openAccess';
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
  const openAccess = isPublicOpenAccess();
  const hdrs = await headers();
  const countryCode = detectCountryFromHeaders((n) => hdrs.get(n), locale);
  const ppp = getPppPricing(countryCode);

  return (
    <div className="space-y-16">
      <JsonLd data={buildSoftwareAppJsonLd(ppp, locale)} />
      <JsonLd data={buildFaqJsonLd(dict)} />

      {openAccess ? (
        <aside className="bento-card flex flex-wrap items-center justify-between gap-4 border-[var(--quant-positive-border)] p-5">
          <div className="flex items-start gap-3">
            <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-[var(--quant-positive)]" aria-hidden="true" />
            <div>
              <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
                100% Free Public Access Active
              </h2>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
                All active prematch picks, execution lines, and the SHA-256 public ledger are currently open to everyone with no login required.
              </p>
            </div>
          </div>
          <Link
            href={`/${locale}/picks`}
            className="rounded-full bg-[var(--accent-terracotta)] px-5 py-2 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
          >
            {dict.homeAiry.primaryCta} →
          </Link>
        </aside>
      ) : (
        <aside className="bento-card space-y-4 p-5">
          <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">{dict.member.beta}</h2>
          <UnlockCard locale={locale} dict={dict} />
        </aside>
      )}
      <PricingSection locale={locale} dict={dict} showComparison />
      <EditorialFaqSection dict={dict} />
    </div>
  );
}
