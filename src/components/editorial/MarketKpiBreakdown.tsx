import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import type {
  MarketBreakdownResult,
  MarketBreakdownRow,
  MarketStatusTag,
  SamplePowerStatus,
  UnblendedClvMetric,
} from '@/lib/ledger/marketBreakdown';
import { formatSignedPct, formatUnsignedPct } from '@/lib/ledger/statisticalConfidence';
import { formatMarketLabel } from '@/lib/markets/marketLabels';

function fmtSignedUnits(value: number): string {
  const n = Number.isFinite(value) ? value : 0;
  return `${n > 0 ? '+' : ''}${n.toFixed(2)} U`;
}

function fmtUnsignedUnits(value: number): string {
  const n = Number.isFinite(value) ? value : 0;
  return `${n.toFixed(2)} U`;
}

function fmtCi(ci: readonly [number, number] | null): string {
  if (!ci) return '—';
  return `[${formatSignedPct(ci[0], 1)}, ${formatSignedPct(ci[1], 1)}]`;
}

function fmtRecord(row: MarketBreakdownRow): string {
  const { wins, halfWins, pushes, halfLosses, losses } = row.record;
  if (halfWins > 0 || pushes > 0 || halfLosses > 0) {
    return `${wins}W · ${halfWins}HW · ${pushes}P · ${halfLosses}HL · ${losses}L`;
  }
  return `${wins}W – ${losses}L`;
}

function statusTagLabel(tag: MarketStatusTag, copy: EditorialDictionary['marketBreakdown']): string {
  if (tag === 'ACTIVE') return copy.statusActive;
  if (tag === 'GATED') return copy.statusGated;
  if (tag === 'LEGACY_LOCKED') return copy.statusLegacy;
  return copy.statusOther;
}

function statusTagClass(tag: MarketStatusTag): string {
  if (tag === 'ACTIVE') {
    return 'border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]';
  }
  if (tag === 'GATED') {
    return 'border-[var(--quant-warning-border)] bg-[var(--quant-warning-soft)] text-[var(--quant-warning)]';
  }
  return 'border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]';
}

function powerLabel(status: SamplePowerStatus, copy: EditorialDictionary['marketBreakdown']): string {
  if (status === 'VALIDATED') return copy.powerValidated;
  if (status === 'PILOT_SAMPLE') return copy.powerPilot;
  return copy.powerInsufficient;
}

function powerBadgeClass(status: SamplePowerStatus): string {
  if (status === 'VALIDATED') {
    return 'border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] text-[var(--quant-positive)]';
  }
  if (status === 'PILOT_SAMPLE') {
    return 'border-[var(--quant-warning-border)] bg-[var(--quant-warning-soft)] text-[var(--quant-warning)]';
  }
  return 'border-[var(--border-strong)] bg-[var(--bg-subtle)] text-[var(--text-secondary)]';
}

function roiColorStyle(value: number | null): { color: string } {
  if (value === null || value === 0) return { color: 'var(--text-primary)' };
  return { color: value > 0 ? 'var(--quant-positive)' : 'var(--quant-negative)' };
}

function ClvCell({ metric, naLabel }: { metric: UnblendedClvMetric; naLabel: string }) {
  if (metric.n === 0 || metric.meanPct === null) {
    return (
      <div className="space-y-0.5 text-right font-quant">
        <p className="text-xs font-semibold text-[var(--text-tertiary)]">{naLabel}</p>
        <p className="text-[10px] text-[var(--text-tertiary)]">
          0/{metric.settledCount}
        </p>
      </div>
    );
  }
  const covPct = metric.coverageRatio === null ? null : metric.coverageRatio * 100;
  return (
    <div className="space-y-0.5 text-right font-quant">
      <p className="text-xs font-bold" style={roiColorStyle(metric.meanPct)}>
        <span translate="no" className="notranslate">{formatSignedPct(metric.meanPct, 2)}</span>
      </p>
      <p className="text-[10px] text-[var(--text-secondary)]">
        <span translate="no" className="notranslate">
          {metric.n}/{metric.settledCount}
          {covPct !== null ? ` (${formatUnsignedPct(covPct, 0)})` : ''}
        </span>
      </p>
      <p className="text-[10px] text-[var(--text-tertiary)]">
        <span translate="no" className="notranslate">{fmtCi(metric.ci95)}</span>
      </p>
    </div>
  );
}

export function MarketKpiBreakdown({
  breakdown,
  locale,
  dict,
}: {
  breakdown: MarketBreakdownResult | undefined;
  locale: AppLocale;
  dict: EditorialDictionary;
}) {
  const copy = dict.marketBreakdown;
  const hasData = Boolean(
    breakdown && (breakdown.total.settledCount > 0 || breakdown.total.pendingCount > 0),
  );

  return (
    <section
      className="bento-card min-w-0 p-5 sm:p-6"
      data-testid="market-kpi-breakdown"
      data-blended="false"
      aria-labelledby="market-kpi-breakdown-title"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-[var(--border-hairline)] pb-4">
        <div className="min-w-0 flex-1 space-y-1">
          <p className="font-quant text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
            {copy.eyebrow}
          </p>
          <h2
            id="market-kpi-breakdown-title"
            className="font-display text-lg font-bold text-[var(--text-primary)]"
          >
            {dict.ledger.breakdownMarket}
          </h2>
          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
            {copy.subtitle}
          </p>
        </div>
        <span className="inline-flex shrink-0 items-center whitespace-nowrap rounded-full border border-[var(--border-strong)] bg-[var(--bg-subtle)] px-3 py-1 font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
          {copy.unblendedTag}
        </span>
      </div>

      {!hasData || !breakdown ? (
        <p className="mt-4 rounded-xl border border-dashed border-[var(--border-strong)] bg-[var(--bg-subtle)] p-5 text-center text-xs text-[var(--text-secondary)]">
          {copy.emptyNote}
        </p>
      ) : (
        <>
          {/* Desktop 7-Column Structured Table */}
          <div className="mt-4 hidden overflow-x-auto md:block">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[var(--border-hairline)] font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
                <tr>
                  <th className="py-2.5 pr-3">{copy.colMarket}</th>
                  <th className="py-2.5 px-3 text-right">{copy.colSample}</th>
                  <th className="py-2.5 px-3 text-right">{copy.colRoi}</th>
                  <th className="py-2.5 px-3 text-right">{copy.colPinClv}</th>
                  <th className="py-2.5 px-3 text-right">{copy.colBfeClv}</th>
                  <th className="py-2.5 px-3 text-right">{copy.colBrier}</th>
                  <th className="py-2.5 pl-3 text-right">{copy.colPower}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-hairline)]">
                {breakdown.rows.map((row) => (
                  <tr key={row.market} data-market={row.market} className="align-top">
                    <td className="py-3.5 pr-3">
                      <p className="font-semibold text-[var(--text-primary)]">
                        {formatMarketLabel(row.market, locale)}
                      </p>
                      <span
                        className={`mt-1 inline-flex items-center rounded-full border px-2 py-0.5 font-quant text-[10px] font-semibold ${statusTagClass(row.statusTag)}`}
                      >
                        {statusTagLabel(row.statusTag, copy)}
                      </span>
                    </td>
                    <td className="py-3.5 px-3 text-right font-quant">
                      <p className="font-bold text-[var(--text-primary)]">
                        {row.settledCount}{' '}
                        <span className="font-normal text-[var(--text-secondary)]">{copy.settledLabel}</span>
                      </p>
                      <p className="mt-0.5 text-[10px] text-[var(--accent-terracotta)]">
                        {row.pendingCount} {copy.pendingLabel}
                      </p>
                      <p className="mt-0.5 text-[10px] text-[var(--text-tertiary)]">
                        <span translate="no" className="notranslate">{fmtRecord(row)}</span>
                      </p>
                    </td>
                    <td className="py-3.5 px-3 text-right font-quant">
                      <p className="font-bold" style={roiColorStyle(row.roiPct)}>
                        <span translate="no" className="notranslate">
                          {formatSignedPct(row.roiPct, 2)}
                        </span>
                      </p>
                      <p className="mt-0.5 text-[10px] text-[var(--text-tertiary)]">
                        <span translate="no" className="notranslate">{fmtCi(row.roiCi95)}</span>
                      </p>
                      <p className="mt-0.5 text-[10px] text-[var(--text-secondary)]">
                        {copy.netUnitsLabel}{' '}
                        <span translate="no" className="notranslate">{fmtSignedUnits(row.netUnits)}</span>
                        {' · '}
                        {copy.maxDdLabel}{' '}
                        <span translate="no" className="notranslate">{fmtUnsignedUnits(row.maxDrawdownUnits)}</span>
                      </p>
                    </td>
                    <td className="py-3.5 px-3">
                      <ClvCell metric={row.pinClv} naLabel={copy.notAvailable} />
                    </td>
                    <td className="py-3.5 px-3">
                      <ClvCell metric={row.bfeClv} naLabel={copy.notAvailable} />
                    </td>
                    <td className="py-3.5 px-3 text-right font-quant">
                      <p className="font-semibold text-[var(--text-primary)]">
                        <span translate="no" className="notranslate">
                          {row.brierScore === null ? copy.notAvailable : row.brierScore.toFixed(4)}
                        </span>
                      </p>
                      <p className="mt-0.5 text-[10px] text-[var(--text-tertiary)]">
                        n = {row.brierN}
                      </p>
                    </td>
                    <td className="py-3.5 pl-3 text-right">
                      <span
                        data-power-status={row.powerStatus}
                        className={`inline-flex items-center whitespace-nowrap rounded-full border px-2.5 py-1 font-quant text-[10px] font-semibold ${powerBadgeClass(row.powerStatus)}`}
                      >
                        {powerLabel(row.powerStatus, copy)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
              <tfoot className="border-t-2 border-[var(--border-strong)] bg-[var(--bg-subtle)]">
                <tr data-market="TOTAL" className="align-top font-semibold">
                  <td className="py-3 pl-2 pr-3 font-quant text-[11px] uppercase tracking-wider text-[var(--text-primary)]">
                    {copy.totalRowLabel}
                  </td>
                  <td className="py-3 px-3 text-right font-quant">
                    <p className="font-bold text-[var(--text-primary)]">
                      {breakdown.total.settledCount}{' '}
                      <span className="font-normal text-[var(--text-secondary)]">{copy.settledLabel}</span>
                    </p>
                    <p className="mt-0.5 text-[10px] text-[var(--accent-terracotta)]">
                      {breakdown.total.pendingCount} {copy.pendingLabel}
                    </p>
                    <p className="mt-0.5 text-[10px] font-normal text-[var(--text-tertiary)]">
                      <span translate="no" className="notranslate">{fmtRecord(breakdown.total)}</span>
                    </p>
                  </td>
                  <td className="py-3 px-3 text-right font-quant">
                    <p className="font-bold" style={roiColorStyle(breakdown.total.roiPct)}>
                      <span translate="no" className="notranslate">
                        {formatSignedPct(breakdown.total.roiPct, 2)}
                      </span>
                    </p>
                    <p className="mt-0.5 text-[10px] font-normal text-[var(--text-tertiary)]">
                      <span translate="no" className="notranslate">{fmtCi(breakdown.total.roiCi95)}</span>
                    </p>
                    <p className="mt-0.5 text-[10px] font-normal text-[var(--text-secondary)]">
                      {copy.netUnitsLabel}{' '}
                      <span translate="no" className="notranslate">{fmtSignedUnits(breakdown.total.netUnits)}</span>
                      {' · '}
                      {copy.maxDdLabel}{' '}
                      <span translate="no" className="notranslate">{fmtUnsignedUnits(breakdown.total.maxDrawdownUnits)}</span>
                    </p>
                  </td>
                  <td className="py-3 px-3">
                    <ClvCell metric={breakdown.total.pinClv} naLabel={copy.notAvailable} />
                  </td>
                  <td className="py-3 px-3">
                    <ClvCell metric={breakdown.total.bfeClv} naLabel={copy.notAvailable} />
                  </td>
                  <td className="py-3 px-3 text-right font-quant">
                    <p className="font-semibold text-[var(--text-primary)]">
                      <span translate="no" className="notranslate">
                        {breakdown.total.brierScore === null ? copy.notAvailable : breakdown.total.brierScore.toFixed(4)}
                      </span>
                    </p>
                    <p className="mt-0.5 text-[10px] font-normal text-[var(--text-tertiary)]">
                      n = {breakdown.total.brierN}
                    </p>
                  </td>
                  <td className="py-3 pl-3 pr-2 text-right">
                    <span
                      data-power-status={breakdown.total.powerStatus}
                      className={`inline-flex items-center whitespace-nowrap rounded-full border px-2.5 py-1 font-quant text-[10px] font-semibold ${powerBadgeClass(breakdown.total.powerStatus)}`}
                    >
                      {powerLabel(breakdown.total.powerStatus, copy)}
                    </span>
                  </td>
                </tr>
              </tfoot>
            </table>
          </div>

          {/* Mobile Stacked Responsive Cards (0 horizontal overflow at 360px-414px) */}
          <div className="mt-4 space-y-3 md:hidden">
            {[...breakdown.rows, breakdown.total].map((row) => {
              const isTotal = row.market === 'TOTAL';
              return (
                <article
                  key={`mobile-${row.market}`}
                  data-market-mobile={row.market}
                  className={`rounded-xl border p-3.5 ${
                    isTotal
                      ? 'border-[var(--border-strong)] bg-[var(--bg-subtle)]'
                      : 'border-[var(--border-hairline)] bg-[var(--bg-surface)]'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-display text-sm font-bold text-[var(--text-primary)]">
                        {isTotal ? copy.totalRowLabel : formatMarketLabel(row.market, locale)}
                      </p>
                      {!isTotal && (
                        <span
                          className={`mt-1 inline-flex items-center rounded-full border px-2 py-0.5 font-quant text-[10px] font-semibold ${statusTagClass(row.statusTag)}`}
                        >
                          {statusTagLabel(row.statusTag, copy)}
                        </span>
                      )}
                    </div>
                    <span
                      data-power-status={row.powerStatus}
                      className={`inline-flex shrink-0 items-center rounded-full border px-2 py-0.5 font-quant text-[10px] font-semibold ${powerBadgeClass(row.powerStatus)}`}
                    >
                      {powerLabel(row.powerStatus, copy)}
                    </span>
                  </div>

                  <dl className="mt-3 grid grid-cols-2 gap-x-3 gap-y-2.5 border-t border-[var(--border-hairline)] pt-3 font-quant text-xs">
                    <div>
                      <dt className="text-[10px] uppercase text-[var(--text-tertiary)]">{copy.colSample}</dt>
                      <dd className="mt-0.5 font-semibold text-[var(--text-primary)]">
                        {row.settledCount} / <span className="text-[var(--accent-terracotta)]">{row.pendingCount}</span>
                      </dd>
                      <dd className="text-[10px] text-[var(--text-tertiary)]">
                        <span translate="no" className="notranslate">{fmtRecord(row)}</span>
                      </dd>
                    </div>
                    <div className="text-right">
                      <dt className="text-[10px] uppercase text-[var(--text-tertiary)]">{copy.colRoi}</dt>
                      <dd className="mt-0.5 font-bold" style={roiColorStyle(row.roiPct)}>
                        <span translate="no" className="notranslate">{formatSignedPct(row.roiPct, 2)}</span>
                      </dd>
                      <dd className="text-[10px] text-[var(--text-secondary)]">
                        <span translate="no" className="notranslate">
                          {fmtSignedUnits(row.netUnits)} · {copy.maxDdLabel} {fmtUnsignedUnits(row.maxDrawdownUnits)}
                        </span>
                      </dd>
                    </div>
                    <div>
                      <dt className="text-[10px] uppercase text-[var(--text-tertiary)]">{copy.colPinClv}</dt>
                      <dd className="mt-0.5 font-semibold" style={roiColorStyle(row.pinClv.meanPct)}>
                        <span translate="no" className="notranslate">
                          {row.pinClv.n > 0 ? formatSignedPct(row.pinClv.meanPct, 2) : copy.notAvailable}
                        </span>
                      </dd>
                      <dd className="text-[10px] text-[var(--text-tertiary)]">
                        n = {row.pinClv.n}/{row.pinClv.settledCount}
                      </dd>
                    </div>
                    <div className="text-right">
                      <dt className="text-[10px] uppercase text-[var(--text-tertiary)]">{copy.colBfeClv}</dt>
                      <dd className="mt-0.5 font-semibold" style={roiColorStyle(row.bfeClv.meanPct)}>
                        <span translate="no" className="notranslate">
                          {row.bfeClv.n > 0 ? formatSignedPct(row.bfeClv.meanPct, 2) : copy.notAvailable}
                        </span>
                      </dd>
                      <dd className="text-[10px] text-[var(--text-tertiary)]">
                        n = {row.bfeClv.n}/{row.bfeClv.settledCount}
                      </dd>
                    </div>
                    <div className="col-span-2 flex items-center justify-between border-t border-[var(--border-hairline)] pt-2">
                      <dt className="text-[10px] uppercase text-[var(--text-tertiary)]">{copy.colBrier}</dt>
                      <dd className="text-xs font-semibold text-[var(--text-primary)]">
                        <span translate="no" className="notranslate">
                          {row.brierScore === null ? copy.notAvailable : row.brierScore.toFixed(4)}
                        </span>{' '}
                        <span className="text-[10px] font-normal text-[var(--text-tertiary)]">(n={row.brierN})</span>
                      </dd>
                    </div>
                  </dl>
                </article>
              );
            })}
          </div>
        </>
      )}

      {/* Honest Methodology & Reconciliation Footnote */}
      <footer className="mt-4 space-y-1 border-t border-[var(--border-hairline)] pt-3 text-[11px] leading-relaxed text-[var(--text-secondary)]">
        <p>{copy.footnoteUnblended}</p>
        <p>{copy.footnoteSampleHonesty}</p>
        <p>
          {copy.footnoteScopeAlignment}
          {breakdown && breakdown.legacyLeagueSettledCount > 0 && (
            <>
              {' '}
              {copy.footnoteLegacyScope
                .replace('{count}', String(breakdown.legacyLeagueSettledCount))
                .replace('{leagues}', breakdown.legacyLeagueCodes.join(', '))}
            </>
          )}
        </p>
      </footer>
    </section>
  );
}
