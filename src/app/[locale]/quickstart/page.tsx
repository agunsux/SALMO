import type { Metadata } from 'next';
import Link from 'next/link';
import { Lock, ShieldCheck, Terminal } from 'lucide-react';
import { APP_LOCALES, getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildBreadcrumbJsonLd, buildLocalizedMetadata, SITE_ORIGIN } from '@/lib/seo/metadata';
import { JsonLd } from '@/components/seo/JsonLd';
import { QuickstartSnippets } from '@/components/editorial/QuickstartSnippets';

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
    pathSuffix: '/quickstart',
    title: `${dict.phase13a.quickstartTitle} — SALMO`,
    description: dict.phase13a.quickstartSubtitle,
  });
}

const ENDPOINTS = [
  { method: 'GET', path: '/api/v1/proof', cache: 's-maxage=60, swr=300', status: 'Live · $0/call' },
  { method: 'GET', path: '/api/v1/leagues', cache: 's-maxage=300, swr=300', status: 'Live · $0/call' },
  { method: 'GET', path: '/api/v1/overview', cache: 's-maxage=300, swr=300', status: 'Live · $0/call' },
  { method: 'POST', path: '/api/mcp', cache: 'no-store', status: 'Live · JSON-RPC 2.0' },
  { method: 'GET', path: '/api/v1/signals', cache: 'private, no-store', status: 'Gate-Locked · 503' },
] as const;

export default async function LocalizedQuickstartPage({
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
    { name: t.quickstartTitle, url: `${SITE_ORIGIN}/${locale}/quickstart` },
  ]);

  return (
    <div className="mx-auto max-w-4xl space-y-10">
      <JsonLd data={breadcrumbs} />

      <header className="border-b border-[var(--border-hairline)] pb-6">
        <p className="inline-flex items-center gap-2 font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
          <Terminal className="h-3.5 w-3.5" aria-hidden="true" />
          {t.quickstartEyebrow}
        </p>
        <h1 className="font-display mt-2.5 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
          {t.quickstartTitle}
        </h1>
        <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[var(--text-secondary)]">
          {t.quickstartSubtitle}
        </p>
      </header>

      <QuickstartSnippets />

      <section className="space-y-4">
        <h2 className="font-display text-xl font-bold text-[var(--text-primary)]">
          Endpoints, Rate Limits &amp; Caching
        </h2>
        <div className="overflow-x-auto rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]">
          <table className="w-full min-w-[540px] text-left text-xs">
            <thead className="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] font-quant uppercase tracking-wider text-[var(--text-secondary)]">
              <tr>
                <th scope="col" className="px-4 py-3">Method</th>
                <th scope="col" className="px-4 py-3">Endpoint</th>
                <th scope="col" className="px-4 py-3">Cache-Control</th>
                <th scope="col" className="px-4 py-3">Access</th>
              </tr>
            </thead>
            <tbody>
              {ENDPOINTS.map((ep) => (
                <tr key={ep.path} className="border-t border-[var(--border-hairline)]">
                  <td className="px-4 py-3 font-quant font-semibold text-[var(--text-primary)]">
                    {ep.method}
                  </td>
                  <td className="px-4 py-3 font-quant text-[var(--accent-terracotta)]">
                    <code translate="no" className="notranslate">{ep.path}</code>
                  </td>
                  <td className="px-4 py-3 font-quant text-[var(--text-secondary)]">
                    {ep.cache}
                  </td>
                  <td className="px-4 py-3 font-quant text-[var(--text-primary)]">
                    {ep.status}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="bento-card p-5">
            <p className="inline-flex items-center gap-2 font-quant text-xs font-semibold text-[var(--quant-positive)]">
              <ShieldCheck className="h-4 w-4" aria-hidden="true" />
              Rate Limits &amp; Discovery Tier
            </p>
            <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
              Public read-only discovery endpoints operate at <strong>$0/call</strong> with a limit of{' '}
              <strong>60 requests/minute per IP</strong>. Exceeding the limit returns{' '}
              <code className="font-quant">HTTP 429</code> with a <code className="font-quant">Retry-After</code>{' '}
              header and <code className="font-quant">Cache-Control: no-store</code>.
            </p>
          </div>
          <div className="bento-card p-5">
            <p className="inline-flex items-center gap-2 font-quant text-xs font-semibold text-[var(--quant-warning)]">
              <Lock className="h-4 w-4" aria-hidden="true" />
              Validation Gate on Live Signals
            </p>
            <p className="mt-2 text-xs leading-relaxed text-[var(--text-secondary)]">
              <code className="font-quant">GET /api/v1/signals</code> remains gate-locked returning{' '}
              <strong>HTTP 503</strong> (<code className="font-quant">private, no-store</code>) during the
              150–200 settled picks public validation phase. Zero raw third-party bookmaker odds are redistributed.
            </p>
          </div>
        </div>
      </section>

      <nav
        aria-label="Developer discovery links"
        className="bento-subtle flex flex-wrap gap-x-5 gap-y-2.5 p-5 font-quant text-xs font-semibold text-[var(--accent-terracotta)]"
      >
        <a href="/openapi.json" className="hover:underline">OpenAPI 3.1 ↗</a>
        <a href="/llms.txt" className="hover:underline">llms.txt ↗</a>
        <a href="/llms-full.txt" className="hover:underline">llms-full.txt ↗</a>
        <a href="/.well-known/mcp.json" className="hover:underline">/.well-known/mcp.json ↗</a>
        <Link href={`/${locale}/api-docs`} className="hover:underline">{t.footerApiDocs} →</Link>
        <Link href="/en/mcp" className="hover:underline">{t.footerMcpServer} →</Link>
        <Link href={`/${locale}/status`} className="hover:underline">{t.footerStatus} →</Link>
        <Link href={`/${locale}/acceptable-use`} className="hover:underline">{t.footerAcceptableUse} →</Link>
      </nav>
    </div>
  );
}
