import { formatMarketLabel } from '@/lib/markets/marketLabels';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { softGate, isOpenPick, type LockedPick } from '@/lib/ledger/softGate';
import { isPublicOpenAccess } from '@/lib/ledger/openAccess';
import { currentMember } from '@/lib/auth/supabaseServer';
import { BlurredLockedPicksOverlay } from '@/components/editorial/MemberAccess';
import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowRight, ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import {
  ACTIVE_10_LEAGUES,
  findLeagueBySlugOrCode,
  getAuditPoliciesForLeague,
} from '@/lib/leagues/leagueCatalog';
import { getSafeUpcomingPicks } from '@/lib/ledger/safeLedgerData';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';
import { EditorialPicksView } from '@/components/editorial/EditorialPicksView';

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string; leagueCode: string }>;
}): Promise<Metadata> {
  const { locale: rawLocale, leagueCode } = await params;
  const locale = normalizeLocale(rawLocale);
  const league = findLeagueBySlugOrCode(leagueCode);
  if (!league) {
    return buildLocalizedMetadata({
      locale,
      pathSuffix: '/leagues/serie-a',
      title: 'League Hub — SALMO',
      description: 'Quantitative football league market efficiency analytics.',
    });
  }
  return buildLocalizedMetadata({
    locale,
    pathSuffix: `/leagues/${league.slug}`,
    title: `${league.name} (${league.country}) +EV Predictions & Market Efficiency — SALMO`,
    description: `${league.efficiencyNote} ${league.policyTier === 'PILOT_WATCHLIST'
      ? 'Public pilot: prematch Moneyline only, sealed with SHA-256.'
      : 'Prematch Moneyline, quarter-line Asian Handicap, and Asian Goal Lines sealed with SHA-256.'}`,
  });
}

function statusPillClasses(status: string): string {
  if (status === 'GO') {
    return 'bg-[var(--semantic-edge-soft)] text-[var(--semantic-edge)]';
  }
  if (status === 'PILOT_WATCHLIST') {
    return 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]';
  }
  return 'bg-[var(--bg-subtle)] text-[var(--text-muted)]';
}

function policyTierBadge(tier: string, locale: string): { label: string; cls: string } {
  if (tier === 'GO') {
    return {
      label: locale === 'id' ? 'CORE GO · LIVE' : 'CORE GO · LIVE',
      cls: 'bg-[var(--semantic-edge-soft)] text-[var(--semantic-edge)] border border-[var(--semantic-edge)]/25',
    };
  }
  if (tier === 'PILOT_WATCHLIST') {
    return {
      label: pilotTrackRecordLabel(locale).toLocaleUpperCase(locale),
      cls: 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)] border border-[var(--accent-terracotta-border)]',
    };
  }
  if (tier === 'SHADOW') {
    return {
      label: locale === 'id' ? 'SHADOW · OBSERVASI PRIVAT' : 'SHADOW · PRIVATE OBSERVATION',
      cls: 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] border border-[var(--border-hairline)]',
    };
  }
  return {
    label: locale === 'id' ? 'ARSIP · TIDAK DI-SCAN' : 'ARCHIVED · NOT SCANNED',
    cls: 'bg-[var(--bg-subtle)] text-[var(--text-muted)] border border-[var(--border-hairline)]',
  };
}

export const dynamic = 'force-dynamic';

export default async function LocalizedLeagueHubPage({
  params,
}: {
  params: Promise<{ locale: string; leagueCode: string }>;
}) {
  const { locale: rawLocale, leagueCode } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const league = findLeagueBySlugOrCode(leagueCode);
  if (!league) {
    notFound();
  }

  const openAccess = isPublicOpenAccess();
  const [rawUpcoming, member] = await Promise.all([
    getSafeUpcomingPicks(),
    openAccess ? Promise.resolve(null) : currentMember(),
  ]);
  const fullAccess = openAccess || Boolean(member);
  const gatedAll = softGate(rawUpcoming, fullAccess);
  const leagueGated = gatedAll.filter(
    (p) => p.league_code.toUpperCase() === league.code.toUpperCase()
  );
  const leaguePicks = leagueGated.filter(isOpenPick);
  const leagueLocked = leagueGated.filter((p): p is LockedPick => p.isLocked);
  const policies = getAuditPoliciesForLeague(league.code);

  const groupLabel =
    league.group === 'HIGH_DISPARITY'
      ? dict.leagues.groupHighDisparity
      : dict.leagues.groupPopular;
  const tierBadge = policyTierBadge(league.policyTier, locale);

  return (
    <div className="space-y-10">
      {/* League Hub Switcher Pills */}
      <nav aria-label="European leagues" className="flex flex-wrap items-center gap-2">
        {ACTIVE_10_LEAGUES.map((item) => {
          const active = item.slug === league.slug;
          return (
            <Link
              key={item.slug}
              href={`/${locale}/leagues/${item.slug}`}
              className={`rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? 'bg-[var(--accent-terracotta)] text-white'
                  : 'border border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:border-[var(--accent-terracotta)] hover:text-[var(--text-primary)]'
              }`}
            >
              {item.name}
              {item.policyTier === 'PILOT_WATCHLIST' && (
                <span
                  className={`ml-1.5 rounded px-1 py-0.5 font-quant text-[9px] font-bold uppercase ${
                    active
                      ? 'bg-white/20 text-white'
                      : 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]'
                  }`}
                >
                  PILOT
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* League Hero Card */}
      <header className="bento-card p-6 sm:p-8">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-3xl space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
                {dict.leagues.eyebrow}
              </span>
              <span className="rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 font-quant text-[10px] font-semibold text-[var(--text-secondary)]">
                {groupLabel}
              </span>
              <span
                data-badge={league.policyTier === 'PILOT_WATCHLIST' ? 'pilot-track-record' : 'league-policy-tier'}
                className={`rounded-full px-2.5 py-0.5 font-quant text-[10px] font-semibold uppercase ${tierBadge.cls}`}
              >
                {tierBadge.label}
              </span>
            </div>

            <h1 className="font-display text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
              {league.name}{' '}
              <span className="font-quant text-lg font-semibold text-[var(--text-muted)]">
                · {league.country} ({league.code})
              </span>
            </h1>

            <p className="text-sm leading-relaxed text-[var(--text-secondary)] sm:text-base">
              {league.efficiencyNote}
            </p>
            {league.policyTier === 'PILOT_WATCHLIST' && (
              <p className="rounded-lg border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3.5 py-2 font-quant text-xs text-[var(--accent-terracotta)]">
                {locale === 'id'
                  ? 'Status Pilot: Pick Moneyline dipublikasikan terbuka dengan segel SHA-256 untuk membangun rekam jejak forward nyata, terpisah secara transparan dari liga Core GO.'
                  : 'Pilot Status: Moneyline picks publish live with SHA-256 seals to build a transparent forward track record, clearly distinguished from Core GO leagues.'}
              </p>
            )}
          </div>

          <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
            <div className="bento-subtle px-3.5 py-2.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                HC EV Floor
              </div>
              <div className="font-quant mt-0.5 text-base font-bold text-[var(--accent-terracotta)]">
                +{league.minEvHcPct.toFixed(1)}%
              </div>
            </div>
            <div className="bento-subtle px-3.5 py-2.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                Std EV Floor
              </div>
              <div className="font-quant mt-0.5 text-base font-bold text-[var(--text-primary)]">
                +{league.minEvStdPct.toFixed(1)}%
              </div>
            </div>
            <div className="bento-subtle px-3.5 py-2.5">
              <div className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-muted)]">
                7d Sealed
              </div>
              <div className="font-quant mt-0.5 text-base font-bold text-[var(--semantic-edge)]">
                {leaguePicks.length}
              </div>
            </div>
          </div>
        </div>
      </header>

      {/* Upcoming Sealed Picks for This League */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-display text-2xl font-extrabold text-[var(--text-primary)]">
            {dict.leagues.upcomingTitle} · {league.name}
          </h2>
          <Link
            href={`/${locale}/picks`}
            className="inline-flex items-center gap-1 font-quant text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {dict.hook.viewAllPicks}
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <EditorialPicksView locale={locale} dict={dict} picks={leaguePicks} openAccess={fullAccess} />
        {leagueLocked.length > 0 && (
          <BlurredLockedPicksOverlay
            locale={locale}
            dict={dict}
            locked={leagueLocked}
            nextPath={`/${locale}/leagues/${league.slug}`}
          />
        )}
      </section>

      {/* 2023-2026 Walk-Forward Market Efficiency Profile from edgePolicyConfig.ts */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-2xl font-extrabold text-[var(--text-primary)]">
              {dict.leagues.auditTitle}
            </h2>
            <p className="mt-1 text-xs text-[var(--text-secondary)]">
              Direct output from Salmo&apos;s empirical 2021–2027 Supabase walk-forward archive (`edgePolicyConfig.ts`).
            </p>
          </div>
          <Link
            href={`/${locale}/ledger`}
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3.5 py-1.5 font-quant text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
          >
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--semantic-edge)]" />
            {dict.nav.ledger}
          </Link>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {policies.map((pol) => (
            <div key={`${pol.leagueCode}-${pol.market}`} className="bento-card p-5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-display text-lg font-bold text-[var(--text-primary)]">
                  {formatMarketLabel(pol.market, locale)}
                </span>
                <span
                  className={`rounded-full px-2.5 py-0.5 font-quant text-[10px] font-semibold uppercase ${statusPillClasses(
                    pol.status
                  )}`}
                >
                  {pol.status}
                </span>
              </div>

              <div className="mt-3 space-y-1.5 font-quant text-xs text-[var(--text-secondary)]">
                <div className="flex justify-between">
                  <span>OOS Yield</span>
                  <strong
                    className={
                      pol.oosFlatYieldPct > 0
                        ? 'text-[var(--semantic-edge)]'
                        : 'text-[var(--text-primary)]'
                    }
                  >
                    {pol.oosFlatYieldPct > 0 ? '+' : ''}
                    {pol.oosFlatYieldPct.toFixed(2)}%
                  </strong>
                </div>
                <div className="flex justify-between">
                  <span>OOS Mean CLV</span>
                  <strong className="text-[var(--text-primary)]">
                    {pol.oosMeanClvPct == null
                      ? '—'
                      : `${pol.oosMeanClvPct > 0 ? '+' : ''}${pol.oosMeanClvPct.toFixed(2)}%`}
                  </strong>
                </div>
                <div className="flex justify-between">
                  <span>OOS Bets</span>
                  <strong className="text-[var(--text-primary)]">{pol.oosBets}</strong>
                </div>
                <div className="flex justify-between">
                  <span>Min EV Gate</span>
                  <strong className="text-[var(--accent-terracotta)]">
                    +{pol.minEvPct.toFixed(1)}%
                  </strong>
                </div>
              </div>

              <div className="mt-3 border-t border-[var(--border-hairline)] pt-2.5 font-quant text-[10px] text-[var(--text-muted)]">
                {pol.recommendedStrategy} @ {pol.recommendedVenue}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
