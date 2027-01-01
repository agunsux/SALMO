import type { Metadata } from 'next';
import Link from 'next/link';
import { Activity, CheckCircle2, Lock, ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { PUBLIC_PUBLISHED_LEAGUES } from '@/lib/leagues/leagueCatalog';
import { getUpcomingFairPriceFixtures } from '@/lib/ledger/fairPriceQueries';
import { getSafeLedgerBundle } from '@/lib/ledger/safeLedgerData';
import { publicLiveProof } from '@/lib/mcp/salmoMcp';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';

export const revalidate = 60;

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
    pathSuffix: '/status',
    title: `${dict.phase13a.statusTitle} — SALMO`,
    description: dict.phase13a.statusSubtitle,
  });
}

function formatUtc(iso: string | null | undefined): string {
  if (!iso) return 'Unavailable';
  const ms = Date.parse(iso);
  if (!Number.isFinite(ms)) return 'Unavailable';
  return `${new Intl.DateTimeFormat('en-GB', {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'UTC',
  }).format(new Date(ms))} UTC`;
}

function formatPctRatio(ratio: number | null | undefined): string {
  if (typeof ratio !== 'number' || !Number.isFinite(ratio)) return '—';
  return `${(ratio * 100).toFixed(1)}%`;
}

interface BenchmarkSnapshot {
  matched_count: number | null;
  settled_count: number | null;
  coverage_ratio: number | null;
}

function extractBenchmark(raw: unknown): BenchmarkSnapshot {
  if (!raw || typeof raw !== 'object') {
    return { matched_count: null, settled_count: null, coverage_ratio: null };
  }
  const obj = raw as Record<string, unknown>;
  return {
    matched_count: typeof obj.matched_count === 'number' ? obj.matched_count : null,
    settled_count: typeof obj.settled_count === 'number' ? obj.settled_count : null,
    coverage_ratio: typeof obj.coverage_ratio === 'number' ? obj.coverage_ratio : null,
  };
}

export default async function LocalizedStatusPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const t = dict.phase13a;

  const [proof, bundle, radarFixtures] = await Promise.all([
    publicLiveProof().catch(() => null),
    getSafeLedgerBundle().catch(() => null),
    getUpcomingFairPriceFixtures().catch(() => []),
  ]);

  const settledCount = typeof proof?.settled_picks === 'number'
    ? proof.settled_picks
    : bundle?.overall.total_settled_bets ?? null;
  const latestSealedAtUtc = bundle?.latestSealedAtUtc ?? null;
  const latestSettledAtUtc = bundle?.settledRows[0]?.settled_at ?? null;
  const latestRadarUpdatedAt = radarFixtures.reduce<string | null>((max, fx) => {
    if (!fx.updated_at) return max;
    if (!max || Date.parse(fx.updated_at) > Date.parse(max)) return fx.updated_at;
    return max;
  }, null);

  const pin = extractBenchmark(proof?.primary_pinnacle_clv);
  const bfe = extractBenchmark(proof?.secondary_bfe_clv);
  const chainAudit = proof?.chain_seal_audit && typeof proof.chain_seal_audit === 'object'
    ? (proof.chain_seal_audit as Record<string, { batches: number | null; picks: number | null }>)
    : null;
  const preKickoffPicks = chainAudit?.pre_kickoff?.picks ?? null;
  const coreCount = PUBLIC_PUBLISHED_LEAGUES.filter((l) => l.policyTier === 'GO').length;
  const pilotCount = PUBLIC_PUBLISHED_LEAGUES.filter((l) => l.policyTier === 'PILOT_WATCHLIST').length;

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: t.statusTitle, url: `${SITE_ORIGIN}/${locale}/status` },
  ]);

  const apiRows = [
    { path: '/api/v1/proof', method: 'GET', state: proof ? 'Operational' : 'Degraded', tier: 'Read-Only Free Tier', tone: proof ? 'ok' : 'warn' },
    { path: '/api/v1/leagues', method: 'GET', state: 'Operational', tier: 'Read-Only Free Tier', tone: 'ok' },
    { path: '/api/v1/overview', method: 'GET', state: 'Operational', tier: 'Read-Only Free Tier', tone: 'ok' },
    { path: '/api/mcp', method: 'POST', state: 'Operational', tier: 'JSON-RPC 2.0 · Read-Only', tone: 'ok' },
    { path: '/openapi.json', method: 'GET', state: 'Operational', tier: 'OpenAPI 3.1 Spec', tone: 'ok' },
    { path: '/api/v1/signals', method: 'GET', state: 'Gate-Locked 503', tier: 'Validation Phase (150–200)', tone: 'lock' },
  ] as const;

  const progressPct = settledCount !== null ? Math.min(100, Math.round((settledCount / 150) * 100)) : null;

  return (
    <div className="mx-auto max-w-4xl space-y-10">
      <JsonLd data={breadcrumbs} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--quant-positive)]">
          <Activity className="h-3.5 w-3.5" aria-hidden="true" />
          {t.statusEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.statusTitle}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.statusSubtitle}
        </p>
      </header>

      {/* Live Freshness & Validation Gate Cards */}
      <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="bento-card p-5">
          <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
            Validation Progress
          </p>
          <p translate="no" className="notranslate font-quant mt-1.5 text-2xl font-bold text-[var(--text-primary)]">
            {settledCount !== null ? `${settledCount} / 150–200` : '—'}
          </p>
          <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
            <div
              className="h-full rounded-full bg-[var(--quant-positive)]"
              style={{ width: `${progressPct ?? 0}%` }}
            />
          </div>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
            Latest Radar Snapshot
          </p>
          <p translate="no" className="notranslate font-quant mt-1.5 text-xs font-bold text-[var(--text-primary)]">
            {formatUtc(latestRadarUpdatedAt)}
          </p>
          <p className="mt-1 font-quant text-[11px] text-[var(--text-secondary)]">
            {radarFixtures.length} fixtures monitored
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
            Latest Pre-Kickoff Seal
          </p>
          <p translate="no" className="notranslate font-quant mt-1.5 text-xs font-bold text-[var(--text-primary)]">
            {formatUtc(latestSealedAtUtc)}
          </p>
          <p className="mt-1 font-quant text-[11px] text-[var(--quant-positive)]">
            {preKickoffPicks !== null ? `${preKickoffPicks} pre-kickoff verified` : 'SHA-256 append-only'}
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
            Latest Settled Pick
          </p>
          <p translate="no" className="notranslate font-quant mt-1.5 text-xs font-bold text-[var(--text-primary)]">
            {formatUtc(latestSettledAtUtc)}
          </p>
          <p className="mt-1 font-quant text-[11px] text-[var(--text-secondary)]">
            {bundle?.ledgerAvailable ? 'Ledger reachable' : 'Read-only fallback'}
          </p>
        </div>
      </section>

      {/* Public API & Discovery Endpoints */}
      <section className="space-y-4">
        <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">
          Public API &amp; Discovery Endpoints
        </h2>
        <div className="overflow-x-auto rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]">
          <table className="w-full min-w-[540px] text-left text-xs">
            <thead className="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] font-quant uppercase tracking-wider text-[var(--text-secondary)]">
              <tr>
                <th scope="col" className="px-4 py-3">Endpoint</th>
                <th scope="col" className="px-4 py-3">Method</th>
                <th scope="col" className="px-4 py-3">Status</th>
                <th scope="col" className="px-4 py-3">Mode</th>
              </tr>
            </thead>
            <tbody>
              {apiRows.map((row) => (
                <tr key={row.path} className="border-t border-[var(--border-hairline)]">
                  <td className="px-4 py-3 font-quant text-[var(--accent-terracotta)]">
                    <code translate="no" className="notranslate">{row.path}</code>
                  </td>
                  <td className="px-4 py-3 font-quant font-semibold text-[var(--text-primary)]">
                    {row.method}
                  </td>
                  <td className="px-4 py-3">
                    {row.tone === 'ok' && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[var(--quant-positive-soft)] px-2.5 py-0.5 font-quant text-[11px] font-semibold text-[var(--quant-positive)]">
                        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        {row.state}
                      </span>
                    )}
                    {row.tone === 'warn' && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[var(--quant-warning-soft)] px-2.5 py-0.5 font-quant text-[11px] font-semibold text-[var(--quant-warning)]">
                        {row.state}
                      </span>
                    )}
                    {row.tone === 'lock' && (
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[var(--bg-subtle)] px-2.5 py-0.5 font-quant text-[11px] font-semibold text-[var(--text-secondary)]">
                        <Lock className="h-3 w-3" aria-hidden="true" />
                        {row.state}
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 font-quant text-[var(--text-secondary)]">{row.tier}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Active Public Scope & Unblended Coverage */}
      <section className="grid gap-4 sm:grid-cols-3">
        <div className="bento-card p-5">
          <p className="inline-flex items-center gap-1.5 font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
            <ShieldCheck className="h-3.5 w-3.5 text-[var(--quant-positive)]" aria-hidden="true" />
            Active Public Scope
          </p>
          <p className="font-display mt-2 text-lg font-bold text-[var(--text-primary)]">
            {PUBLIC_PUBLISHED_LEAGUES.length} Active Leagues
          </p>
          <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">
            {coreCount} Core GO + {pilotCount} Pilot · Moneyline (1X2) &amp; Gated Asian Handicap.
            O/U 2.5 disabled/legacy; BTTS shadow-only.
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
            Primary PIN Coverage
          </p>
          <p translate="no" className="notranslate font-quant mt-2 text-lg font-bold text-[var(--text-primary)]">
            {formatPctRatio(pin.coverage_ratio)}
          </p>
          <p className="mt-1 font-quant text-[11px] text-[var(--text-secondary)]">
            {pin.matched_count ?? '—'} / {pin.settled_count ?? '—'} settled · blended: false
          </p>
        </div>

        <div className="bento-card p-5">
          <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
            Secondary BFE Coverage
          </p>
          <p translate="no" className="notranslate font-quant mt-2 text-lg font-bold text-[var(--text-primary)]">
            {formatPctRatio(bfe.coverage_ratio)}
          </p>
          <p className="mt-1 font-quant text-[11px] text-[var(--text-secondary)]">
            {bfe.matched_count ?? '—'} / {bfe.settled_count ?? '—'} settled · blended: false
          </p>
        </div>
      </section>

      <nav className="bento-subtle flex flex-wrap gap-x-5 gap-y-2 p-5 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
        <Link href={`/${locale}/ledger`} className="hover:underline">{dict.nav.ledger} →</Link>
        <Link href={`/${locale}/coverage`} className="hover:underline">{t.colCoverage} →</Link>
        <Link href={`/${locale}/changelog`} className="hover:underline">{t.footerChangelog} →</Link>
        <Link href={`/${locale}/quickstart`} className="hover:underline">{t.footerQuickstart} →</Link>
        <Link href="/api/v1/proof" className="hover:underline">/api/v1/proof ↗</Link>
      </nav>
    </div>
  );
}
