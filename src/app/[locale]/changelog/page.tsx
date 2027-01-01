import type { Metadata } from 'next';
import Link from 'next/link';
import { GitCommitHorizontal } from 'lucide-react';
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
    pathSuffix: '/changelog',
    title: `${dict.phase13a.changelogTitle} — SALMO`,
    description: dict.phase13a.changelogSubtitle,
  });
}

type TagCategory = 'API / MCP' | 'Quant Discipline' | 'Reliability' | 'UX / Compliance';

interface ChangelogEntry {
  date: string;
  tag: TagCategory;
  commit: string;
  title: string;
  summary: string;
}

const ENTRIES: ReadonlyArray<ChangelogEntry> = [
  {
    date: '2027-01-02',
    tag: 'Quant Discipline',
    commit: 'da7fe44',
    title: 'Cross-Provider Radar Seal Matching & Edge-Compression Guard',
    summary:
      'Resolved cross-provider canonical club matching between live Radar snapshots and pre-kickoff sealed picks using sealed_at precedence and an explicit edge-compression indicator when current market fair value tightens.',
  },
  {
    date: '2027-01-02',
    tag: 'Reliability',
    commit: '53b9fc0',
    title: '5-Point Active Fair-Price Radar & Snapshot Freshness',
    summary:
      'Upgraded Fair-Price Radar to surface 4-tier playable monitoring states, snapshot age warnings, and weekend freshness scheduling while preserving zero raw third-party bookmaker tables.',
  },
  {
    date: '2027-01-01',
    tag: 'API / MCP',
    commit: 'a4d14a1 · 580082f',
    title: 'Global MCP Discovery Pack, Explicit 405 & Shadow-Free Sitemap',
    summary:
      'Published /.well-known/mcp.json, llms-full.txt, and /en/mcp setup documentation; added explicit HTTP 405 handlers with Allow headers on /api/mcp; and restricted sitemap league hubs strictly to the 8 publicly published leagues.',
  },
  {
    date: '2026-12-30',
    tag: 'Reliability',
    commit: 'c7450c3',
    title: 'Self-Hosted Local Variable Fonts (Zero External Google Fonts)',
    summary:
      'Migrated Inter, Plus Jakarta Sans, and JetBrains Mono to next/font/local variable WOFF2 assets bundled inside the repository to eliminate CI network flakes and external font requests.',
  },
  {
    date: '2026-12-29',
    tag: 'Quant Discipline',
    commit: '7f57189',
    title: 'Unblended Per-Market KPI Breakdown Across 10 Locales',
    summary:
      'Added disaggregated Moneyline, gated Asian Handicap, and legacy Over/Under KPI audit tables on the public ledger with statistical power thresholds and exact n/N coverage.',
  },
  {
    date: '2026-12-28',
    tag: 'API / MCP',
    commit: '5cd80b2 · c803224',
    title: 'Sanitized Public v1 Discovery API, OpenAPI 3.1 & Rate Limiting',
    summary:
      'Launched /api/v1/proof, /api/v1/leagues, and /api/v1/overview under schema_version 1.0 with OpenAPI 3.1 specifications, CORS read access, 60 req/min/IP rate limiting (HTTP 429 + Retry-After), and UTC freshness headers.',
  },
  {
    date: '2026-12-28',
    tag: 'Quant Discipline',
    commit: '8fec0a4 · 8786f11',
    title: 'Branch B Market Pruning & Automatic Latest Pick Wave Highlight',
    summary:
      'Maintained strict active scope on Moneyline 1X2 and gated Asian Handicap (O/U 2.5 disabled/legacy; BTTS shadow-only) following out-of-sample walk-forward audits, and added automatic 30-minute Latest Pick wave grouping.',
  },
  {
    date: '2026-12-27',
    tag: 'UX / Compliance',
    commit: '7146c95 · fcc12a3',
    title: 'Anti-Double-Count CLV Audit, 95% CI & Institutional Positioning',
    summary:
      'Published anti-double-count unique pick CLV coverage reconciliation (double_count_delta = 0), empirical 95% confidence intervals on ROI and CLV, and strict Football vs Tennis Beta vertical isolation.',
  },
  {
    date: '2026-12-20',
    tag: 'Quant Discipline',
    commit: '910ffb9 · a2fbf15',
    title: 'Unblended Pinnacle vs Betfair Exchange Closing CLV Architecture',
    summary:
      'Established separate append-only Primary Pinnacle (PIN) and Secondary Betfair Exchange (BFE) closing-line benchmarks (blended: false) paired with pre-kickoff SHA-256 chain sealing.',
  },
];

function tagClass(tag: TagCategory): string {
  switch (tag) {
    case 'API / MCP':
      return 'border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]';
    case 'Quant Discipline':
      return 'border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]';
    case 'Reliability':
      return 'border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--text-primary)]';
    case 'UX / Compliance':
      return 'border-[var(--quant-warning-border)] bg-[var(--quant-warning-soft)] text-[var(--quant-warning)]';
  }
}

export default async function LocalizedChangelogPage({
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
    { name: t.changelogTitle, url: `${SITE_ORIGIN}/${locale}/changelog` },
  ]);

  return (
    <div className="mx-auto max-w-4xl space-y-10">
      <JsonLd data={breadcrumbs} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <GitCommitHorizontal className="h-3.5 w-3.5" aria-hidden="true" />
          {t.changelogEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.changelogTitle}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.changelogSubtitle}
        </p>
      </header>

      <ol className="space-y-4">
        {ENTRIES.map((entry) => (
          <li key={`${entry.date}-${entry.commit}`} className="bento-card p-5 sm:p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <time className="font-quant text-xs font-semibold text-[var(--text-primary)]">
                  {entry.date}
                </time>
                <span
                  className={`rounded-full border px-2.5 py-0.5 font-quant text-[10px] font-bold uppercase tracking-wider ${tagClass(entry.tag)}`}
                >
                  {entry.tag}
                </span>
              </div>
              <span translate="no" className="notranslate font-quant text-[11px] text-[var(--text-tertiary)]">
                commit {entry.commit}
              </span>
            </div>
            <h2 className="font-display mt-3 text-lg font-bold text-[var(--text-primary)]">
              {entry.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
              {entry.summary}
            </p>
          </li>
        ))}
      </ol>

      <nav className="bento-subtle flex flex-wrap gap-x-5 gap-y-2 p-5 font-quant text-xs font-semibold text-[var(--accent-terracotta)]">
        <Link href={`/${locale}/status`} className="hover:underline">{t.footerStatus} →</Link>
        <Link href={`/${locale}/quickstart`} className="hover:underline">{t.footerQuickstart} →</Link>
        <Link href={`/${locale}/coverage`} className="hover:underline">{t.colCoverage} →</Link>
        <Link href={`/${locale}/ledger`} className="hover:underline">{dict.nav.ledger} →</Link>
      </nav>
    </div>
  );
}
