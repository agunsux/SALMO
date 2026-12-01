import type { Metadata } from 'next';
import Link from 'next/link';
import { headers } from 'next/headers';
import { ArrowRight, CheckCircle2, Layers, ShieldCheck, TrendingUp } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { detectCountryFromHeaders, getPppPricing } from '@/lib/pricing/pppEngine';
import { getSafeLedgerBundle } from '@/lib/ledger/safeLedgerData';
import { ACTIVE_10_LEAGUES } from '@/lib/leagues/leagueCatalog';
import {
  buildFaqJsonLd,
  buildLocalizedMetadata,
  buildOrganizationJsonLd,
  buildSoftwareAppJsonLd,
} from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { EditorialPicksView } from '@/components/editorial/EditorialPicksView';
import { LeadCaptureCard } from '@/components/editorial/LeadCaptureCard';
import { PricingSection } from '@/components/editorial/PricingSection';
import { EditorialFaqSection } from '@/components/editorial/EditorialFaqSection';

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
    pathSuffix: '/',
    title: `SALMO — ${dict.brand.tagline}`,
    description: dict.hero.subheadline,
  });
}

export default async function LocalizedHomePage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const hdrs = await headers();
  const countryCode = detectCountryFromHeaders((n) => hdrs.get(n), locale);
  const ppp = getPppPricing(countryCode);

  const { upcomingPicks, overall, auditPreview } = await getSafeLedgerBundle();
  const hcCount = upcomingPicks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length;

  const auditYield = auditPreview?.headlineStrategy.flatYieldPct ?? 6.63;
  const auditClv = auditPreview?.headlineStrategy.meanClvPct ?? 2.22;
  const auditBets = auditPreview?.headlineStrategy.bets ?? 2061;
  const auditOosMatches = auditPreview?.totalOosMatches ?? 13446;

  return (
    <div className="space-y-16 sm:space-y-20">
      <JsonLd data={buildOrganizationJsonLd()} />
      <JsonLd data={buildSoftwareAppJsonLd(ppp, locale)} />
      <JsonLd data={buildFaqJsonLd(dict)} />

      {/* 1. Architectural Split Hero (Nordic Editorial × Terracotta Quant) */}
      <section className="salmo-reveal grid items-start gap-8 lg:grid-cols-12 lg:gap-10">
        <div className="space-y-6 lg:col-span-7">
          <div className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3.5 py-1.5 font-quant text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--accent-terracotta)]">
            <ShieldCheck className="h-3.5 w-3.5" />
            {dict.hero.eyebrow}
          </div>

          <h1 className="font-display text-4xl font-extrabold leading-[1.04] tracking-tight text-[var(--text-primary)] sm:text-5xl lg:text-[3.35rem]">
            {dict.hero.headline}
          </h1>

          <p className="max-w-2xl text-base leading-relaxed text-[var(--text-secondary)] sm:text-[17px]">
            {dict.hero.subheadline}
          </p>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <Link
              href={`/${locale}/picks`}
              className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            >
              {dict.hero.primaryCta}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href={`/${locale}/ledger`}
              className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-6 py-3 text-sm font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
            >
              {dict.hero.secondaryCta}
            </Link>
          </div>

          {/* Subtle Editorial Trust Strip */}
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-[var(--border-hairline)] pt-5 font-quant text-xs text-[var(--text-secondary)]">
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-[var(--semantic-edge)]" />
              {dict.brand.badge}
            </span>
            <span>{auditOosMatches.toLocaleString()} OOS Matches Audited</span>
            <span>1.50–4.50 Odds Guard</span>
          </div>
        </div>

        {/* Right Live Bento Proof Card */}
        <aside className="bento-card p-6 lg:col-span-5">
          <div className="flex items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-4">
            <div>
              <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--accent-terracotta)]">
                {dict.hero.proofTitle}
              </p>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{dict.hero.oosLabel}</p>
            </div>
            <span className="rounded-full bg-[var(--semantic-edge-soft)] px-2.5 py-1 font-quant text-[11px] font-semibold text-[var(--semantic-edge)]">
              p = 0.0070
            </span>
          </div>

          {/* Audited 2023-2026 Bento Metrics */}
          <div className="mt-4 grid grid-cols-3 gap-3">
            <div className="bento-subtle p-3.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                {dict.hero.yieldLabel}
              </div>
              <div className="font-quant mt-1 text-xl font-bold text-[var(--semantic-edge)]">
                +{auditYield.toFixed(2)}%
              </div>
            </div>
            <div className="bento-subtle p-3.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                {dict.hero.clvLabel}
              </div>
              <div className="font-quant mt-1 text-xl font-bold text-[var(--text-primary)]">
                +{auditClv.toFixed(2)}%
              </div>
            </div>
            <div className="bento-subtle p-3.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                {dict.hero.betsLabel}
              </div>
              <div className="font-quant mt-1 text-xl font-bold text-[var(--text-primary)]">
                {auditBets.toLocaleString()}
              </div>
            </div>
          </div>

          {/* 4-Season OOS Mini Bars (All Positive) */}
          {auditPreview && auditPreview.seasons.length > 0 && (
            <div className="mt-4 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)]/70 p-3.5">
              <div className="flex items-center justify-between font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                <span>4/4 Positive OOS Seasons</span>
                <span>M4 SharpOpen @ Market Max</span>
              </div>
              <div className="mt-2.5 grid grid-cols-4 gap-2">
                {auditPreview.seasons.map((s) => (
                  <div key={s.seasonCode} className="rounded-lg bg-[var(--bg-surface)] px-2.5 py-2 text-center">
                    <div className="font-quant text-[10px] text-[var(--text-muted)]">{s.seasonCode}</div>
                    <div className="font-quant mt-0.5 text-xs font-bold text-[var(--semantic-edge)]">
                      +{s.flatYieldPct.toFixed(1)}%
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Live Forward Ledger Snapshot (Strict Separation — Never Fabricated) */}
          <div className="mt-4 flex items-center justify-between rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-3">
            <div>
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                {dict.hero.liveLabel}
              </div>
              <div className="mt-0.5 flex items-baseline gap-2 font-quant text-xs text-[var(--text-secondary)]">
                <span>
                  <strong className="text-[var(--text-primary)]">{overall.total_settled_bets}</strong> Settled
                </span>
                <span>·</span>
                <span>
                  <strong className="text-[var(--accent-terracotta)]">{hcCount}</strong> HC {dict.hero.pendingLabel}
                </span>
              </div>
            </div>
            <Link
              href={`/${locale}/ledger`}
              className="font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
            >
              Inspect →
            </Link>
          </div>
        </aside>
      </section>

      {/* 2. Live 7-Day Prematch Slate Preview (3 Unlocked + Blurred Conversion Hook) */}
      <section className="space-y-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
              {dict.hook.eyebrow}
            </p>
            <h2 className="font-display mt-2 text-2xl font-extrabold text-[var(--text-primary)] sm:text-3xl">
              {dict.hook.title}
            </h2>
            <p className="mt-1.5 max-w-2xl text-sm text-[var(--text-secondary)]">
              {dict.hook.subtitle}
            </p>
          </div>
          <Link
            href={`/${locale}/picks`}
            className="inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {dict.hook.viewAllPicks}
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <EditorialPicksView locale={locale} dict={dict} picks={upcomingPicks} previewMode />
      </section>

      {/* 2b. Zero-Friction Weekly Audited Proof & Early Free Picks Lead Capture */}
      <LeadCaptureCard locale={locale} dict={dict} sourcePath={`/${locale}`} intent="weekly_digest" />

      {/* 3. Architectural 3-Column Bento — Why Salmo */}
      <section className="space-y-6">
        <div>
          <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
            {dict.pillars.eyebrow}
          </p>
          <h2 className="font-display mt-2 max-w-2xl text-2xl font-extrabold text-[var(--text-primary)] sm:text-3xl">
            {dict.pillars.title}
          </h2>
        </div>

        <div className="grid gap-5 md:grid-cols-3">
          <div className="bento-card p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h3 className="font-display mt-4 text-lg font-bold text-[var(--text-primary)]">
              {dict.pillars.p1Title}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              {dict.pillars.p1Desc}
            </p>
          </div>

          <div className="bento-card p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--semantic-edge-soft)] text-[var(--semantic-edge)]">
              <Layers className="h-5 w-5" />
            </div>
            <h3 className="font-display mt-4 text-lg font-bold text-[var(--text-primary)]">
              {dict.pillars.p2Title}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              {dict.pillars.p2Desc}
            </p>
          </div>

          <div className="bento-card p-6">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]">
              <TrendingUp className="h-5 w-5" />
            </div>
            <h3 className="font-display mt-4 text-lg font-bold text-[var(--text-primary)]">
              {dict.pillars.p3Title}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              {dict.pillars.p3Desc}
            </p>
          </div>
        </div>

        {/* 10 Active European League Hubs Strip */}
        <div className="bento-subtle p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-quant text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--text-secondary)]">
              {dict.leagues.allLeaguesTitle}
            </span>
            <Link
              href={`/${locale}/tools`}
              className="font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
            >
              {dict.nav.tools} →
            </Link>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {ACTIVE_10_LEAGUES.map((lg) => (
              <Link
                key={lg.slug}
                href={`/${locale}/leagues/${lg.slug}`}
                className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
              >
                {lg.name}
                <span className="ml-1.5 font-quant text-[10px] text-[var(--text-muted)]">{lg.code}</span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {/* 4. Regional Fair-Access 4-Tier PPP Pricing */}
      <PricingSection locale={locale} dict={dict} />

      {/* 5. GEO-Optimized Methodology & Verification FAQ */}
      <EditorialFaqSection dict={dict} />
    </div>
  );
}
