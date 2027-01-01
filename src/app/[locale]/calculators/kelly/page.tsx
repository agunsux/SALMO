import type { Metadata } from 'next';
import Link from 'next/link';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { KellyCalculatorClient } from '@/components/calculators/KellyCalculatorClient';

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
    pathSuffix: '/calculators/kelly',
    title: `${dict.phase13a.kellyCalcTitle} — SALMO`,
    description: dict.phase13a.kellyCalcDesc,
  });
}

export default async function LocalizedKellyCalculatorPage({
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
    { name: t.kellyCalcTitle, url: `${SITE_ORIGIN}/${locale}/calculators/kelly` },
  ]);

  const webAppJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebApplication',
    name: t.kellyCalcTitle,
    description: t.kellyCalcDesc,
    url: `${SITE_ORIGIN}/${locale}/calculators/kelly`,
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
          {t.kellyCalcTitle}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.kellyCalcDesc}
        </p>
      </header>

      <KellyCalculatorClient />

      <section className="bento-subtle space-y-2 p-5 text-xs leading-relaxed text-[var(--text-secondary)]">
        <h2 className="font-display text-sm font-bold text-[var(--text-primary)]">
          Quarter-Line Settlement Identity
        </h2>
        <p>
          For split Asian Handicap lines (such as -0.25 or -0.75), binary Kelly formulas fail because
          half-win (<code className="font-quant">+0.5·(O-1)</code>), push (<code className="font-quant">0</code>), and
          half-loss (<code className="font-quant">-0.5</code>) alter log-utility curvature. Defining effective win weight{' '}
          <code className="font-quant">W = p_FW + 0.5·p_HW</code>, loss weight{' '}
          <code className="font-quant">L = p_FL + 0.5·p_HL</code>, and active stake ratio{' '}
          <code className="font-quant">R = W + L</code> preserves the exact identity{' '}
          <code className="font-quant">W·(O-1) - L = R·(O / O_fair - 1)</code>.
        </p>
        <p className="font-quant text-[11px] text-[var(--text-tertiary)]">
          18+ Educational &amp; Analytical Use Only · Zero sportsbook links or wagering advice.
        </p>
      </section>

      <nav className="flex flex-wrap gap-x-5 gap-y-2 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
        <Link href={`/${locale}/calculators/clv`} className="hover:underline">{t.clvCalcTitle} →</Link>
        <Link href={`/${locale}/calculators/no-vig`} className="hover:underline">{t.noVigCalcTitle} →</Link>
        <Link href={`/${locale}/tools`} className="hover:underline">Quant Tools →</Link>
      </nav>
    </div>
  );
}
