import type { Metadata } from 'next';
import Link from 'next/link';
import { Mail, ShieldAlert, ShieldCheck } from 'lucide-react';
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
    pathSuffix: '/acceptable-use',
    title: `${dict.phase13a.aupTitle} — SALMO`,
    description: dict.phase13a.aupSubtitle,
  });
}

export default async function LocalizedAcceptableUsePage({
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
    { name: t.aupTitle, url: `${SITE_ORIGIN}/${locale}/acceptable-use` },
  ]);

  const webPageJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: t.aupTitle,
    description: t.aupSubtitle,
    url: `${SITE_ORIGIN}/${locale}/acceptable-use`,
  };

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <JsonLd data={breadcrumbs} />
      <JsonLd data={webPageJsonLd} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <ShieldAlert className="h-3.5 w-3.5" aria-hidden="true" />
          {t.aupEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.aupTitle}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.aupSubtitle}
        </p>
        <p className="mt-2 font-quant text-[11px] text-[var(--text-tertiary)]">
          Effective Date: January 2027 · Entity: SALMO (salmo.dev)
        </p>
      </header>

      <div className="space-y-5">
        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {t.aupPermittedTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {t.aupPermittedBody}
          </p>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-[var(--text-secondary)]">
            <li>Quantitative football probability research and Brier calibration benchmarking.</li>
            <li>Read-only AI agent and MCP analytical integration against published endpoints.</li>
            <li>Client-side educational calculator analysis and personal ledger inspection.</li>
          </ul>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {t.aupProhibitedTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {t.aupProhibitedBody}
          </p>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-[var(--text-secondary)]">
            <li>Wager or bet execution, brokering, order routing, or holding user funds.</li>
            <li>Facilitation of illegal gambling or operation as a sportsbook or betting exchange.</li>
            <li>Contests, sweepstakes, fantasy pools, or monetary/material prize competitions.</li>
            <li>Unauthorized automated scraping beyond published rate limits (60 req/min/IP).</li>
            <li>Commercial resale or redistribution of raw third-party bookmaker feeds.</li>
            <li>Representing SALMO analytics as guaranteed profit or financial/investment advice.</li>
          </ul>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {t.aupJurisdictionTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {t.aupJurisdictionBody}
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {t.aupEnforcementTitle}
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            {t.aupEnforcementBody}
          </p>
          <a
            href="mailto:admin@salmo.dev"
            className="mt-4 inline-flex items-center gap-2 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            <Mail className="h-3.5 w-3.5" aria-hidden="true" />
            admin@salmo.dev
          </a>
        </section>
      </div>

      <nav
        aria-label="Related legal documents"
        className="bento-subtle flex flex-wrap items-center justify-between gap-4 p-5"
      >
        <span className="inline-flex items-center gap-2 font-quant text-xs font-semibold text-[var(--quant-positive)]">
          <ShieldCheck className="h-4 w-4" aria-hidden="true" />
          18+ · Analytics Only · Zero Betting Execution
        </span>
        <div className="flex flex-wrap gap-4 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
          <Link href={`/${locale}/terms`} className="hover:underline">
            {t.footerTerms} →
          </Link>
          <Link href={`/${locale}/privacy`} className="hover:underline">
            {t.footerPrivacy} →
          </Link>
          <Link href={`/${locale}/disclaimer`} className="hover:underline">
            {dict.nav.disclaimer} →
          </Link>
          <Link href={`/${locale}/status`} className="hover:underline">
            {t.footerStatus} →
          </Link>
        </div>
      </nav>
    </div>
  );
}
