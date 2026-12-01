import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, BookOpen, ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { LAUNCH_BLOG_POSTS } from '@/lib/content/blogPosts';
import { QUANT_GUIDES } from '@/lib/guides/quantGuides';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { LeadCaptureCard } from '@/components/editorial/LeadCaptureCard';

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
    pathSuffix: '/guides',
    title: `${dict.guides.title} — SALMO`,
    description: dict.guides.subtitle,
  });
}

export default async function LocalizedGuidesIndexPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: dict.nav.guides, url: `${SITE_ORIGIN}/${locale}/guides` },
  ]);

  return (
    <div className="space-y-10">
      <JsonLd data={breadcrumbs} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
          {dict.guides.eyebrow}
        </p>
        <h1 className="font-display mt-2 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {dict.guides.title}
        </h1>
        <p className="mt-2.5 max-w-3xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {dict.guides.subtitle}
        </p>

        <div className="mt-6 inline-flex flex-wrap gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          <Link
            href={`/${locale}/blog`}
            className="rounded-full px-4 py-1.5 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
          >
            {dict.blogPage.tabBlog} ({LAUNCH_BLOG_POSTS.length})
          </Link>
          <Link
            href={`/${locale}/guides`}
            className="rounded-full bg-[var(--bg-surface)] px-4 py-1.5 font-semibold text-[var(--text-primary)] shadow-sm"
          >
            {dict.blogPage.tabGuides} ({QUANT_GUIDES.length})
          </Link>
        </div>
      </header>

      <div className="grid gap-5 md:grid-cols-3">
        {QUANT_GUIDES.map((guide) => {
          const meta = guide.meta[locale] ?? guide.meta.en;
          return (
            <article key={guide.slug} className="bento-card flex flex-col justify-between p-6">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--accent-terracotta)]">
                    {guide.badge}
                  </span>
                  <span className="font-quant text-[10px] text-[var(--text-tertiary)]">
                    {meta.readTime}
                  </span>
                </div>
                <h2 className="font-display mt-3 text-lg font-bold leading-snug text-[var(--text-primary)]">
                  {meta.title}
                </h2>
                <p className="mt-2.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                  {meta.summary}
                </p>
              </div>

              <Link
                href={`/${locale}/guides/${guide.slug}`}
                className="mt-6 inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
              >
                <BookOpen className="h-3.5 w-3.5" />
                {dict.guides.readGuide}
              </Link>
            </article>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Link
          href={`/${locale}/tools`}
          className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
        >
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

      <LeadCaptureCard locale={locale} dict={dict} sourcePath={`/${locale}/guides`} intent="weekly_digest" compact />
    </div>
  );
}
