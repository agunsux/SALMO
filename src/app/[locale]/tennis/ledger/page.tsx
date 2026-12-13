import type { Metadata } from 'next';
import Link from 'next/link';
import { ShieldCheck } from 'lucide-react';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';
import { getSafeTennisLedgerBundle } from '@/lib/tennis/tennisQueries';
import { TennisLedgerView } from '@/components/tennis/TennisLedgerView';

export const dynamic = 'force-dynamic';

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
    pathSuffix: '/tennis/ledger',
    title: `${dict.tennis.ledgerTitle} (${dict.tennis.betaBadge}) — SALMO`,
    description: dict.tennis.ledgerSubtitle,
  });
}

export default async function LocalizedTennisLedgerPage({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const locale = normalizeLocale(rawLocale);
  const dict = getDictionary(locale);
  const bundle = await getSafeTennisLedgerBundle();
  const t = dict.tennis;

  return (
    <div className="space-y-8">
      <header className="flex flex-col gap-4 border-b border-[var(--border-hairline)] pb-6 md:flex-row md:items-end md:justify-between">
        <div className="max-w-3xl">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2.5 py-0.5 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--accent-terracotta)]">
              {t.betaBadge}
            </span>
            <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.2em] text-[var(--text-secondary)]">
              {t.eyebrow}
            </p>
          </div>
          <h1 className="font-display mt-2 text-3xl font-extrabold tracking-tight text-[var(--text-primary)] sm:text-4xl">
            {t.ledgerTitle}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
            {t.ledgerSubtitle}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--quant-positive)]/30 bg-[var(--quant-positive-soft)] px-3.5 py-1.5 font-quant text-xs font-semibold text-[var(--quant-positive)]">
            <ShieldCheck className="h-3.5 w-3.5" />
            SHA-256 Trigger Guarded
          </span>
          <Link
            href={`/${locale}/tennis`}
            className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-1.5 font-quant text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
          >
            {t.viewSignals} →
          </Link>
        </div>
      </header>

      <TennisLedgerView
        locale={locale}
        dict={dict}
        overall={bundle.overall}
        byTour={bundle.byTour}
        curve={bundle.curve}
        settledRows={bundle.settledRows}
        upcomingPicks={bundle.upcomingPicks}
        ratingsSummary={bundle.ratingsSummary}
      />

      {bundle.upcomingPicks.length > 0 && (
        <section className="bento-card p-5">
          <h2 className="font-display text-lg font-bold text-[var(--text-primary)]">
            {dict.member.pending} ({bundle.upcomingPicks.length})
          </h2>
          <ul className="mt-3 space-y-2">
            {bundle.upcomingPicks.map((p) => (
              <li key={p.pick_id} className="text-xs">
                <span className="font-semibold text-[var(--text-primary)]">
                  [{p.tour}] {p.player_a} vs {p.player_b} — {p.selection}
                </span>
                <code className="block break-all font-quant text-[11px] text-[var(--text-secondary)]">
                  SHA-256: {p.seal_hash}
                </code>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
