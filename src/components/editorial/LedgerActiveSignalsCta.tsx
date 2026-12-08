import Link from 'next/link';
import { ArrowRight, ShieldCheck } from 'lucide-react';
import type { AppLocale } from '@/i18n/locales';

export function LedgerActiveSignalsCta({
  locale,
  activeSignalCount,
  highConfidenceCount = 0,
}: {
  locale: AppLocale;
  activeSignalCount: number;
  highConfidenceCount?: number;
}) {
  const hasSignals = activeSignalCount > 0;

  return (
    <section
      data-testid="ledger-to-picks-cta"
      className="bento-card border border-[var(--accent-terracotta-border)] bg-[var(--bg-surface)] px-5 py-4"
    >
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2 font-quant text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--accent-terracotta)]">
            {hasSignals && (
              <span
                className="inline-block h-2 w-2 rounded-full bg-[var(--quant-positive)]"
                aria-hidden="true"
              />
            )}
            <span>
              {hasSignals
                ? 'LIVE PREMATCH +EV SLATE'
                : 'PREMATCH +EV SCANNER · 10 EUROPEAN LEAGUES'}
            </span>
            {hasSignals && highConfidenceCount > 0 && (
              <span className="inline-flex items-center gap-1 rounded-full border border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] px-2 py-0.5 text-[10px] font-semibold text-[var(--quant-positive)]">
                <ShieldCheck className="h-3 w-3" />
                {highConfidenceCount} High Confidence
              </span>
            )}
          </div>

          <h2 className="font-display text-base font-bold text-[var(--text-primary)] sm:text-lg">
            {hasSignals
              ? `${activeSignalCount} active +EV ${activeSignalCount === 1 ? 'signal' : 'signals'} sealed for upcoming fixtures`
              : 'Explore live prematch +EV eligibility & recent Pinnacle market drift'}
          </h2>

          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
            Inspect Pinnacle sharp fair odds, soft bookmaker prices, and pre-kickoff SHA-256 seals.
          </p>
        </div>

        <Link
          href={`/${locale}/picks`}
          className="inline-flex shrink-0 items-center justify-center gap-2 self-start rounded-full bg-[var(--accent-terracotta)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)] sm:self-auto"
        >
          <span>View Active +EV Signals — Free Account</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </section>
  );
}
