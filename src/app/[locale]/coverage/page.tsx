import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, Globe2, ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { PUBLIC_PUBLISHED_LEAGUES } from '@/lib/leagues/leagueCatalog';
import { getSafeLedgerBundle } from '@/lib/ledger/safeLedgerData';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';

export const revalidate = 60;

const CANONICAL_ORDER = ['E0', 'E1', 'E2', 'E3', 'I1', 'I2', 'D1', 'T1'];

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
    pathSuffix: '/coverage',
    title: `${dict.phase13a.coverageTitle} — SALMO`,
    description: dict.phase13a.coverageSubtitle,
  });
}

export default async function LocalizedCoveragePage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const t = dict.phase13a;

  const bundle = await getSafeLedgerBundle().catch(() => null);
  const leagueStatsMap = new Map(
    (bundle?.byLeague ?? [])
      .filter((row) => row.league_code && CANONICAL_ORDER.includes(row.league_code))
      .map((row) => [row.league_code as string, row])
  );

  const orderedLeagues = [...PUBLIC_PUBLISHED_LEAGUES].sort(
    (a, b) => CANONICAL_ORDER.indexOf(a.code) - CANONICAL_ORDER.indexOf(b.code)
  );

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: t.coverageTitle, url: `${SITE_ORIGIN}/${locale}/coverage` },
  ]);

  return (
    <div className="mx-auto max-w-5xl space-y-12">
      <JsonLd data={breadcrumbs} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <Globe2 className="h-3.5 w-3.5" aria-hidden="true" />
          {t.coverageEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.coverageTitle}
        </h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.coverageSubtitle}
        </p>
      </header>

      <section aria-label="Active public European leagues" className="grid gap-4 sm:grid-cols-2">
        {orderedLeagues.map((lg) => {
          const stat = leagueStatsMap.get(lg.code);
          const isPilot = lg.policyTier === 'PILOT_WATCHLIST';
          const settledCount = stat ? stat.total_settled_bets : null;
          const clv = stat?.mean_clv_pct ?? null;

          return (
            <article
              key={lg.code}
              id={lg.code.toLowerCase()}
              className="bento-card scroll-mt-24 flex flex-col justify-between p-5"
            >
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span translate="no" className="notranslate rounded bg-[var(--bg-subtle)] px-2 py-0.5 font-quant text-xs font-bold text-[var(--text-primary)]">
                      {lg.code}
                    </span>
                    <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
                      <span translate="no" className="notranslate">{lg.name}</span>
                    </h2>
                  </div>
                  {isPilot ? (
                    <span className="rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2.5 py-0.5 font-quant text-[10px] font-bold uppercase text-[var(--accent-terracotta)]">
                      {pilotTrackRecordLabel(locale)}
                    </span>
                  ) : (
                    <span className="rounded-full border border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] px-2.5 py-0.5 font-quant text-[10px] font-bold uppercase text-[var(--quant-positive)]">
                      Core GO
                    </span>
                  )}
                </div>

                <p className="mt-1 font-quant text-[11px] text-[var(--text-tertiary)]">
                  {lg.country} · {isPilot ? 'Moneyline (1X2)' : 'Moneyline (1X2) · Gated Asian Handicap'}
                </p>

                <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                  {lg.efficiencyNote}
                </p>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-hairline)] pt-3 font-quant text-[11px]">
                <span className="text-[var(--text-secondary)]">
                  Settled: <strong className="text-[var(--text-primary)]">{settledCount ?? '—'}</strong> · Mean CLV:{' '}
                  <strong className="text-[var(--text-primary)]">
                    {clv === null ? '—' : `${clv > 0 ? '+' : ''}${clv.toFixed(2)}%`}
                  </strong>
                </span>
                <Link
                  href={`/${locale}/leagues/${lg.slug}`}
                  className="inline-flex items-center gap-1 font-semibold text-[var(--accent-terracotta)] hover:underline"
                >
                  Inspect Hub
                  <ArrowRight className="h-3 w-3" aria-hidden="true" />
                </Link>
              </div>
            </article>
          );
        })}
      </section>

      <section
        id="benchmarks"
        className="scroll-mt-24 space-y-5 rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-6 sm:p-8"
      >
        <div className="space-y-2">
          <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--quant-positive)]">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            UNBLENDED METHODOLOGY
          </p>
          <h2 className="font-display text-2xl font-extrabold text-[var(--text-primary)]">
            {t.benchmarksTitle}
          </h2>
          <p className="max-w-3xl text-sm leading-relaxed text-[var(--text-secondary)]">
            {t.benchmarksSubtitle}
          </p>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div className="bento-subtle p-5">
            <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
              Primary Pinnacle CLV (PIN)
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
              De-vigged Pinnacle closing probabilities serve as the primary institutional efficiency benchmark.
              Reported strictly separately with exact n/N coverage and 95% confidence intervals.
            </p>
          </div>

          <div className="bento-subtle p-5">
            <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
              Secondary Betfair Exchange (BFE)
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
              Exchange closing back prices (gross before commission) provide an independent secondary verification
              track. Never blended with PIN (<code className="font-quant">blended: false</code>,{' '}
              <code className="font-quant">double_count_delta = 0</code>).
            </p>
          </div>

          <div className="bento-subtle p-5">
            <h3 className="font-display text-base font-bold text-[var(--text-primary)]">
              Zero Raw Odds Redistribution
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
              SALMO publishes derived fair probabilities, calibration metrics, and SHA-256 pre-kickoff
              sealed records only. No raw third-party bookmaker quote feeds are resold or redistributed.
            </p>
          </div>
        </div>

        <p className="font-quant text-[11px] text-[var(--text-tertiary)]">
          Market pruning notice: O/U 2.5 is disabled/legacy and BTTS is shadow-only; neither is an active public product.
        </p>
      </section>
    </div>
  );
}
