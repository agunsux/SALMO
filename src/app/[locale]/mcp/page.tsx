import { notFound } from 'next/navigation';
import Link from 'next/link';
import CopySnippets from './snippets';

export default async function McpPage({ params }: { params: Promise<{ locale: string }> }) {
  if ((await params).locale !== 'en') notFound();
  return <article className="mx-auto max-w-5xl space-y-12 pb-12">
    <header className="border-b border-[var(--border-hairline)] pb-10">
      <p className="font-quant text-xs uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">SALMO / Agent interface / Read only</p>
      <h1 className="mt-5 max-w-4xl font-display text-4xl font-extrabold tracking-tight sm:text-6xl">Calibrated Football Probability Oracle for AI Agents &amp; Quant Builders</h1>
      <p className="mt-6 max-w-2xl leading-relaxed text-[var(--text-secondary)]">Statistical calibration metrics and a SHA-256 verified research ledger. Connect an agent or inspect the public evidence directly.</p>
      <p className="mt-6 border-l-2 border-[var(--accent-terracotta)] pl-4 text-sm text-[var(--text-secondary)]">Free read-only access ($0) during the 150–200 settled picks validation gate; direct B2B / paid tiers remain gated.</p>
    </header>
    <CopySnippets />
    <section className="border-t border-[var(--border-hairline)] pt-8">
      <h2 className="font-display text-2xl font-bold">Explore the evidence</h2>
      <p className="mt-3 text-sm leading-relaxed text-[var(--text-secondary)]">Eight public leagues. Moneyline and gated Asian Handicap. PIN and BFE CLV are reported separately, never blended. Research is not a guarantee of profit or ROI.</p>
      <nav aria-label="Developer resources" className="mt-5 flex flex-wrap gap-6 text-sm font-bold text-[var(--accent-terracotta)]">
        <Link href="/en/api-docs">API documentation ↗</Link><a href="/openapi.json">OpenAPI ↗</a><Link href="/en/ledger">Research ledger ↗</Link><a href="https://www.postman.com/salmodev">Postman workspace ↗</a>
      </nav>
    </section>
  </article>;
}
