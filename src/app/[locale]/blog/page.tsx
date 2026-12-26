import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, BookOpen, Calendar, HelpCircle, ShieldCheck } from 'lucide-react';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { LAUNCH_BLOG_POSTS } from '@/lib/content/blogPosts';
import { QUANT_GUIDES } from '@/lib/guides/quantGuides';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { LeadCaptureCard } from '@/components/editorial/LeadCaptureCard';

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
    pathSuffix: '/blog',
    title: `${dict.blogPage.title} — SALMO`,
    description: dict.blogPage.subtitle,
  });
}

export default async function LocalizedBlogIndexPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: dict.nav.blog, url: `${SITE_ORIGIN}/${locale}/blog` },
  ]);

  return (
    <div className="space-y-12">
      <JsonLd data={breadcrumbs} />

      <header className="max-w-3xl border-b border-[var(--border-hairline)] pb-7">
        <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
          {dict.blogPage.eyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {dict.blogPage.title}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          {dict.blogPage.subtitle}
        </p>

        {/* Clean Seamless Tab Strip between Launch Blog and Technical Guides */}
        <div className="mt-6 inline-flex flex-wrap gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-1 font-quant text-xs">
          <Link
            href={`/${locale}/blog`}
            className="rounded-full bg-[var(--bg-surface)] px-4 py-1.5 font-semibold text-[var(--text-primary)] shadow-sm"
          >
            {dict.blogPage.tabBlog} ({LAUNCH_BLOG_POSTS.length})
          </Link>
          <Link
            href={`/${locale}/guides`}
            className="rounded-full px-4 py-1.5 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
          >
            {dict.blogPage.tabGuides} ({QUANT_GUIDES.length})
          </Link>
        </div>
      </header>

      {/* Launch & Research Articles (newest first by publishDate) */}
      <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
        {[...LAUNCH_BLOG_POSTS]
          .sort((a, b) => b.publishDate.localeCompare(a.publishDate))
          .map((post) => {
          const meta = post.meta[locale] ?? post.meta.en;
          return (
            <article key={post.slug} className="bento-card flex flex-col justify-between p-6">
              <div>
                <div className="flex items-center justify-between gap-2 font-quant text-[10px]">
                  <span className="font-semibold uppercase tracking-wider text-[var(--accent-terracotta)]">
                    {post.category}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[var(--text-tertiary)]">
                    <Calendar className="h-3 w-3" />
                    {post.publishDate}
                  </span>
                </div>
                <h2 className="font-display mt-3.5 text-lg font-bold leading-snug text-[var(--text-primary)]">
                  <Link href={`/${locale}/blog/${post.slug}`} className="hover:text-[var(--accent-terracotta)]">
                    {meta.title}
                  </Link>
                </h2>
                <p className="mt-2.5 text-xs leading-relaxed text-[var(--text-secondary)]">
                  {meta.excerpt}
                </p>
              </div>

              <div className="mt-6 flex items-center justify-between border-t border-[var(--border-hairline)] pt-4">
                <span className="font-quant text-[10px] text-[var(--text-tertiary)]">{meta.readTime}</span>
                <Link
                  href={`/${locale}/blog/${post.slug}`}
                  className="inline-flex items-center gap-1 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
                >
                  {dict.blogPage.readArticle}
                </Link>
              </div>
            </article>
          );
        })}
      </div>

      {/* Quick Cross-Links to Glossary, Guides & Picks */}
      <section className="bento-subtle flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href={`/${locale}/glossary`}
            className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            <HelpCircle className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            {dict.homeAiry.openGlossaryCta}
          </Link>
          <Link
            href={`/${locale}/guides`}
            className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            <BookOpen className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            {dict.blogPage.tabGuides}
          </Link>
          <Link
            href={`/${locale}/picks`}
            className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-4 py-2 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
          >
            {dict.homeAiry.primaryCta}
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
        <span className="inline-flex items-center gap-1.5 font-quant text-[10px] text-[var(--text-tertiary)]">
          <ShieldCheck className="h-3.5 w-3.5 text-[var(--quant-positive)]" />
          18+ · Independent Analytics Only
        </span>
      </section>

      <LeadCaptureCard locale={locale} dict={dict} sourcePath={`/${locale}/blog`} intent="weekly_digest" compact />
    </div>
  );
}
