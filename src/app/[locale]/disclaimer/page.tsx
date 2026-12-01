import type { Metadata } from 'next';
import Link from 'next/link';
import { ExternalLink, FileWarning, ShieldCheck } from 'lucide-react';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';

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
    pathSuffix: '/disclaimer',
    title: `${dict.disclaimerPage.title} — SALMO`,
    description: dict.disclaimerPage.subtitle,
  });
}

const RESPONSIBLE_RESOURCES = [
  { name: 'BeGambleAware (UK / Global)', url: 'https://www.gambleaware.org' },
  { name: 'GamCare Support', url: 'https://www.gamcare.org.uk' },
  { name: 'National Council on Problem Gambling (NCPG)', url: 'https://www.ncpgambling.org' },
];

export default async function LocalizedDisclaimerPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: dict.nav.disclaimer, url: `${SITE_ORIGIN}/${locale}/disclaimer` },
  ]);

  const webPageJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: dict.disclaimerPage.title,
    description: dict.disclaimerPage.subtitle,
    url: `${SITE_ORIGIN}/${locale}/disclaimer`,
  };

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <JsonLd data={breadcrumbs} />
      <JsonLd data={webPageJsonLd} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <FileWarning className="h-3.5 w-3.5" />
          {dict.disclaimerPage.eyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {dict.disclaimerPage.title}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          {dict.disclaimerPage.subtitle}
        </p>
      </header>

      <div className="space-y-5">
        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {dict.disclaimerPage.notGamblingTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.disclaimerPage.notGamblingBody}
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {dict.disclaimerPage.zeroAffiliateTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.disclaimerPage.zeroAffiliateBody}
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {dict.disclaimerPage.analyticsOnlyTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.disclaimerPage.analyticsOnlyBody}
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {dict.disclaimerPage.responsibleTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.disclaimerPage.responsibleBody}
          </p>
          <ul className="mt-4 space-y-2">
            {RESPONSIBLE_RESOURCES.map((res) => (
              <li key={res.url}>
                <a
                  href={res.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
                >
                  {res.name}
                  <ExternalLink className="h-3 w-3" />
                </a>
              </li>
            ))}
          </ul>
        </section>
      </div>

      <div className="bento-subtle flex flex-wrap items-center justify-between gap-4 p-5">
        <span className="inline-flex items-center gap-2 font-quant text-xs font-semibold text-[var(--quant-positive)]">
          <ShieldCheck className="h-4 w-4" />
          100% Independent Data · SHA-256 Verified Ledger
        </span>
        <Link
          href={`/${locale}/ledger`}
          className="font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
        >
          {dict.homeAiry.secondaryCta} →
        </Link>
      </div>
    </div>
  );
}
