import { formatMarketSelection } from '@/lib/markets/marketLabels';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { canReadPending } from '@/lib/ledger/memberSlate';
import { isPublicOpenAccess } from '@/lib/ledger/openAccess';
import { UnlockCard } from '@/components/editorial/MemberAccess';
import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft, ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { getPublishedPickByParam } from '@/lib/ledger/ledgerQueries';
import { buildMatchSlug } from '@/lib/ledger/matchSlug';
import { findLeagueBySlugOrCode } from '@/lib/leagues/leagueCatalog';
import { isPocketPilotWatchlist } from '@/lib/archive/edgePolicyConfig';
import {
  buildBreadcrumbJsonLd,
  buildLocalizedMetadata,
  buildSportsEventJsonLd,
  SITE_ORIGIN,
} from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { MatchProofClient } from '@/components/editorial/MatchProofClient';
import { LeadCaptureCard } from '@/components/editorial/LeadCaptureCard';

export const dynamic = 'force-dynamic';

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string; pickId: string }>;
}): Promise<Metadata> {
  const { locale: rawLocale, pickId } = await params;
  const locale = normalizeLocale(rawLocale);
  const pick = await getPublishedPickByParam(pickId);
  if (!pick) {
    return {
      title: 'Match Proof Not Found — SALMO',
      description: 'Cryptographically sealed football market efficiency ledger.',
      robots: { index: false, follow: false },
    };
  }
  const canonicalSlug = buildMatchSlug(pick);
  if (pick.settlement_status === 'PENDING' && !isPublicOpenAccess()) return buildLocalizedMetadata({
    locale, pathSuffix: `/match/${canonicalSlug}`,
    title: `${pick.home_team} vs ${pick.away_team} — SALMO`,
    description: `${pick.league_name} · Quantitative football market analytics · 18+`,
  });
  const title = `${pick.home_team} vs ${pick.away_team} (${formatMarketSelection(pick.market, locale, pick.selection, pick.line)}) — SHA-256 Proof · SALMO`;
  const description = `Pre-kickoff SHA-256 sealed ${pick.league_name} efficiency proof: Sharp Fair ${Number(
    pick.sharp_fair_odds
  ).toFixed(2)} vs ${pick.best_bookmaker} ${Number(pick.best_odds).toFixed(2)} (+${Number(
    pick.ev_pct
  ).toFixed(2)}% EV, 1.00 U flat stake).`;

  return buildLocalizedMetadata({
    locale,
    pathSuffix: `/match/${canonicalSlug}`,
    title,
    description,
  });
}

export default async function LocalizedMatchProofPage({
  params,
}: {
  params: Promise<{ locale: string; pickId: string }>;
}) {
  const { locale: rawLocale, pickId } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const pick = await getPublishedPickByParam(pickId);

  if (!pick) {
    notFound();
  }

  const canonicalSlug = buildMatchSlug(pick);
  const leagueMeta = findLeagueBySlugOrCode(pick.league_code);
  const kickoffFormatted = new Intl.DateTimeFormat('en-GB', {
    dateStyle: 'medium',
    timeStyle: 'short',
    timeZone: 'UTC',
  }).format(new Date(pick.kickoff_utc));

  if (!(await canReadPending(pick))) return (
    <section className="space-y-5">
      <p><span translate="no" className="notranslate">{pick.league_name}</span> · {kickoffFormatted} UTC</p>
      <h1 className="font-display text-3xl font-bold"><span translate="no" className="notranslate">{pick.home_team}</span> vs <span translate="no" className="notranslate">{pick.away_team}</span></h1>
      <p className="font-quant text-[var(--quant-positive)]"><span translate="no" className="notranslate">{Number(pick.ev_pct) >= 0 ? '+' : ''}</span><span translate="no" className="notranslate">{Number(pick.ev_pct).toFixed(2)}</span>% EV</p>
      <UnlockCard locale={locale} dict={dict} />
    </section>
  );
  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: dict.nav.ledger, url: `${SITE_ORIGIN}/${locale}/ledger` },
    ...(leagueMeta
      ? [{ name: leagueMeta.name, url: `${SITE_ORIGIN}/${locale}/leagues/${leagueMeta.slug}` }]
      : []),
    { name: `${pick.home_team} vs ${pick.away_team}`, url: `${SITE_ORIGIN}/${locale}/match/${canonicalSlug}` },
  ]);

  const sportsEvent = buildSportsEventJsonLd({
    locale,
    slug: canonicalSlug,
    homeTeam: pick.home_team,
    awayTeam: pick.away_team,
    leagueName: pick.league_name,
    kickoffUtc: pick.kickoff_utc,
    settled: pick.settlement_status !== 'PENDING',
  });

  return (
    <div className="space-y-8">
      <JsonLd data={breadcrumbs} />
      <JsonLd data={sportsEvent} />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href={`/${locale}/ledger`}
          className="inline-flex items-center gap-1.5 font-quant text-xs font-semibold text-[var(--text-secondary)] hover:text-[var(--accent-terracotta)]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          {dict.matchPage.backToLedger}
        </Link>

        {leagueMeta && (
          <Link
            href={`/${locale}/leagues/${leagueMeta.slug}`}
            className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3.5 py-1 font-quant text-xs font-medium text-[var(--text-primary)] hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
          >
            {dict.matchPage.backToLeague}: {leagueMeta.name} ({leagueMeta.code}) →
          </Link>
        )}
      </div>

      <header className="flex flex-col gap-4 border-b border-[var(--border-hairline)] pb-6 md:flex-row md:items-end md:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
              {dict.matchPage.eyebrow} · <span translate="no" className="notranslate">{pick.league_code}</span> · <span translate="no" className="notranslate">{pick.league_name}</span>
            </p>
            {isPocketPilotWatchlist(pick.league_code, pick.market) && (
              <span
                data-badge="pilot-track-record"
                className="rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2.5 py-0.5 font-quant text-[10px] font-semibold uppercase text-[var(--accent-terracotta)]"
              >
                {pilotTrackRecordLabel(locale)}
              </span>
            )}
          </div>
          <h1 className="font-display mt-2 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
            <span translate="no" className="notranslate">{pick.home_team}</span> <span className="font-normal text-[var(--text-tertiary)]">vs</span>{' '}
            <span translate="no" className="notranslate">{pick.away_team}</span>
          </h1>
          <p className="font-quant mt-2 text-xs text-[var(--text-secondary)]">
            Kickoff: {kickoffFormatted} UTC · {pick.regime.replaceAll('_', ' ')} · Tier:{' '}
            {pick.confidence_tier.replaceAll('_', ' ')}
          </p>
        </div>

        <div className="inline-flex items-center gap-2 self-start rounded-full border border-[var(--semantic-edge)] bg-[var(--semantic-edge-soft)] px-3.5 py-1.5 font-quant text-xs font-semibold text-[var(--semantic-edge)] md:self-auto">
          <ShieldCheck className="h-3.5 w-3.5" />
          {pick.settlement_status} · <span translate="no" className="notranslate">{pick.seal_hash.slice(0, 12)}</span>
        </div>
      </header>

      <MatchProofClient pick={pick} dict={dict} locale={locale} />

      <LeadCaptureCard
        locale={locale}
        dict={dict}
        sourcePath={`/${locale}/match/${canonicalSlug}`}
        intent="weekly_digest"
        compact
      />
    </div>
  );
}
