import Link from 'next/link';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';

type Props = { params: Promise<{ locale: string }> };
export async function generateMetadata({ params }: Props) {
  const locale = normalizeLocale((await params).locale);
  const t = getDictionary(locale).apiDocs;
  return buildLocalizedMetadata({ locale, pathSuffix: '/api-docs', title: `${t.title} | SALMO`, description: t.overview });
}

export default async function ApiDocsPage({ params }: Props) {
  const locale = normalizeLocale((await params).locale);
  const t = getDictionary(locale).apiDocs;
  const endpoints = [
    ['GET', '/api/v1/proof', t.proof],
    ['GET', '/api/v1/leagues', t.leagues],
    ['GET', '/api/v1/overview', t.architecture],
    ['POST', '/api/mcp', t.mcp],
  ];
  return <article className="mx-auto max-w-5xl space-y-9 pb-8">
    <header className="border-b border-[var(--border-hairline)] pb-8">
      <p className="font-quant text-xs uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">SALMO / Developer reference / v1</p>
      <h1 className="mt-4 font-display text-4xl font-extrabold tracking-tight sm:text-5xl">{t.title}</h1>
      <p className="mt-5 max-w-3xl text-base leading-relaxed text-[var(--text-secondary)]">{t.overview}</p>
      <p className="mt-3 font-quant text-sm">$0/call · GET / OPTIONS · JSON · CORS *</p>
      <Link href="/openapi.json" download className="mt-6 inline-block rounded-lg bg-[var(--text-primary)] px-5 py-3 text-sm font-bold text-[var(--bg-surface)]">{t.download} ↗</Link>
    </header>
    <section className="bento-card space-y-3 border-l-2 border-l-[var(--accent-terracotta)] p-5">
      <h2 className="font-display text-2xl font-bold">{t.scopeTitle}</h2>
      <p className="text-sm leading-relaxed text-[var(--text-secondary)]">{t.scope}</p>
      <p className="font-quant text-xs">E0 · E1 · I1 · I2 · D1 · T1 / GO<br />E2 · E3 / Pilot · Building Track Record</p>
      <p className="text-sm leading-relaxed text-[var(--text-secondary)]">{t.markets}</p>
    </section>
    <section className="space-y-4">
      <h2 className="font-display text-2xl font-bold">{t.reference}</h2>
      <div className="overflow-x-auto rounded-lg border border-[var(--border-hairline)]">
        <table className="w-full text-left text-sm"><caption className="sr-only">{t.reference}</caption>
          <thead className="bg-[var(--bg-surface)]"><tr><th scope="col" className="p-4">HTTP</th><th scope="col" className="p-4">Endpoint</th><th scope="col" className="p-4">{t.response}</th></tr></thead>
          <tbody>{endpoints.map(([method, url, description]) => <tr key={url} className="border-t border-[var(--border-hairline)]"><td className="p-4 font-quant text-xs">{method}</td><td className="p-4 font-quant text-xs">{method === 'GET' ? <Link href={url} className="underline">{url}</Link> : <code>{url}</code>}</td><td className="min-w-64 p-4 leading-relaxed text-[var(--text-secondary)]">{description}</td></tr>)}</tbody>
        </table>
      </div>
      <p className="text-sm leading-relaxed text-[var(--text-secondary)]">{t.transport}</p>
    </section>
    <section className="bento-card space-y-3 border-l-2 border-l-[var(--border-hairline)] p-5">
      <h2 className="font-display text-2xl font-bold">{t.limitationsTitle}</h2>
      <p className="text-sm leading-relaxed text-[var(--text-secondary)]">{t.limitations}</p>
      <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{t.disclaimer}</p>
    </section>
    <section className="space-y-4">
      <h2 className="font-display text-2xl font-bold">{t.examples}</h2>
      <pre className="overflow-x-auto rounded-xl bg-[#1C1E21] p-5 font-quant text-xs leading-7 text-[#ecfff3]"><code>{`curl -sS https://salmo.dev/api/v1/proof
curl -sS https://salmo.dev/api/v1/leagues
curl -sS https://salmo.dev/api/v1/overview
curl -sS https://salmo.dev/api/mcp \\
  -H 'Content-Type: application/json' \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}'`}</code></pre>
    </section>
    <nav className="flex flex-wrap gap-x-6 gap-y-3 border-t border-[var(--border-hairline)] pt-6 font-quant text-sm underline" aria-label={t.resources}>
      {[[ '/openapi.json', 'OpenAPI 3.1' ], ['/llms.txt', 'llms.txt'], ['/.well-known/mcp.json', 'MCP discovery'], [`/${locale}/ledger`, 'Ledger'], [`/${locale}/b2b`, 'B2B']].map(([href, label]) => <Link href={href} key={href}>{label} ↗</Link>)}
    </nav>
  </article>;
}
