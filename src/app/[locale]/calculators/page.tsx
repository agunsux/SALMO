import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, Calculator, Scale, TrendingUp } from 'lucide-react';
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
    pathSuffix: '/calculators',
    title: `${dict.phase13a.calculatorsTitle} — SALMO`,
    description: dict.phase13a.calculatorsSubtitle,
  });
}

export default async function LocalizedCalculatorsHubPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const t = dict.phase13a;

  const cards = [
    {
      href: `/${locale}/calculators/clv`,
      title: t.clvCalcTitle,
      desc: t.clvCalcDesc,
      icon: TrendingUp,
      badge: 'BENCHMARK',
    },
    {
      href: `/${locale}/calculators/no-vig`,
      title: t.noVigCalcTitle,
      desc: t.noVigCalcDesc,
      icon: Calculator,
      badge: '2-WAY / 3-WAY',
    },
    {
      href: `/${locale}/calculators/kelly`,
      title: t.kellyCalcTitle,
      desc: t.kellyCalcDesc,
      icon: Scale,
      badge: '5-OUTCOME AH',
    },
  ];

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: t.calculatorsTitle, url: `${SITE_ORIGIN}/${locale}/calculators` },
  ]);

  return (
    <div className="mx-auto max-w-5xl space-y-10">
      <JsonLd data={breadcrumbs} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
          {t.calculatorsEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.calculatorsTitle}
        </h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.calculatorsSubtitle}
        </p>
      </header>

      <section className="grid gap-5 md:grid-cols-3">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.href}
              href={card.href}
              className="bento-card group flex flex-col justify-between p-6 transition-colors hover:border-[var(--accent-terracotta)]"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <span className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-0.5 font-quant text-[10px] font-semibold uppercase text-[var(--text-secondary)]">
                    {card.badge}
                  </span>
                </div>
                <h2 className="font-display mt-5 text-xl font-bold text-[var(--text-primary)] group-hover:text-[var(--accent-terracotta)]">
                  {card.title}
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {card.desc}
                </p>
              </div>
              <span className="mt-6 inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
                Open Calculator
                <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              </span>
            </Link>
          );
        })}
      </section>

      <aside className="bento-subtle flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="space-y-1">
          <p className="font-quant text-xs font-semibold text-[var(--text-primary)]">
            Looking for the legacy combined Quant Tools workspace?
          </p>
          <p className="text-xs text-[var(--text-secondary)]">
            All-in-one de-vig and Asian settlement simulator remains live at /{locale}/tools.
          </p>
        </div>
        <Link
          href={`/${locale}/tools`}
          className="font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
        >
          Open Quant Tools →
        </Link>
      </aside>

      <p className="font-quant text-[11px] text-[var(--text-tertiary)]">
        18+ Educational &amp; Analytical Use Only · 100% client-side deterministic math · Zero sportsbook links or wagering execution.
      </p>
    </div>
  );
}
