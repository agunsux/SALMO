import { formatMarketLabel } from '@/lib/markets/marketLabels';
import { ClvFirstSummary } from '@/components/editorial/ClvFirstSummary';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { softGate, isOpenPick, type LockedPick } from '@/lib/ledger/softGate';
import { isPublicOpenAccess } from '@/lib/ledger/openAccess';
import { currentMember } from '@/lib/auth/supabaseServer';
import type { Metadata } from 'next';
import Link from 'next/link';
import { headers } from 'next/headers';
import { ArrowRight, BookOpen, CheckCircle2, Clock, HelpCircle, ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { detectCountryFromHeaders, getPppPricing } from '@/lib/pricing/pppEngine';
import { getSafeLedgerBundle } from '@/lib/ledger/safeLedgerData';
import {
  computeWeeklySettlementRecap,
  extractRecentMarketDrift,
} from '@/lib/ledger/marketIntelligence';
import {
  PUBLIC_PUBLISHED_LEAGUES,
  SHADOW_OBSERVATION_LEAGUES,
} from '@/lib/leagues/leagueCatalog';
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

export const dynamic = 'force-dynamic';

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
    description: dict.homeAiry.subheadline,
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

  const openAccess = isPublicOpenAccess();
  const [bundle, member] = await Promise.all([
    getSafeLedgerBundle(),
    openAccess ? Promise.resolve(null) : currentMember(),
  ]);
  const { upcomingPicks, settledRows, overall, auditPreview, latestSealedAtUtc } = bundle;
  const marketDrift = extractRecentMarketDrift(settledRows, 5);
  const weeklyRecap = computeWeeklySettlementRecap(settledRows);
  const fullSlateUnlocked = openAccess || Boolean(member);
  const gatedUpcoming = softGate(upcomingPicks, fullSlateUnlocked);
  const openUpcoming = gatedUpcoming.filter(isOpenPick);
  const lockedUpcoming = gatedUpcoming.filter((p): p is LockedPick => p.isLocked);
  const hcCount = upcomingPicks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length;
  const latestSealedLabel = latestSealedAtUtc
    ? `${new Intl.DateTimeFormat('en-GB', {
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
        hour12: false,
        timeZone: 'UTC',
      }).format(new Date(latestSealedAtUtc))} UTC`
    : null;

  const auditYield = auditPreview?.headlineStrategy.flatYieldPct ?? null;
  const auditClv = auditPreview?.headlineStrategy.meanClvPct ?? null;
  const auditBets = auditPreview?.headlineStrategy.bets ?? null;
  const auditOosMatches = auditPreview?.totalOosMatches ?? null;

  const steps = [
    { num: '01', title: dict.homeAiry.step1Title, desc: dict.homeAiry.step1Desc },
    { num: '02', title: dict.homeAiry.step2Title, desc: dict.homeAiry.step2Desc },
    { num: '03', title: dict.homeAiry.step3Title, desc: dict.homeAiry.step3Desc },
  ];

  const fourMarkets = [
    { code: 'ML', desc: dict.homeAiry.mlDesc },
    { code: 'AH', desc: dict.homeAiry.ahDesc },
    { code: 'O/U', desc: dict.homeAiry.ouDesc },
    { code: 'BTTS', desc: dict.homeAiry.bttsDesc },
  ];

  return (
    <div className="space-y-20 sm:space-y-24">
      <JsonLd data={buildOrganizationJsonLd()} />
      <JsonLd data={buildSoftwareAppJsonLd(ppp, locale)} />
      <JsonLd data={buildFaqJsonLd(dict)} />
      <ClvFirstSummary benchmarks={bundle.clvBenchmarks} uncertainty={bundle.roiUncertainty} dict={dict} />

      {/* 1. Shinerva-Inspired Airy Editorial Split Hero */}
      <section className="salmo-reveal grid items-start gap-10 pt-2 lg:grid-cols-12 lg:gap-12">
        <div className="space-y-7 lg:col-span-7">
          <div className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3.5 py-1.5 font-quant text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--accent-terracotta)]">
            <ShieldCheck className="h-3.5 w-3.5" />
            {dict.hero.eyebrow}
          </div>

          <h1 className="font-display text-4xl font-extrabold leading-[1.06] tracking-tight text-[var(--text-primary)] sm:text-5xl lg:text-[3.5rem]">
            {dict.homeAiry.headline}
          </h1>

          <p className="max-w-xl text-base leading-[1.7] text-[var(--text-secondary)] sm:text-[17px]">
            {dict.phase11.positioning} {dict.phase11.productionScope}
          </p>

          <div className="flex flex-wrap items-center gap-3.5 pt-1">
            <Link
              href={`/${locale}/picks`}
              className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-6 py-3 text-sm font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
            >
              {dict.homeAiry.primaryCta}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href={`/${locale}/ledger`}
              className="inline-flex min-h-[44px] items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-6 py-3 text-sm font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
            >
              {dict.homeAiry.secondaryCta}
            </Link>
          </div>

          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 border-t border-[var(--border-hairline)] pt-5 font-quant text-xs text-[var(--text-secondary)]">
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-[var(--quant-positive)]" />
              {dict.brand.badge}
            </span>
            <span>{auditOosMatches === null ? dict.phase11.auditUnavailable : `${auditOosMatches.toLocaleString()} OOS Matches`}</span>
            <span>Zero Bookmaker Ties</span>
          </div>
        </div>

        {/* Calm Live & Audited Proof Card */}
        <aside className="bento-card p-6 lg:col-span-5">
          <div className="flex items-center justify-between gap-2 border-b border-[var(--border-hairline)] pb-4">
            <div>
              <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--accent-terracotta)]">
                {dict.hero.proofTitle}
              </p>
              <p className="mt-0.5 text-xs text-[var(--text-secondary)]">{dict.hero.oosLabel}</p>
            </div>
            <span className="rounded-full bg-[var(--quant-positive-soft)] px-2.5 py-1 font-quant text-[11px] font-semibold text-[var(--quant-positive)]">
              {auditPreview ? `p = ${auditPreview.headlineStrategy.pValue.toFixed(4)}` : dict.phase11.auditUnavailable}
            </span>
          </div>

          <div className="mt-4 grid grid-cols-3 gap-3">
            <div className="bento-subtle p-3.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                {dict.hero.yieldLabel}
              </div>
              <div className="font-quant mt-1 text-xl font-bold text-[var(--quant-positive)]">
                {auditYield === null ? '—' : `${auditYield > 0 ? '+' : ''}${auditYield.toFixed(2)}%`}
              </div>
            </div>
            <div className="bento-subtle p-3.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                {dict.hero.clvLabel}
              </div>
              <div className="font-quant mt-1 text-xl font-bold text-[var(--text-primary)]">
                {auditClv === null ? '—' : `${auditClv > 0 ? '+' : ''}${auditClv.toFixed(2)}%`}
              </div>
            </div>
            <div className="bento-subtle p-3.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                {dict.hero.betsLabel}
              </div>
              <div className="font-quant mt-1 text-xl font-bold text-[var(--text-primary)]">
                {auditBets === null ? '—' : auditBets.toLocaleString()}
              </div>
            </div>
          </div>

          {auditPreview && auditPreview.seasons.length > 0 && (
            <div className="mt-4 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-3.5">
              <div className="flex items-center justify-between font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                <span>4/4 Positive OOS Seasons</span>
                <span>M4 SharpOpen</span>
              </div>
              <div className="mt-2.5 grid grid-cols-4 gap-2">
                {auditPreview.seasons.map((s) => (
                  <div key={s.seasonCode} className="rounded-lg bg-[var(--bg-surface)] px-2.5 py-2 text-center">
                    <div className="font-quant text-[10px] text-[var(--text-tertiary)]">{s.seasonCode}</div>
                    <div className="font-quant mt-0.5 text-xs font-bold text-[var(--quant-positive)]">
                      +{s.flatYieldPct.toFixed(1)}%
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Live Forward Ledger Snapshot (Strict Separation) */}
          <div className="mt-4 flex items-center justify-between rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-3">
            <div>
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                {dict.hero.liveLabel}
              </div>
              <div className="mt-0.5 flex items-baseline gap-2 font-quant text-xs text-[var(--text-secondary)]">
                <span>
                  <strong className="text-[var(--text-primary)]">{overall.total_settled_bets}</strong> Settled
                </span>
                <span>·</span>
                <span>
                  <strong className="text-[var(--accent-terracotta)]">{overall.pending_bets}</strong>{' '}
                  {dict.hero.pendingLabel} ({hcCount} HC)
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

      {/* 2. Architectural 3-Step "How SALMO Works" Strip (01 / 02 / 03) */}
      <section className="space-y-8 border-t border-[var(--border-hairline)] pt-14">
        <div className="max-w-2xl">
          <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
            {dict.homeAiry.howEyebrow}
          </p>
          <h2 className="font-display mt-2.5 text-2xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-3xl">
            {dict.homeAiry.howTitle}
          </h2>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          {steps.map((step) => (
            <div key={step.num} className="bento-card flex flex-col justify-between p-6">
              <div>
                <span className="font-quant text-xs font-semibold tracking-[0.2em] text-[var(--accent-terracotta)]">
                  {step.num}
                </span>
                <h3 className="font-display mt-4 text-lg font-bold text-[var(--text-primary)]">
                  {step.title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {step.desc}
                </p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 3. Plain-English 4-Market Strip (Understand SALMO in 15 Seconds) */}
      <section className="space-y-7 border-t border-[var(--border-hairline)] pt-14">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div className="max-w-2xl">
            <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
              {dict.homeAiry.marketsEyebrow}
            </p>
            <h2 className="font-display mt-2 text-2xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-3xl">
              {dict.homeAiry.marketsTitle}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              {dict.homeAiry.marketsSubtitle}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href={`/${locale}/blog/understanding-the-4-football-markets`}
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-4 py-2 font-quant text-xs font-semibold text-[var(--accent-terracotta)] transition-colors hover:bg-[var(--accent-terracotta)] hover:text-white"
            >
              <BookOpen className="h-3.5 w-3.5" />
              {dict.homeAiry.readBlogCta}
            </Link>
            <Link
              href={`/${locale}/glossary`}
              className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-2 font-quant text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)]"
            >
              <HelpCircle className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
              {dict.homeAiry.openGlossaryCta}
            </Link>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {fourMarkets.map((m) => (
            <div key={m.code} className="bento-card p-5">
              <h3 className="font-display text-base font-bold leading-snug text-[var(--text-primary)]">
                {formatMarketLabel(m.code, locale)}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">{m.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 4. Live 7-Day Prematch Slate Preview + Zero-Friction Lead Capture */}
      <section className="space-y-6 border-t border-[var(--border-hairline)] pt-14">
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
            <div
              data-testid="latest-sealed-update"
              className="mt-2.5 inline-flex flex-wrap items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-1 font-quant text-[11px] text-[var(--text-secondary)]"
            >
              <Clock className="h-3.5 w-3.5 text-[var(--semantic-edge)]" aria-hidden="true" />
              <span className="font-semibold text-[var(--text-primary)]">
                {locale === 'id' ? 'Update Segel Terbaru:' : 'Latest Sealed Update:'}
              </span>
              <span>
                {latestSealedLabel ?? (locale === 'id' ? 'Menunggu jadwal scan berikutnya' : 'Awaiting next automated scan')}
              </span>
              <span className="text-[var(--text-tertiary)]">·</span>
              <span className="text-[var(--semantic-edge)]">
                {locale === 'id' ? 'Live dari Supabase (≤ 60 dtk)' : 'Live from Supabase (≤ 60s)'}
              </span>
            </div>
          </div>
          <Link
            href={`/${locale}/picks`}
            className="inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {dict.hook.viewAllPicks}
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <EditorialPicksView
          locale={locale}
          dict={dict}
          picks={openUpcoming}
          lockedPicks={lockedUpcoming}
          previewMode
          openAccess={fullSlateUnlocked}
          marketDrift={marketDrift}
          weeklyRecap={weeklyRecap}
        />
      </section>

      <LeadCaptureCard locale={locale} dict={dict} sourcePath={`/${locale}`} intent="weekly_digest" />

      {/* 5. 10 Active European League Hubs Strip (Single Source of Truth from leagueCatalog.ts) */}
      <section className="bento-subtle space-y-5 p-6" aria-label="Active European Leagues">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="space-y-0.5">
            <span className="font-quant text-[11px] font-semibold uppercase tracking-[0.18em] text-[var(--text-secondary)]">
              {dict.leagues.allLeaguesTitle}
            </span>
            <p className="font-quant text-[11px] text-[var(--text-tertiary)]">
              {locale === 'id'
                ? '6 Liga Core GO + 2 Liga Publik Pilot · 2 Liga Shadow Observasi Privat'
                : '6 Core GO Leagues + 2 Public Pilot Leagues · 2 Private Shadow Observation Leagues'}
            </p>
          </div>
          <Link
            href={`/${locale}/tools`}
            className="font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {dict.nav.tools} →
          </Link>
        </div>

        {/* Live Published Leagues (6 Core GO + 2 Public Pilots) */}
        <div className="flex flex-wrap gap-2" data-testid="homepage-public-leagues">
          {PUBLIC_PUBLISHED_LEAGUES.map((lg) => {
            const isPilot = lg.policyTier === 'PILOT_WATCHLIST';
            return (
              <Link
                key={lg.slug}
                href={`/${locale}/leagues/${lg.slug}`}
                className="inline-flex items-center rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3.5 py-1.5 text-xs font-medium text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
              >
                {lg.name}
                <span className="ml-1.5 font-quant text-[10px] text-[var(--text-tertiary)]">{lg.code}</span>
                {isPilot ? (
                  <span
                    data-badge="pilot-track-record"
                    className="ml-1.5 rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2 py-0.5 font-quant text-[9px] font-bold uppercase text-[var(--accent-terracotta)]"
                  >
                    {pilotTrackRecordLabel(locale)}
                  </span>
                ) : (
                  <span className="ml-1.5 rounded bg-[var(--semantic-edge-soft)] px-1.5 py-0.5 font-quant text-[9px] font-bold uppercase text-[var(--semantic-edge)]">
                    GO
                  </span>
                )}
              </Link>
            );
          })}
        </div>

        {/* Private Shadow Observation Leagues (Transparently Separated from Core GO) */}
        <div
          className="flex flex-wrap items-center gap-2 border-t border-[var(--border-hairline)] pt-4"
          data-testid="homepage-shadow-leagues"
        >
          <span className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-tertiary)]">
            {locale === 'id' ? 'Shadow · Observasi Privat:' : 'Shadow · Private Observation:'}
          </span>
          {SHADOW_OBSERVATION_LEAGUES.map((lg) => (
            <Link
              key={lg.slug}
              href={`/${locale}/leagues/${lg.slug}`}
              className="inline-flex items-center rounded-full border border-dashed border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 py-1 text-xs text-[var(--text-secondary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--text-primary)]"
            >
              {lg.name}
              <span className="ml-1.5 font-quant text-[10px] text-[var(--text-tertiary)]">{lg.code}</span>
              <span className="ml-1.5 rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-quant text-[9px] font-semibold uppercase text-[var(--text-tertiary)]">
                SHADOW
              </span>
            </Link>
          ))}
        </div>
      </section>

      {/* 6. Regional Fair-Access 4-Tier PPP Pricing */}
      <PricingSection locale={locale} dict={dict} />

      {/* 7. GEO-Optimized Methodology & Verification FAQ */}
      <EditorialFaqSection dict={dict} />

      {/* 8. Architectural Non-Gambling Independence Strip */}
      <section className="rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div className="space-y-1.5">
            <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--quant-positive)]">
              <ShieldCheck className="h-4 w-4" />
              {dict.homeAiry.independenceTitle}
            </p>
            <p className="max-w-2xl text-xs leading-relaxed text-[var(--text-secondary)]">
              {dict.homeAiry.independenceBody}
            </p>
          </div>
          <Link
            href={`/${locale}/disclaimer`}
            className="shrink-0 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {dict.homeAiry.independenceLink}
          </Link>
        </div>
      </section>
    </div>
  );
}
