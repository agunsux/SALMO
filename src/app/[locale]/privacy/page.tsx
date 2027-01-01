import type { Metadata } from 'next';
import Link from 'next/link';
import { EyeOff, Globe, Lock, Mail, ShieldCheck } from 'lucide-react';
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
    pathSuffix: '/privacy',
    title: `${dict.phase13a.privacyTitle} — SALMO`,
    description: dict.phase13a.privacySubtitle,
  });
}

export default async function LocalizedPrivacyPage({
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
    { name: t.privacyTitle, url: `${SITE_ORIGIN}/${locale}/privacy` },
  ]);

  const webPageJsonLd = {
    '@context': 'https://schema.org',
    '@type': 'WebPage',
    name: t.privacyTitle,
    description: t.privacySubtitle,
    url: `${SITE_ORIGIN}/${locale}/privacy`,
  };

  return (
    <div className="mx-auto max-w-3xl space-y-8">
      <JsonLd data={breadcrumbs} />
      <JsonLd data={webPageJsonLd} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <Lock className="h-3.5 w-3.5" aria-hidden="true" />
          {t.privacyEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.privacyTitle}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.privacySubtitle}
        </p>
        <p className="mt-2 font-quant text-[11px] text-[var(--text-tertiary)]">
          Last Updated: January 2027 · Entity: SALMO (salmo.dev)
        </p>
      </header>

      <div className="space-y-5">
        <section className="bento-card p-6">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-[var(--text-primary)]">
            <EyeOff className="h-4 w-4 text-[var(--quant-positive)]" aria-hidden="true" />
            1. Data Minimization &amp; Zero Sale of Personal Data
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            SALMO follows strict data minimization. We never sell, rent, or broker personal data,
            browser fingerprints, or usage profiles to bookmakers, sportsbooks, or advertising networks.
            The limited information processed includes:
          </p>
          <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-[var(--text-secondary)]">
            <li>Optional email address when requesting a Magic Link, weekly digest, or B2B inquiry.</li>
            <li>Local browser preferences (color theme, odds format, preferred locale) stored client-side.</li>
            <li>Ephemeral in-memory IP rate-limit counters for public API/MCP abuse prevention (60 req/min/IP).</li>
          </ul>
        </section>

        <section className="bento-card p-6">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-[var(--text-primary)]">
            <Globe className="h-4 w-4 text-[var(--accent-terracotta)]" aria-hidden="true" />
            2. GDPR &amp; ASEAN Privacy Rights
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            In alignment with the EU GDPR and ASEAN data protection standards (including Indonesia UU PDP,
            Thailand PDPA, and Vietnam PDPD), users may request access to, export of, correction of,
            or permanent deletion of any personal account or inquiry email stored by SALMO.
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="flex items-center gap-2 font-display text-lg font-bold text-[var(--text-primary)]">
            <ShieldCheck className="h-4 w-4 text-[var(--quant-positive)]" aria-hidden="true" />
            3. Security Controls &amp; Row-Level Isolation
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            All database tables storing user preferences or inquiries enforce PostgreSQL Row-Level
            Security (RLS) and transport encryption (HTTPS/TLS). Public read-only API discovery
            endpoints serve aggregate statistical outputs only and do not expose personal identifiers.
          </p>
        </section>

        <section className="bento-card p-6">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            4. Privacy Requests &amp; Policy Links
          </h2>
          <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
            To submit a data access or deletion request, email SALMO from the address associated with
            your account or inquiry. See also our{' '}
            <Link
              href={`/${locale}/acceptable-use`}
              className="font-semibold text-[var(--accent-terracotta)] hover:underline"
            >
              {t.aupTitle}
            </Link>
            .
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
          <Link href={`/${locale}/terms`} className="hover:underline">
            {t.footerTerms} →
          </Link>
          <Link href={`/${locale}/disclaimer`} className="hover:underline">
            {dict.nav.disclaimer} →
          </Link>
        </div>
      </nav>
    </div>
  );
}
