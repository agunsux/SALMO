import type { Metadata } from 'next';
import Link from 'next/link';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { NoVigCalculatorClient } from '@/components/calculators/NoVigCalculatorClient';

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
    pathSuffix: '/calculators/no-vig',
    title: `${dict.phase13a.noVigCalcTitle} — SALMO`,
    description: dict.phase13a.noVigCalcDesc,
  });
}

export default async function LocalizedNoVigCalculatorPage({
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
    { name: t.noVigCalcTitle, url: `${SITE_ORIGIN}/${locale}/calculators/no-vig` },
  ]);

  const webAppJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebApplication',
    name: t.noVigCalcTitle,
    description: t.noVigCalcDesc,
    url: `${SITE_ORIGIN}/${locale}/calculators/no-vig`,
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
          {t.noVigCalcTitle}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.noVigCalcDesc}
        </p>
      </header>

      <NoVigCalculatorClient />

      <section className="bento-subtle space-y-2 p-5 text-xs leading-relaxed text-[var(--text-secondary)]">
        <h2 className="font-display text-sm font-bold text-[var(--text-primary)]">
          Choosing Multiplicative, Power, or Shin (z*)
        </h2>
        <p>
          Multiplicative normalization scales raw implied probabilities proportionally, which can
          overstate longshot probabilities under favorite-longshot bias. Power (<code className="font-quant">sum q_i^k = 1</code>)
          and Shin&apos;s insider-trading model (<code className="font-quant">z*</code>) adjust heavier vig on underdogs and
          match SALMO&apos;s production Python de-vigging solver.
        </p>
        <p className="font-quant text-[11px] text-[var(--text-tertiary)]">
          18+ Educational &amp; Analytical Use Only · Zero sportsbook links or wagering advice.
        </p>
      </section>

      <nav className="flex flex-wrap gap-x-5 gap-y-2 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
        <Link href={`/${locale}/calculators/clv`} className="hover:underline">{t.clvCalcTitle} →</Link>
        <Link href={`/${locale}/calculators/kelly`} className="hover:underline">{t.kellyCalcTitle} →</Link>
        <Link href={`/${locale}/tools`} className="hover:underline">Quant Tools →</Link>
      </nav>
    </div>
  );
}
