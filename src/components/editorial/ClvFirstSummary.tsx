import type { ClvBenchmarkSummary } from '@/lib/ledger/ledgerQueries';
import type { RoiUncertainty } from '@/lib/ledger/uncertainty';
import type { EditorialDictionary } from '@/i18n/locales';
import { formatSignedPct, formatUnsignedPct } from '@/lib/ledger/statisticalConfidence';

const fmtCi = (ci: readonly [number, number] | null | undefined) =>
  ci ? `[${formatSignedPct(ci[0])}, ${formatSignedPct(ci[1])}]` : '—';

/** Existing benchmark summary remains unblended; no client fetch or synthetic returns. */
export function ClvFirstSummary({ benchmarks, uncertainty, dict }: {
  benchmarks: ClvBenchmarkSummary | null; uncertainty?: RoiUncertainty; dict: EditorialDictionary;
}) {
  const copy = dict.phase11;
  const c11 = dict.phase11c;
  const cov = benchmarks?.sharp_clv_coverage;
  const settledCount = cov?.settled_count ?? uncertainty?.n ?? 0;
  return <section aria-label={dict.ledger.unblendedBenchmarks} className="space-y-3">
    <div className="grid gap-3 sm:grid-cols-3">
      {(['primary_pinnacle_clv', 'secondary_bfe_clv'] as const).map((key, index) => {
        const stats = benchmarks?.[key];
        return <div key={key} className="bento-card min-w-0 border-t-2 border-t-[var(--accent-terracotta)] p-5">
          <h2 className="font-quant text-xs font-semibold">{index === 0 ? 'PIN' : 'BFE'} · {dict.ledger.kpiClv}</h2>
          <p className="mt-3 font-quant text-3xl font-bold"><span translate="no" className="notranslate">{formatSignedPct(stats?.mean_clv_pct)}</span></p>
          <p className="mt-2 text-xs text-[var(--text-secondary)]">n = {stats?.matched_count ?? '—'} / {stats?.settled_count ?? '—'}</p>
          <p className="mt-1 break-words text-xs text-[var(--text-secondary)]">{copy.median}: <span translate="no" className="notranslate">{formatSignedPct(stats?.median_clv_pct)}</span> · {dict.ledger.beatClose}: <span translate="no" className="notranslate">{formatUnsignedPct(stats?.beat_close_pct)}</span></p>
          <p className="mt-1 break-words font-quant text-[11px] text-[var(--text-secondary)]">{c11.ci95Label}: <span translate="no" className="notranslate">{fmtCi(stats?.ci_95)}</span></p>
          {index === 1 && <p className="mt-2 text-[10px] text-[var(--text-tertiary)]">{dict.ledger.grossNote}</p>}
        </div>;
      })}
      <div className="bento-card min-w-0 p-5">
        <h2 className="font-quant text-xs font-semibold">{dict.ledger.sharpCoverage}</h2>
        <p className="mt-3 font-quant text-3xl font-bold">{cov?.covered_count ?? '—'} / {cov?.settled_count ?? '—'}</p>
        <p className="mt-2 font-quant text-xs text-[var(--text-secondary)]">
          <span translate="no" className="notranslate">{formatUnsignedPct(cov?.coverage_pct)}</span> · {c11.uniquePicksNote}
        </p>
        <p className="mt-1 text-[11px] text-[var(--text-tertiary)]">{dict.ledger.unblendedBenchmarks}</p>
      </div>
    </div>
    {uncertainty && <div className="rounded-xl border border-[var(--border-hairline)] p-4 text-xs leading-relaxed" data-testid="roi-uncertainty">
      <strong>ROI <span translate="no" className="notranslate">{formatSignedPct(uncertainty.roiPct)}</span> · {copy.ci95}: <span translate="no" className="notranslate">{uncertainty.ci95 ? `${formatSignedPct(uncertainty.ci95[0])} … ${formatSignedPct(uncertainty.ci95[1])}` : '—'}</span></strong>
      <span className="ml-2">n = {uncertainty.n} · SE <span translate="no" className="notranslate">{formatUnsignedPct(uncertainty.standardErrorPct)}</span></span>
      {uncertainty.n < 200 && <span className="ml-2 text-[var(--accent-terracotta)]">· {c11.highVarianceAt.replace('{n}', String(uncertainty.n))}</span>}
      <p className="mt-1 text-[var(--text-secondary)]">{uncertainty.n < 150 ? copy.earlySample : copy.uncertaintyNote}</p>
      <p className="mt-1 text-[var(--text-secondary)]">{copy.varianceNote}</p>
    </div>}
    <div className="grid gap-3 sm:grid-cols-2" data-testid="two-stage-gates">
      <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-3.5 text-xs">
        <p className="font-quant font-semibold text-[var(--text-primary)]">{c11.gate1Title} · <span translate="no" className="notranslate">{settledCount} / 200</span></p>
        <p className="mt-1 text-[var(--text-secondary)]">{c11.gate1Desc}</p>
      </div>
      <div className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-3.5 text-xs">
        <p className="font-quant font-semibold text-[var(--text-primary)]">{c11.gate2Title} · <span translate="no" className="notranslate">{settledCount} / 500</span></p>
        <p className="mt-1 text-[var(--text-secondary)]">{c11.gate2Desc}</p>
      </div>
    </div>
  </section>;
}
