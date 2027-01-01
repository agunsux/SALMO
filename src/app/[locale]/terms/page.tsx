import type { Metadata } from 'next';
import Link from 'next/link';
import { FileText, Mail, Scale, ShieldCheck } from 'lucide-react';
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
    pathSuffix: '/terms',
    title: `${dict.phase13a.termsTitle} — SALMO`,
    description: dict.phase13a.termsSubtitle,
  });
}

export default async function LocalizedTermsPage({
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
    { name: t.termsTitle, url: `${SITE_ORIGIN}/${locale}/terms` },
  ]);

  const webPageJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: t.termsTitle,
    description: t.termsSubtitle,
    url: `${SITE_ORIGIN}/${locale}/terms`,
  };

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <JsonLd data={breadcrumbs} />
      <JsonLd data={webPageJsonLd} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <Scale className="h-3.5 w-3.5" aria-hidden="true" />
          {t.termsEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.termsTitle}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.termsSubtitle}
        </p>
        <p className="mt-2 font-quant text-[11px] text-[var(--text-tertiary)]">
          Last Updated: January 2027 · Entity: SALMO (salmo.dev)
        </p>
      </header>

      <div className="space-y-5">
        <section className="bento-card p-6">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-[var(--text-primary)]">
            <ShieldCheck className="h-4 w-4 text-[var(--quant-positive)]" aria-hidden="true" />
            1. Non-Gambling Statistical Analytics Service
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            SALMO (salmo.dev) is strictly a quantitative sports probability and calibration analytics platform.
            We are not a sportsbook, bookmaker, gambling operator, betting exchange, or wagering broker.
            We never accept, place, route, or settle real-money bets, never hold user betting funds,
            never operate contests or prize competitions, and maintain zero sportsbook affiliate commissions.
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-[var(--text-primary)]">
            <FileText className="h-4 w-4 text-[var(--accent-terracotta)]" aria-hidden="true" />
            2. No Guarantees, Variance &amp; Informational Use Only
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            Historical calibration diagnostics, Brier scores, Closing Line Value (CLV) benchmarks, and
            1.00 U flat-stake forward records do not guarantee future performance. Sports outcomes are
            inherently stochastic and involve drawdowns. Nothing published by SALMO constitutes financial,
            investment, legal, or wagering advice. You must be at least 18 years old (or the legal age
            of majority in your jurisdiction) to use SALMO.
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            3. Pre-Validation Access Posture &amp; No Active Billing
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            During SALMO&apos;s public forward-validation phase (targeting 150–200 settled picks),
            public derived discovery endpoints (<code className="font-quant text-xs">/api/v1/proof</code>,{' '}
            <code className="font-quant text-xs">/api/v1/leagues</code>,{' '}
            <code className="font-quant text-xs">/api/v1/overview</code>, and{' '}
            <code className="font-quant text-xs">POST /api/mcp</code>) operate on a read-only $0/call
            tier subject to a 60 req/min/IP rate limit. The live signals endpoint (
            <code className="font-quant text-xs">/api/v1/signals</code>) remains gate-locked (HTTP 503).
            No recurring billing or automated payment collection is currently active.
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            4. Acceptable Use &amp; Derived Data Licensing
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            Your use of SALMO web pages, calculators, REST APIs, and MCP server is governed by our{' '}
            <Link
              href={`/${locale}/acceptable-use`}
              className="font-semibold text-[var(--accent-terracotta)] hover:underline"
            >
              {t.aupTitle}
            </Link>
            . SALMO publishes derived statistical probabilities and calibration outputs only — never
            raw third-party bookmaker odds feeds for commercial resale or redistribution.
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            5. Contact &amp; Legal Inquiries
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            Direct all terms, licensing, or compliance questions to SALMO at:
          </p>
          <a
            href="mailto:admin@salmo.dev"
            className="mt-3 inline-flex items-center gap-2 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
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
        <span className="font-quant text-xs text-[var(--text-secondary)]">
          {t.footerNotice}
        </span>
        <div className="flex flex-wrap gap-4 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
          <Link href={`/${locale}/acceptable-use`} className="hover:underline">
            {t.footerAcceptableUse} →
          </Link>
          <Link href={`/${locale}/privacy`} className="hover:underline">
            {t.footerPrivacy} →
          </Link>
          <Link href={`/${locale}/disclaimer`} className="hover:underline">
            {dict.nav.disclaimer} →
          </Link>
        </div>
      </nav>
    </div>
  );
}
