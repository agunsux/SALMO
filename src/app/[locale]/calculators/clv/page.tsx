import type { Metadata } from 'next';
import Link from 'next/link';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { ClvCalculatorClient } from '@/components/calculators/ClvCalculatorClient';

export function generateStaticParams() {
  return APP_LOCALES.map((locale) => ({ locale }));
}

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
    pathSuffix: '/calculators/clv',
    title: `${dict.phase13a.clvCalcTitle} — SALMO`,
    description: dict.phase13a.clvCalcDesc,
  });
}

export default async function LocalizedClvCalculatorPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const t = dict.phase13a;

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: t.calculatorsTitle, url: `${SITE_ORIGIN}/${locale}/calculators` },
    { name: t.clvCalcTitle, url: `${SITE_ORIGIN}/${locale}/calculators/clv` },
  ]);

  const webAppJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebApplication',
    name: t.clvCalcTitle,
    description: t.clvCalcDesc,
    url: `${SITE_ORIGIN}/${locale}/calculators/clv`,
    applicationCategory: 'UtilitiesApplication',
    operatingSystem: 'Web',
    isAccessibleForFree: true,
    offers: { '@type': 'Offer', price: '0', priceCurrency: 'USD' },
  };

  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <JsonLd data={breadcrumbs} />
      <JsonLd data={webAppJsonLd} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
          <Link href={`/${locale}/calculators`} className="hover:underline">
            {t.calculatorsEyebrow}
          </Link>
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.clvCalcTitle}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.clvCalcDesc}
        </p>
      </header>

      <ClvCalculatorClient />

      <section className="bento-subtle space-y-2 p-5 text-xs leading-relaxed text-[var(--text-secondary)]">
        <h2 className="font-display text-sm font-bold text-[var(--text-primary)]">
          Why Closing Line Value Matters
        </h2>
        <p>
          Over small sample sizes, match outcomes carry high variance. Measuring taken price against
          an unblended closing sharp benchmark (Pinnacle or Betfair Exchange) isolates pricing
          efficiency before variance. SALMO reports both benchmarks separately (<code className="font-quant">blended: false</code>).
        </p>
        <p className="font-quant text-[11px] text-[var(--text-tertiary)]">
          18+ Educational &amp; Analytical Use Only · Zero sportsbook links or wagering advice.
        </p>
      </section>

      <nav className="flex flex-wrap gap-x-5 gap-y-2 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
        <Link href={`/${locale}/calculators/no-vig`} className="hover:underline">{t.noVigCalcTitle} →</Link>
        <Link href={`/${locale}/calculators/kelly`} className="hover:underline">{t.kellyCalcTitle} →</Link>
        <Link href={`/${locale}/coverage#benchmarks`} className="hover:underline">{t.footerPinnacleBfeClv} →</Link>
      </nav>
    </div>
  );
}
