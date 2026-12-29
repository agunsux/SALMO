import { getPublicChainSeal } from '@/lib/ledger/chainSeal';
import { TelegramLink } from '@/components/editorial/MemberAccess';
import { LeadCaptureCard } from '@/components/editorial/LeadCaptureCard';
import { buildMatchSlug } from '@/lib/ledger/matchSlug';
import { getLatestPickWaveIds, isLatestWavePick } from '@/lib/ledger/latestPickWave';
import Link from 'next/link';
import type { Metadata } from 'next';
import { ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { getSafeLedgerBundle } from '@/lib/ledger/safeLedgerData';
import { buildLedgerDatasetJsonLd, buildLocalizedMetadata } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { EditorialLedgerView } from '@/components/editorial/EditorialLedgerView';
import { LedgerActiveSignalsCta } from '@/components/editorial/LedgerActiveSignalsCta';
import { getB2BCopy } from '@/i18n/b2b';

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
    pathSuffix: '/ledger',
    title: `${dict.ledger.title} — SALMO`,
    description: dict.ledger.subtitle,
  });
}

export default async function LocalizedLedgerPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const [bundle, chain] = await Promise.all([getSafeLedgerBundle(), getPublicChainSeal()]);
  const activeSignalCount = bundle.upcomingPicks.length;
  const highConfidenceCount = bundle.upcomingPicks.filter(
    (p) => p.confidence_tier === 'HIGH_CONFIDENCE'
  ).length;
  const latestWaveIds = getLatestPickWaveIds(bundle.upcomingPicks);

  return (
    <div className="space-y-8">
      <JsonLd
        data={buildLedgerDatasetJsonLd(
          locale,
          bundle.overall.total_settled_bets,
          bundle.auditPreview?.totalOosMatches ?? 0
        )}
      />

      <header className="flex flex-col gap-4 border-b border-[var(--border-hairline)] pb-6 md:flex-row md:items-end md:justify-between">
        <div className="max-w-3xl">
          <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
            {dict.ledger.eyebrow}
          </p>
          <h1 className="font-display mt-2 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
            {dict.ledger.title}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            {dict.phase11.positioning} {dict.phase11.productionScope}
          </p>
        </div>

        <div className="inline-flex items-center gap-2 self-start rounded-full border border-[var(--semantic-edge)] bg-[var(--semantic-edge-soft)] px-3.5 py-1.5 font-quant text-xs font-semibold text-[var(--semantic-edge)] md:self-auto">
          <ShieldCheck className="h-3.5 w-3.5" />
          100% Unlocked · SHA-256 Trigger Guarded
        </div>
      </header>

      <Link className="bento-card block px-4 py-3 text-sm font-semibold text-[var(--accent-terracotta)] hover:underline" href={`/${locale}/b2b`}>
        {getB2BCopy(locale).ledger} →
      </Link>
      <LedgerActiveSignalsCta
        locale={locale}
        activeSignalCount={activeSignalCount}
        highConfidenceCount={highConfidenceCount}
      />

      <EditorialLedgerView
        roiUncertainty={bundle.roiUncertainty}
        marketBreakdown={bundle.marketBreakdown}
        clvBenchmarks={bundle.clvBenchmarks}
        locale={locale}
        dict={dict}
        overall={bundle.overall}
        byMarket={bundle.byMarket}
        byLeague={bundle.byLeague}
        curve={bundle.curve}
        settledRows={bundle.settledRows}
        auditPreview={bundle.auditPreview}
      />
      <aside className="bento-card space-y-2 p-5 text-sm" aria-label={dict.dashboard.sealAudit}>
        <h2 className="font-display text-lg font-bold">{dict.dashboard.sealAudit}</h2>
        <p>{dict.dashboard.sealPolicy}</p>
        {chain && chain.audit.not_configured.batches > 0 && [chain.audit.pre_kickoff, chain.audit.post_kickoff, chain.audit.failed].every((count) => count.batches === 0 && count.picks === 0) ? <p>
          {chain.audit.not_configured.batches} batches / {chain.audit.not_configured.picks} picks sealed locally in the database. External Telegram Public Seal Channel broadcast is pending channel activation.
        </p> : chain ? <ul className="grid gap-1 sm:grid-cols-2">
          <li>{dict.dashboard.sealPre}: {chain.audit.pre_kickoff.batches} / {chain.audit.pre_kickoff.picks}</li>
          <li>{dict.dashboard.sealLate}: {chain.audit.post_kickoff.batches} / {chain.audit.post_kickoff.picks}</li>
          <li>{dict.dashboard.sealFailed}: {chain.audit.failed.batches} / {chain.audit.failed.picks}</li>
          <li>{dict.dashboard.sealNotConfigured}: {chain.audit.not_configured.batches} / {chain.audit.not_configured.picks}</li>
        </ul> : <p>{dict.dashboard.unavailable}</p>}
      </aside>
      {bundle.upcomingPicks.length > 0 && <section className="bento-card p-5">
        <h2 className="font-display text-xl font-bold">{dict.member.pending}</h2>
        <ul className="mt-3 space-y-2">
          {bundle.upcomingPicks.map(p => {
            const isLatest = isLatestWavePick(p.pick_id, latestWaveIds);
            return (
              <li
                key={p.pick_id}
                data-latest-wave={isLatest ? 'true' : 'false'}
                className={
                  isLatest
                    ? 'rounded-lg border border-[var(--quant-positive-border)] border-l-[3px] border-l-[var(--quant-positive)] bg-[color-mix(in_srgb,var(--quant-positive)_6%,var(--bg-surface))] px-3 py-2'
                    : undefined
                }
              >
                <div className="flex flex-wrap items-center gap-1.5">
                  <Link href={`/${locale}/match/${buildMatchSlug(p)}`} className="font-medium hover:underline">
                    {p.home_team} vs {p.away_team}
                  </Link>
                  {isLatest && (
                    <span
                      data-badge="latest-pick-wave"
                      className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] px-2 py-0.5 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--quant-positive)]"
                    >
                      <span className="h-1.5 w-1.5 rounded-full bg-[var(--quant-positive)]" aria-hidden="true" />
                      {dict.picks.latestPickBadge}
                    </span>
                  )}
                </div>
                <code className="block break-all text-xs text-[var(--text-secondary)]">SHA-256: {p.seal_hash}</code>
              </li>
            );
          })}
        </ul>
      </section>}
      <LeadCaptureCard locale={locale} dict={dict} sourcePath={`/${locale}/ledger`} />
      <TelegramLink dict={dict} />
    </div>
  );
}
