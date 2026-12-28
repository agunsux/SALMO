import Link from 'next/link';
import { SalmoBrandLogo } from '@/components/brand/SalmoBrandLogo';
import { B2BProofActions } from '@/components/editorial/B2BProofActions';
import { ThirdPartyMirrorsStrip } from '@/components/editorial/ThirdPartyMirrorsStrip';
import { getB2BCopy } from '@/i18n/b2b';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { getB2BProof } from '@/lib/b2b/signals';
import { getSafeLedgerBundle } from '@/lib/ledger/safeLedgerData';
import { formatSignedPct, formatUnsignedPct } from '@/lib/ledger/statisticalConfidence';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';

type Props = { params: Promise<{ locale: string }> };
export const dynamic = 'force-dynamic';
export async function generateMetadata({ params }: Props) {
  const locale = normalizeLocale((await params).locale);
  const dict = getDictionary(locale);
  return buildLocalizedMetadata({ locale, pathSuffix: '/b2b', title: dict.phase11d.b2bTitle, description: dict.phase11d.b2bSubhead });
}

export default async function B2BPage({ params }: Props) {
  const locale = normalizeLocale((await params).locale);
  const t = getB2BCopy(locale);
  const dict = getDictionary(locale);
  const [proof, bundle] = await Promise.all([
    getB2BProof().catch(() => null),
    getSafeLedgerBundle().catch(() => null),
  ]);
  const m = proof?.metrics;
  const clv = bundle?.clvBenchmarks;
  const roiCi = bundle?.roiUncertainty;
  const pin = clv?.primary_pinnacle_clv;
  const bfe = clv?.secondary_bfe_clv;
  const cov = clv?.sharp_clv_coverage;
  const fmt = (value: number | null | undefined, digits = 2) => value == null ? '—' : new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value);
  const fmtCi = (ci: readonly [number, number] | null | undefined) => ci ? `[${formatSignedPct(ci[0])}, ${formatSignedPct(ci[1])}]` : '—';
  const tracks = [['Entry Feed', '150', t.entry], ['Pro Feed', '225–250', t.pro], ['Syndicate', '300', t.syndicate]];
  return <div className="space-y-8">
    <header className="rounded-2xl border border-[#303339] bg-[#1C1E21] p-5 text-[#ecfff3] sm:p-9">
      <SalmoBrandLogo variant="stacked" surface="dark" />
      <p className="mt-4 font-quant text-xs uppercase tracking-[0.23em] text-[#a8d9c1]">{dict.phase11d.b2bEyebrow}</p>
      <h1 className="mt-3 max-w-3xl font-display text-3xl font-extrabold tracking-tight sm:text-5xl">{dict.phase11d.b2bTitle}</h1>
      <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#c4ddd2]">{dict.phase11d.b2bSubhead} {dict.phase11.productionScope}</p>
      <p className="mb-2 mt-7 font-quant text-xs font-semibold uppercase tracking-wider text-[#a8d9c1]">{t.live}</p>
      {!m && <p role="status">{t.unavailable}</p>}
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-[#303339] bg-[#303339] lg:grid-cols-5">
        {[[t.settled, `${fmt(m?.settled)} / 150–200`], ['PIN · Mean CLV', pin?.mean_clv_pct == null ? '—' : formatSignedPct(pin.mean_clv_pct)], ['Brier · WIN/LOSS', m?.brier == null ? '—' : `${fmt(m.brier, 4)} (n=${m.brierN})`], ['Net Units · 1U Flat', fmt(m?.netUnits)], [t.seals, m?.settled ? `${m.validSeals} / ${m.settled}` : '—']].map(([label, value]) => <div key={label} className="bg-[#24272B] p-3"><dt className="text-xs text-[#c4ddd2]">{label}</dt><dd className="mt-1 font-quant text-base font-bold"><span translate="no" className="notranslate">{value}</span></dd></div>)}
      </dl>
      {clv && (
        <div className="mt-3 grid gap-2 text-xs text-[#c4ddd2] sm:grid-cols-3">
          <div className="rounded-lg border border-[#303339] bg-[#24272B] p-3">
            <strong className="text-[#ecfff3]">PIN</strong> · {formatSignedPct(pin?.mean_clv_pct)} · {dict.phase11c.ci95Label} <span translate="no" className="notranslate">{fmtCi(pin?.ci_95)}</span> · {dict.ledger.beatClose}: <span translate="no" className="notranslate">{formatUnsignedPct(pin?.beat_close_pct)}</span> (n={pin?.matched_count ?? 0})
          </div>
          <div className="rounded-lg border border-[#303339] bg-[#24272B] p-3">
            <strong className="text-[#ecfff3]">BFE</strong> · {formatSignedPct(bfe?.mean_clv_pct)} · {dict.phase11c.ci95Label} <span translate="no" className="notranslate">{fmtCi(bfe?.ci_95)}</span> · {dict.ledger.beatClose}: <span translate="no" className="notranslate">{formatUnsignedPct(bfe?.beat_close_pct)}</span> (n={bfe?.matched_count ?? 0})
          </div>
          <div className="rounded-lg border border-[#303339] bg-[#24272B] p-3">
            <strong className="text-[#ecfff3]">{dict.ledger.sharpCoverage}</strong> · {cov?.covered_count ?? 0}/{cov?.settled_count ?? 0} (<span translate="no" className="notranslate">{formatUnsignedPct(cov?.coverage_pct)}</span> · {dict.phase11c.uniquePicksNote})
            {roiCi?.ci95 && <span className="mt-1 block">ROI {dict.phase11c.ci95Label}: <span translate="no" className="notranslate">{fmtCi(roiCi.ci95)}</span></span>}
          </div>
        </div>
      )}
      <div className="mt-3 grid gap-2 text-xs text-[#c4ddd2] sm:grid-cols-2">
        <div className="rounded-lg border border-[#303339] bg-[#24272B] p-3">
          <strong className="text-[#ecfff3]">{dict.phase11c.gate1Title}</strong>
          <p className="mt-1">{dict.phase11c.gate1Desc}</p>
        </div>
        <div className="rounded-lg border border-[#303339] bg-[#24272B] p-3">
          <strong className="text-[#ecfff3]">{dict.phase11c.gate2Title}</strong>
          <p className="mt-1">{dict.phase11c.gate2Desc}</p>
        </div>
      </div>
    </header>
    <ThirdPartyMirrorsStrip variant="b2b" locale={locale} copy={getDictionary(locale).thirdPartyMirrors} />
    <aside className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#303339] bg-[#1C1E21] px-4 py-3 text-[#ecfff3]">
      <div className="min-w-0 flex-1 space-y-0.5">
        <p className="font-quant text-[10px] font-semibold uppercase tracking-[0.18em] text-[#a8d9c1]">
          {getDictionary(locale).ledger.researchNoteEyebrow}
        </p>
        <p className="font-display text-sm font-bold leading-snug text-[#ecfff3]">
          {getDictionary(locale).ledger.researchNoteTitle}
        </p>
        <p className="text-xs leading-relaxed text-[#c4ddd2]">
          {getDictionary(locale).ledger.researchNoteSummary}
        </p>
      </div>
      <Link
        href={`/${locale}/blog/unified-prediction-market-apis-mcp-fair-pricing`}
        className="shrink-0 whitespace-nowrap rounded-full border border-[#3F434A] bg-[#24272B] px-3.5 py-1.5 font-quant text-xs font-semibold text-[#ecfff3] transition-colors hover:border-[var(--accent-terracotta)] hover:text-white"
      >
        {getDictionary(locale).ledger.researchNoteCta}
      </Link>
    </aside>
    <section data-testid="b2b-who-uses" className="space-y-4">
      <div className="space-y-1">
        <h2 className="font-display text-2xl font-extrabold tracking-tight text-[var(--text-primary)]">{dict.phase11d.whoUsesTitle}</h2>
        <p className="text-sm text-[var(--text-secondary)]">{dict.phase11d.whoUsesSubtitle}</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          [dict.phase11d.cohort1Title, dict.phase11d.cohort1Desc],
          [dict.phase11d.cohort2Title, dict.phase11d.cohort2Desc],
          [dict.phase11d.cohort3Title, dict.phase11d.cohort3Desc],
          [dict.phase11d.cohort4Title, dict.phase11d.cohort4Desc],
        ].map(([title, desc]) => (
          <article key={title} className="bento-card space-y-2 p-4">
            <h3 className="font-display text-sm font-bold text-[var(--text-primary)]">{title}</h3>
            <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{desc}</p>
          </article>
        ))}
      </div>
    </section>
    <section aria-label="B2B" className="space-y-3">
      <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-4 text-xs leading-relaxed text-[var(--text-secondary)] space-y-1.5">
        <p className="font-quant text-[11px] font-bold uppercase tracking-wider text-[var(--text-primary)]">{dict.phase11d.b2bScopeLabel}</p>
        <p>{dict.phase11d.b2bScopeDesc}</p>
        <p data-testid="b2b-partner-note" className="border-t border-[var(--border-hairline)] pt-1.5 text-[var(--text-tertiary)]">{dict.phase11d.b2bPartnerNote}</p>
      </div>
      <p className="text-sm text-[var(--text-secondary)]">{t.allocation}</p>
      <div className="grid gap-3 md:grid-cols-3">
        {tracks.map(([name, price, detail], i) => <article key={name} className={`bento-card flex flex-col gap-3 p-5 ${i === 1 ? 'border-t-2 border-t-[var(--accent-terracotta)]' : ''}`}>
          <h2 className="font-display text-lg font-bold">{name}{i === 1 && <span className="ml-2 text-xs text-[var(--accent-terracotta)]">{t.recommended}</span>}</h2>
          <p className="font-quant text-xl font-bold">${price} <span className="text-xs">USD / {new Intl.DisplayNames(locale, { type: 'dateTimeField' }).of('month')}</span></p>
          <p className="text-sm text-[var(--text-secondary)]">{detail}</p>
        </article>)}
      </div>
    </section>
    <B2BProofActions locale={locale} />
    <nav className="flex flex-wrap gap-4 font-quant text-sm underline" aria-label={dict.apiDocs.title}>
      <Link href={`/${locale}/api-docs`}>{dict.apiDocs.title}</Link>
      <Link href="/openapi.json">OpenAPI 3.1 · JSON</Link>
    </nav>
  </div>;
}
