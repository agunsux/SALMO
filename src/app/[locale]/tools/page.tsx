import { AdSlot } from '@/components/editorial/AdSlot';
import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';
import { QuantToolsView } from '@/components/editorial/QuantToolsView';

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
    pathSuffix: '/tools',
    title: `${dict.tools.title} — SALMO`,
    description: dict.tools.subtitle,
  });
}

export default async function LocalizedToolsPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);

  return (
    <div className="space-y-8">
      <header className="flex flex-col gap-4 border-b border-[var(--border-hairline)] pb-6 md:flex-row md:items-end md:justify-between">
        <div className="max-w-3xl">
          <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
            {dict.tools.eyebrow}
          </p>
          <h1 className="font-display mt-2 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
            {dict.tools.title}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.tools.subtitle}
          </p>
        </div>
        <span className="font-quant text-xs text-[var(--text-muted)]">
          {dict.tools.computeNote}
        </span>
      </header>

      <QuantToolsView dict={dict} />

      <aside className="bento-subtle flex flex-col items-start justify-between gap-4 p-6 sm:flex-row sm:items-center">
        <div>
          <p className="font-display text-lg font-bold text-[var(--text-primary)]">
            {dict.hero.primaryCta}
          </p>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            {dict.hook.subtitle}
          </p>
        </div>
        <Link
          href={`/${locale}/picks`}
          className="inline-flex shrink-0 items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-5 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
        >
          {dict.nav.picks}
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </aside>
      <AdSlot slotId={process.env.NEXT_PUBLIC_ADSENSE_RECTANGLE_SLOT} format="rectangle" />
    </div>
  );
}
