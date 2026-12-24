import type { ClvBenchmarkSummary } from '@/lib/ledger/ledgerQueries';
import type { RoiUncertainty } from '@/lib/ledger/uncertainty';
import type { EditorialDictionary } from '@/i18n/locales';

const pct = (value: number | null | undefined) => value == null ? '—' : `${value > 0 ? '+' : ''}${value.toFixed(2)}%`;

/** Existing benchmark summary remains unblended; no client fetch or synthetic returns. */
export function ClvFirstSummary({ benchmarks, uncertainty, dict }: {
  benchmarks: ClvBenchmarkSummary | null; uncertainty?: RoiUncertainty; dict: EditorialDictionary;
}) {
  const copy = dict.phase11;
  return <section aria-label={dict.ledger.unblendedBenchmarks} className="space-y-3">
    <div className="grid gap-3 sm:grid-cols-3">
      {(['primary_pinnacle_clv', 'secondary_bfe_clv'] as const).map((key, index) => {
        const stats = benchmarks?.[key];
        return <div key={key} className="bento-card min-w-0 border-t-2 border-t-[var(--accent-terracotta)] p-5">
          <h2 className="font-quant text-xs font-semibold">{index === 0 ? 'PIN' : 'BFE'} · {dict.ledger.kpiClv}</h2>
          <p className="mt-3 font-quant text-3xl font-bold">{pct(stats?.mean_clv_pct)}</p>
          <p className="mt-2 text-xs text-[var(--text-secondary)]">n = {stats?.matched_count ?? '—'} / {stats?.settled_count ?? '—'}</p>
          <p className="mt-1 break-words text-xs text-[var(--text-secondary)]">{copy.median}: {pct(stats?.median_clv_pct)} · {dict.ledger.beatClose}: {pct(stats?.beat_close_pct)}</p>
          {index === 1 && <p className="mt-2 text-[10px] text-[var(--text-tertiary)]">{dict.ledger.grossNote}</p>}
        </div>;
      })}
      <div className="bento-card min-w-0 p-5"><h2 className="font-quant text-xs font-semibold">{dict.ledger.sharpCoverage}</h2><p className="mt-3 font-quant text-3xl font-bold">{benchmarks?.sharp_clv_coverage.covered_count ?? '—'} / {benchmarks?.sharp_clv_coverage.settled_count ?? '—'}</p><p className="mt-2 text-xs text-[var(--text-secondary)]">{dict.ledger.unblendedBenchmarks}</p></div>
    </div>
    {uncertainty && <div className="rounded-xl border border-[var(--border-hairline)] p-4 text-xs leading-relaxed" data-testid="roi-uncertainty">
      <strong>ROI {pct(uncertainty.roiPct)} · {copy.ci95}: {uncertainty.ci95 ? `${pct(uncertainty.ci95[0])} … ${pct(uncertainty.ci95[1])}` : '—'}</strong>
      <span className="ml-2">n = {uncertainty.n} · SE {pct(uncertainty.standardErrorPct)}</span>
      <p className="mt-1 text-[var(--text-secondary)]">{uncertainty.n < 150 ? copy.earlySample : copy.uncertaintyNote}</p>
      <p className="mt-1 text-[var(--text-secondary)]">{copy.varianceNote}</p>
    </div>}
  </section>;
}