import { AdSlot } from '@/components/editorial/AdSlot';
import type { Metadata } from 'next';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildGlossaryDefinedTermSetJsonLd } from '@/lib/content/glossary';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { GlossaryClient } from '@/components/editorial/GlossaryClient';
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
    pathSuffix: '/glossary',
    title: `${dict.nav.glossary} — SALMO`,
    description: dict.glossaryPage.subtitle,
  });
}

export default async function LocalizedGlossaryPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: dict.nav.glossary, url: `${SITE_ORIGIN}/${locale}/glossary` },
  ]);

  return (
    <div className="space-y-10">
      <JsonLd data={breadcrumbs} />
      <JsonLd data={buildGlossaryDefinedTermSetJsonLd(locale)} />

      <header className="max-w-3xl border-b border-[var(--border-hairline)] pb-7">
        <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
          {dict.glossaryPage.eyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {dict.glossaryPage.title}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">
          {dict.glossaryPage.subtitle}
        </p>
      </header>

      <GlossaryClient locale={locale} dict={dict} />

      <LeadCaptureCard locale={locale} dict={dict} sourcePath={`/${locale}/glossary`} intent="weekly_digest" compact />
      <AdSlot slotId={process.env.NEXT_PUBLIC_ADSENSE_HORIZONTAL_SLOT} format="horizontal" />
    </div>
  );
}
