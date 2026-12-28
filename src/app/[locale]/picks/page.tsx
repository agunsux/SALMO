import { getMemberSlate } from '@/lib/ledger/memberSlate';
import { MemberSlate } from '@/components/editorial/MemberAccess';
import type { Metadata } from 'next';
import Link from 'next/link';
import { ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { forwardTrackRecords, settled } from '@/lib/ledger/ledgerQueries';
import {
  computeWeeklySettlementRecap,
  extractRecentMarketDrift,
} from '@/lib/ledger/marketIntelligence';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';
import { getUpcomingFairPriceCount } from '@/lib/ledger/fairPriceQueries';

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
    pathSuffix: '/picks',
    title: `${dict.picks.title} — SALMO`,
    description: dict.picks.subtitle,
  });
}

export default async function LocalizedPicksPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const [{ picks: upcomingPicks, latestWaveIds, member, isAdmin, openAccess }, settledByLeague, settledPage, radarCount] = await Promise.all([
    getMemberSlate(),
    forwardTrackRecords().catch(() => ({})),
    settled(0).catch(() => ({ rows: [], count: 0 })),
    getUpcomingFairPriceCount(),
  ]);
  const marketDrift = extractRecentMarketDrift(settledPage.rows, 5);
  const weeklyRecap = computeWeeklySettlementRecap(settledPage.rows);
  const hcCount = upcomingPicks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length;

  return (
    <div className="space-y-8">
      <header className="flex flex-col gap-4 border-b border-[var(--border-hairline)] pb-6 md:flex-row md:items-end md:justify-between">
        <div className="max-w-3xl">
          <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
            {dict.picks.eyebrow}
          </p>
          <h1 className="font-display mt-2 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
            {dict.picks.title}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.phase11.positioning} {dict.phase11.productionScope}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3.5 py-1.5 font-quant text-xs font-medium text-[var(--text-primary)]">
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--semantic-edge)]" />
            {hcCount} HC · {upcomingPicks.length} Total Sealed
          </span>
          <Link
            href={`/${locale}/ledger`}
            className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-1.5 font-quant text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
          >
            {dict.nav.ledger} →
          </Link>
        </div>
      </header>

      <MemberSlate
        locale={locale}
        dict={dict}
        picks={upcomingPicks}
        latestWaveIds={latestWaveIds}
        member={member}
        isAdmin={isAdmin}
        openAccess={openAccess}
        settledByLeague={settledByLeague}
        marketDrift={marketDrift}
        weeklyRecap={weeklyRecap}
        radarCount={radarCount}
      />
    </div>
  );
}
