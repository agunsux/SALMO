import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, Scale, ShieldCheck } from 'lucide-react';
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
    pathSuffix: '/compare',
    title: `${dict.phase13a.compareHubTitle} — SALMO`,
    description: dict.phase13a.compareHubSubtitle,
  });
}

const TIPSTER_COMPARISON = [
  ['Pre-Kickoff Immutability', 'SHA-256 chain seal logged strictly before kickoff (append-only DB trigger)', 'Editable posts, private groups, or deleted losing entries'],
  ['Closing-Line Proof (CLV)', 'Unblended Pinnacle (PIN) & Betfair Exchange (BFE) CLV with 95% CI', 'Rarely reported or blended informally without CI'],
  ['Probability Calibration', 'Brier score tracking across settled WIN/LOSS records', 'Hit-rate marketing or unverified screenshot streaks'],
  ['Market Pruning Discipline', 'O/U 2.5 disabled/legacy & BTTS shadow-only after OOS audit', 'High-volume multi-market spam to keep daily feed full'],
  ['Sportsbook Conflict', '0% affiliate commission · analytics only', 'Frequently funded by revenue-share affiliate signups'],
  ['Programmatic Access', 'Free read-only REST (/api/v1/*) & Remote MCP (/api/mcp)', 'Manual chat messages or closed PDF slips'],
] as const;

const API_COMPARISON = [
  ['Primary Output', 'Derived calibrated probabilities, Brier diagnostics & SHA-256 ledger proof', 'Raw third-party sportsbook quotes & odds tickers'],
  ['Redistribution Posture', 'Clean-room derived intelligence (zero raw bookmaker odds resale)', 'Typically requires vendor redistribution licensing for raw quotes'],
  ['Benchmark Structure', 'Unblended Pinnacle & Betfair Exchange closing CLV (blended: false)', 'Raw snapshot feeds requiring custom de-vig & dedupe pipelines'],
  ['AI Agent / MCP Readiness', 'Native stateless Streamable HTTP MCP (/api/mcp) & llms.txt', 'Requires custom wrapper adapters & key management'],
  ['Stack Relationship', 'Complementary probability & calibration oracle layer', 'Upstream raw price ingestion layer'],
] as const;

export default async function LocalizedComparePage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const t = dict.phase13a;

  const breadcrumbs = buildBreadcrumbJsonLd([
    { name: 'SALMO', url: `${SITE_ORIGIN}/${locale}` },
    { name: t.compareHubTitle, url: `${SITE_ORIGIN}/${locale}/compare` },
  ]);

  return (
    <div className="mx-auto max-w-5xl space-y-12">
      <JsonLd data={breadcrumbs} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <Scale className="h-3.5 w-3.5" aria-hidden="true" />
          {t.compareHubEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.compareHubTitle}
        </h1>
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.compareHubSubtitle}
        </p>
      </header>

      {/* Comparison 1: SALMO vs Traditional Tipsters */}
      <section className="space-y-4">
        <div>
          <p className="font-quant text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--quant-positive)]">
            Comparison 01
          </p>
          <h2 className="font-display mt-1 text-2xl font-bold text-[var(--text-primary)]">
            Quantitative Calibration Engine (SALMO) vs Traditional Sports Tipsters
          </h2>
        </div>

        <div className="overflow-x-auto rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]">
          <table className="w-full min-w-[600px] text-left text-xs sm:text-sm">
            <thead className="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] font-quant text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
              <tr>
                <th scope="col" className="px-4 py-3.5">Dimension</th>
                <th scope="col" className="px-4 py-3.5 text-[var(--quant-positive)]">SALMO Engine</th>
                <th scope="col" className="px-4 py-3.5">Traditional Tipsters</th>
              </tr>
            </thead>
            <tbody>
              {TIPSTER_COMPARISON.map(([dim, salmo, other]) => (
                <tr key={dim} className="border-t border-[var(--border-hairline)]">
                  <td className="px-4 py-3.5 font-semibold text-[var(--text-primary)]">{dim}</td>
                  <td className="px-4 py-3.5 text-[var(--text-primary)]">{salmo}</td>
                  <td className="px-4 py-3.5 text-[var(--text-secondary)]">{other}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Comparison 2: Derived Calibration API vs Raw Odds APIs */}
      <section className="space-y-4">
        <div>
          <p className="font-quant text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
            Comparison 02
          </p>
          <h2 className="font-display mt-1 text-2xl font-bold text-[var(--text-primary)]">
            Derived Quantitative Calibration API (SALMO) vs Raw Bookmaker Odds APIs
          </h2>
        </div>

        <div className="overflow-x-auto rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]">
          <table className="w-full min-w-[600px] text-left text-xs sm:text-sm">
            <thead className="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] font-quant text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
              <tr>
                <th scope="col" className="px-4 py-3.5">Architecture Layer</th>
                <th scope="col" className="px-4 py-3.5 text-[var(--accent-terracotta)]">SALMO Derived API</th>
                <th scope="col" className="px-4 py-3.5">Raw Odds APIs</th>
              </tr>
            </thead>
            <tbody>
              {API_COMPARISON.map(([dim, salmo, other]) => (
                <tr key={dim} className="border-t border-[var(--border-hairline)]">
                  <td className="px-4 py-3.5 font-semibold text-[var(--text-primary)]">{dim}</td>
                  <td className="px-4 py-3.5 text-[var(--text-primary)]">{salmo}</td>
                  <td className="px-4 py-3.5 text-[var(--text-secondary)]">{other}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Clean CTAs */}
      <section className="bento-subtle flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <p className="inline-flex items-center gap-2 font-quant text-xs font-semibold text-[var(--quant-positive)]">
            <ShieldCheck className="h-4 w-4" aria-hidden="true" />
            Verify directly before integrating
          </p>
          <p className="text-sm text-[var(--text-secondary)]">
            Inspect live aggregate proof, public SHA-256 ledger rows, or connect via MCP in 60 seconds.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            href={`/${locale}/ledger`}
            className="inline-flex items-center gap-1.5 rounded-full bg-[var(--accent-terracotta)] px-5 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)]"
          >
            {dict.nav.ledger}
            <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
          <Link
            href={`/${locale}/quickstart`}
            className="inline-flex items-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-5 py-2.5 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            {t.footerQuickstart}
          </Link>
          <Link
            href="/en/mcp"
            className="inline-flex items-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-5 py-2.5 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            {t.footerMcpServer}
          </Link>
          <a
            href="/openapi.json"
            className="inline-flex items-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-5 py-2.5 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            OpenAPI 3.1 ↗
          </a>
        </div>
      </section>
    </div>
  );
}
