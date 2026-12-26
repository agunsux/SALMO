import { AdSlot } from '@/components/editorial/AdSlot';
import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft, ArrowRight, Calculator, HelpCircle, ShieldCheck } from 'lucide-react';
import { APP_LOCALES, getDictionary, LOCALE_META, normalizeLocale } from '@/i18n/locales';
import { getBlogSections, getLaunchBlogPost, LAUNCH_BLOG_POSTS } from '@/lib/content/blogPosts';
import {
  buildBreadcrumbJsonLd,
  buildCompareArticleJsonLd,
  buildLocalizedMetadata,
  SITE_ORIGIN,
} from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { LeadCaptureCard } from '@/components/editorial/LeadCaptureCard';

export function generateStaticParams() {
  return APP_LOCALES.flatMap((locale) =>
    LAUNCH_BLOG_POSTS.map((post) => ({ locale, slug: post.slug }))
  );
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string; slug: string }>;
}): Promise<Metadata> {
  const { locale: rawLocale, slug } = await params;
  const locale = normalizeLocale(rawLocale);
  const post = getLaunchBlogPost(slug);
  if (!post) {
    return {
      title: 'Article Not Found — SALMO',
      description: 'Plain-English quantitative football intelligence articles.',
      robots: { index: false, follow: false },
    };
  }
  const meta = post.meta[locale] ?? post.meta.en;
  const metadata = buildLocalizedMetadata({
    locale,
    pathSuffix: `/blog/${post.slug}`,
    title: meta.seoTitle ?? `${meta.title} — SALMO`,
    description: meta.description ?? meta.excerpt,
  });
  if (meta.seoTitle) {
    metadata.title = { absolute: meta.seoTitle };
    metadata.openGraph = { ...metadata.openGraph, type: 'article', publishedTime: post.publishDate };
  }
  return metadata;
}

export default async function LocalizedBlogArticlePage({
  params,
}: {
  params: Promise<{ locale: string; slug: string }>;
}) {
  const { locale: rawLocale, slug } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const post = getLaunchBlogPost(slug);

  if (!post) {
    notFound();
  }

  const meta = post.meta[locale] ?? post.meta.en;
  const sections = getBlogSections(post, locale);

  const articleJsonLd = buildCompareArticleJsonLd({
    locale,
    pathSuffix: `/blog/${post.slug}`,
    headline: meta.title,
    description: meta.excerpt,
    dateModified: post.publishDate,
  });
  const breadcrumbsJsonLd = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: dict.nav.blog, url: `${SITE_ORIGIN}/${locale}/blog` },
    { name: meta.title, url: `${SITE_ORIGIN}/${locale}/blog/${post.slug}` },
  ]);

  return (
    <article className="mx-auto max-w-[68ch] space-y-10">
      <JsonLd data={meta.faq ? { ...articleJsonLd, '@type': 'BlogPosting', datePublished: post.publishDate } : articleJsonLd} />
      <JsonLd data={breadcrumbsJsonLd} />
      {meta.faq && <JsonLd data={{
        '@context': 'https://schema.org',
        '@type': 'FAQPage',
        inLanguage: LOCALE_META[locale].hreflang,
        mainEntity: meta.faq.items.map(({ question, answer }) => ({
          '@type': 'Question', name: question,
          acceptedAnswer: { '@type': 'Answer', text: answer },
        })),
      }} />}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href={`/${locale}/blog`}
          className="inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--text-secondary)] hover:text-[var(--accent-terracotta)]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          {dict.blogPage.backToBlog}
        </Link>
        <span className="font-quant text-[11px] text-[var(--text-tertiary)]">
          {post.category} · {dict.blogPage.publishedLabel} {post.publishDate} · {meta.readTime}
        </span>
      </div>

      <header className="border-b border-[var(--border-hairline)] pb-7">
        <h1 className="font-display text-3xl font-extrabold leading-[1.14] tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {meta.title}
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[var(--text-secondary)]">
          {meta.excerpt}
        </p>
      </header>

      <div className="space-y-9">
        {sections.map((section) => (
          <section key={section.heading} className="space-y-4">
            <h2 className="font-display text-xl font-bold tracking-tight text-[var(--text-primary)]">
              {section.heading}
            </h2>
            {section.paragraphs.map((p) => (
              <p key={p} className="text-[15px] leading-[1.78] text-[var(--text-secondary)]">
                {p}
              </p>
            ))}

            {section.table && (
              <div className="bento-card overflow-x-auto p-5">
                <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                  {section.table.caption}
                </p>
                <table className="mt-3 w-full min-w-[520px] text-left font-quant text-xs">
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
                              idx === 0
                                ? 'font-semibold text-[var(--text-primary)]'
                                : idx === row.length - 1
                                ? 'font-semibold text-[var(--accent-terracotta)]'
                                : 'text-[var(--text-secondary)]'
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

            {section.codeBlock && (
              <div className="rounded-xl border border-[#303339] bg-[#1C1E21] p-4 sm:p-5">
                <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[#a8d9c1]">
                  {section.codeBlock.label}
                </p>
                <pre
                  translate="no"
                  className="notranslate mt-3 overflow-x-auto rounded-lg bg-[#141517] p-4 font-quant text-xs leading-relaxed text-[#d0f0dc]"
                >
                  <code translate="no" className="notranslate">
                    {section.codeBlock.code}
                  </code>
                </pre>
              </div>
            )}

            {section.callout && (
              <div className="rounded-xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] p-5">
                <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--accent-terracotta)]">
                  {section.callout.title}
                </p>
                <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-primary)]">
                  {section.callout.body}
                </p>
              </div>
            )}
          </section>
        ))}
      </div>

      {meta.sources && (
        <section className="space-y-2">
          <h2 className="font-display text-xl font-bold">{meta.sources.heading}</h2>
          <ul className="list-disc space-y-1 pl-5">
            {meta.sources.items.map(({ href, label }) => <li key={href}><a className="underline" href={href}>{label}</a></li>)}
          </ul>
        </section>
      )}
      {meta.faq && (
        <section className="space-y-4">
          <h2 className="font-display text-xl font-bold">{meta.faq.heading}</h2>
          {meta.faq.items.map(({ question, answer }) => (
            <div key={question}>
              <h3 className="font-semibold">{question}</h3>
              <p className="mt-1 text-[var(--text-secondary)]">{answer}</p>
            </div>
          ))}
        </section>
      )}
      {meta.links && (
        <ul className="flex flex-wrap gap-4" aria-label={dict.blogPage.nextStepsTitle}>
          {meta.links.map(({ href, label }) => <li key={href}><Link className="underline" href={`/${locale}${href}`}>{label}</Link></li>)}
        </ul>
      )}
      {meta.disclaimer && <p className="text-sm text-[var(--text-secondary)]">{meta.disclaimer}</p>}

      {/* Calm Cross-Links to Glossary, Tools, Guides & Live Picks */}
      <section className="bento-subtle space-y-3 p-5">
        <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-tertiary)]">
          {dict.blogPage.nextStepsTitle}
        </p>
        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            href={`/${locale}/picks`}
            className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-terracotta)] px-4 py-2 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
          >
            {dict.homeAiry.primaryCta}
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            href={`/${locale}/glossary`}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            <HelpCircle className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            {dict.nav.glossary}
          </Link>
          <Link
            href={`/${locale}/tools`}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            <Calculator className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            {dict.nav.tools}
          </Link>
          <Link
            href={`/${locale}/ledger`}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--quant-positive)]" />
            {dict.nav.ledger}
          </Link>
        </div>
      </section>

      <LeadCaptureCard
        locale={locale}
        dict={dict}
        sourcePath={`/${locale}/blog/${post.slug}`}
        intent="weekly_digest"
        compact
      />
      <AdSlot slotId={process.env.NEXT_PUBLIC_ADSENSE_HORIZONTAL_SLOT} format="horizontal" />
    </article>
  );
}
