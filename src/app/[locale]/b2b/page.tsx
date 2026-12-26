import Link from 'next/link';
import { SalmoBrandLogo } from '@/components/brand/SalmoBrandLogo';
import { B2BProofActions } from '@/components/editorial/B2BProofActions';
import { ThirdPartyMirrorsStrip } from '@/components/editorial/ThirdPartyMirrorsStrip';
import { getB2BCopy } from '@/i18n/b2b';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { getB2BProof } from '@/lib/b2b/signals';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';

type Props = { params: Promise<{ locale: string }> };
export const dynamic = 'force-dynamic';
export async function generateMetadata({ params }: Props) {
  const locale = normalizeLocale((await params).locale);
  return buildLocalizedMetadata({ locale, pathSuffix: '/b2b', title: 'B2B Signals JSON API — SALMO', description: getB2BCopy(locale).intro });
}

export default async function B2BPage({ params }: Props) {
  const locale = normalizeLocale((await params).locale);
  const t = getB2BCopy(locale);
  const proof = await getB2BProof().catch(() => null);
  const m = proof?.metrics;
  const fmt = (value: number | null | undefined, digits = 2) => value == null ? '—' : new Intl.NumberFormat(locale, { maximumFractionDigits: digits }).format(value);
  const tracks = [['Entry Feed', '150', t.entry], ['Pro Feed', '225–250', t.pro], ['Syndicate', '300', t.syndicate]];
  return <div className="space-y-8">
    <header className="rounded-2xl border border-[#303339] bg-[#1C1E21] p-5 text-[#ecfff3] sm:p-9">
      <SalmoBrandLogo variant="stacked" surface="dark" />
      <p className="mt-4 font-quant text-xs uppercase tracking-[0.23em] text-[#a8d9c1]">B2B / v1</p>
      <h1 className="mt-3 max-w-2xl font-display text-4xl font-extrabold tracking-tight sm:text-6xl">B2B Signals JSON API</h1>
      <p className="mt-3 max-w-xl text-sm leading-relaxed text-[#c4ddd2]">{getDictionary(locale).phase11.positioning} {getDictionary(locale).phase11.productionScope}</p>
      <p className="mb-2 mt-7 font-quant text-xs font-semibold uppercase tracking-wider text-[#a8d9c1]">{t.live}</p>
      {!m && <p role="status">{t.unavailable}</p>}
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-[#303339] bg-[#303339] lg:grid-cols-5">
        {[[t.settled, `${fmt(m?.settled)} / 150–200`], ['Mean CLV', m?.meanClv == null ? '—' : `${fmt(m.meanClv)}%`], ['Brier · WIN/LOSS', m?.brier == null ? '—' : `${fmt(m.brier, 4)} (n=${m.brierN})`], ['Net Units · 1U Flat', fmt(m?.netUnits)], [t.seals, m?.settled ? `${m.validSeals} / ${m.settled}` : '—']].map(([label, value]) => <div key={label} className="bg-[#24272B] p-3"><dt className="text-xs text-[#c4ddd2]">{label}</dt><dd className="mt-1 font-quant text-base font-bold">{value}</dd></div>)}
      </dl>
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
    <section aria-label="B2B" className="space-y-3">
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
  </div>;
}