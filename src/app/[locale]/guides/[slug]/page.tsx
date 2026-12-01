import { AdSlot } from '@/components/editorial/AdSlot';
import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft, ArrowRight, Calculator, ShieldCheck } from 'lucide-react';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { getGuideFaqs, getGuideSections, getQuantGuide, QUANT_GUIDES } from '@/lib/guides/quantGuides';
import {
  buildBreadcrumbJsonLd,
  buildCompareArticleJsonLd,
  buildCompareFaqJsonLd,
  buildLocalizedMetadata,
  SITE_ORIGIN,
} from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { LeadCaptureCard } from '@/components/editorial/LeadCaptureCard';

export function generateStaticParams() {
  return APP_LOCALES.flatMap((locale) =>
    QUANT_GUIDES.map((guide) => ({ locale, slug: guide.slug }))
  );
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string; slug: string }>;
}): Promise<Metadata> {
  const { locale: rawLocale, slug } = await params;
  const locale = normalizeLocale(rawLocale);
  const guide = getQuantGuide(slug);
  if (!guide) {
    return buildLocalizedMetadata({
      locale,
      pathSuffix: '/guides',
      title: 'Quantitative Guides — SALMO',
      description: 'Quantitative football efficiency methodology guides.',
    });
  }
  const meta = guide.meta[locale] ?? guide.meta.en;
  return buildLocalizedMetadata({
    locale,
    pathSuffix: `/guides/${guide.slug}`,
    title: `${meta.title} — SALMO`,
    description: meta.summary,
  });
}

export default async function LocalizedGuideDetailPage({
  params,
}: {
  params: Promise<{ locale: string; slug: string }>;
}) {
  const { locale: rawLocale, slug } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const guide = getQuantGuide(slug);

  if (!guide) {
    notFound();
  }

  const meta = guide.meta[locale] ?? guide.meta.en;
  const sections = getGuideSections(guide, locale);
  const faqs = getGuideFaqs(guide, locale);

  const articleJsonLd = buildCompareArticleJsonLd({
    locale,
    pathSuffix: `/guides/${guide.slug}`,
    headline: meta.title,
    description: meta.summary,
    dateModified: guide.dateModified,
  });
  const faqJsonLd = buildCompareFaqJsonLd(faqs);
  const breadcrumbsJsonLd = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: dict.nav.guides, url: `${SITE_ORIGIN}/${locale}/guides` },
    { name: meta.title, url: `${SITE_ORIGIN}/${locale}/guides/${guide.slug}` },
  ]);

  return (
    <article className="mx-auto max-w-4xl space-y-8">
      <JsonLd data={articleJsonLd} />
      <JsonLd data={faqJsonLd} />
      <JsonLd data={breadcrumbsJsonLd} />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href={`/${locale}/guides`}
          className="inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--text-secondary)] hover:text-[var(--accent-terracotta)]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          {dict.guides.backToGuides}
        </Link>
        <span className="font-quant text-[11px] text-[var(--text-tertiary)]">
          {guide.badge} · {meta.readTime}
        </span>
      </div>

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <h1 className="font-display text-3xl font-extrabold leading-tight tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {meta.title}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)] sm:text-base">
          {meta.summary}
        </p>
      </header>

      <div className="space-y-8">
        {sections.map((section) => (
          <section key={section.heading} className="space-y-3">
            <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">
              {section.heading}
            </h2>
            {section.paragraphs.map((para) => (
              <p key={para.slice(0, 32)} className="text-sm leading-relaxed text-[var(--text-secondary)]">
                {para}
              </p>
            ))}
            {section.formula && (
              <div className="rounded-xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-4 py-3 font-quant text-xs font-semibold text-[var(--text-primary)]">
                {section.formula}
              </div>
            )}
            {section.table && (
              <div className="bento-card overflow-x-auto p-4">
                <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                  {section.table.caption}
                </p>
                <table className="mt-3 w-full min-w-[540px] text-left font-quant text-xs">
                  <thead className="border-b border-[var(--border-hairline)] text-[10px] uppercase text-[var(--text-secondary)]">
                    <tr>
                      {section.table.headers.map((h) => (
                        <th key={h} className="py-2 pr-3">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--border-hairline)]">
                    {section.table.rows.map((row) => (
                      <tr key={row.join('|')}>
                        {row.map((cell, idx) => (
                          <td
                            key={`${idx}-${cell}`}
                            className={`py-2.5 pr-3 ${
                              idx === 0 ? 'font-semibold text-[var(--text-primary)]' : 'text-[var(--text-secondary)]'
                            }`}
                          >
                            {cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        ))}
      </div>

      {/* Interactive Tools & Public Ledger CTAs */}
      <div className="bento-subtle flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href={`/${locale}/tools`}
            className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
          >
            <Calculator className="h-3.5 w-3.5" />
            {dict.guides.tryToolsCta}
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            href={`/${locale}/ledger`}
            className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-5 py-2.5 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--semantic-edge)]" />
            {dict.guides.inspectLedgerCta}
          </Link>
        </div>
        <span className="font-quant text-[10px] text-[var(--text-tertiary)]">
          18+ · Quantitative Analytics Only
        </span>
      </div>

      {/* FAQ Section */}
      <section className="space-y-4">
        <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">
          {dict.guides.faqTitle}
        </h2>
        <div className="space-y-3">
          {faqs.map((faq) => (
            <div key={faq.question} className="bento-card p-5">
              <h3 className="font-display text-sm font-bold text-[var(--text-primary)]">
                {faq.question}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
                {faq.answer}
              </p>
            </div>
          ))}
        </div>
      </section>

      <LeadCaptureCard
        locale={locale}
        dict={dict}
        sourcePath={`/${locale}/guides/${guide.slug}`}
        intent="weekly_digest"
        compact
      />
      <AdSlot slotId={process.env.NEXT_PUBLIC_ADSENSE_HORIZONTAL_SLOT} format="horizontal" />
    </article>
  );
}
