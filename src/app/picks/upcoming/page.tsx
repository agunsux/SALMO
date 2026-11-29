import { ForwardLayout, desk } from '@/components/ledger/ForwardLayout';
import { UpcomingPicksBoard } from '@/components/ledger/UpcomingPicksBoard';
import { upcoming } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export default async function UpcomingPicksPage({
  searchParams,
}: {
  searchParams: Promise<{ tier?: string }>;
}) {
  const params = await searchParams;
  const initialTier = params.tier === 'all' ? 'ALL' : 'HIGH_CONFIDENCE';
  const picks = await upcoming().catch(() => null);

  return (
    <ForwardLayout
      activeRoute="picks"
      label="01 / Forward Prematch Desk · 7-Day Window · 10 European Leagues"
      title="High Confidence Prematch Picks"
      subtitle="Strictly prematch signals verified against Pinnacle/Sharp fair probabilities across Moneyline, Asian Handicap, and Full Asian Goal Lines (0.75–4.25). Every published pick is SHA-256 sealed pre-kickoff on a flat 1.00-Unit ledger."
    >
      {picks === null ? (
        <div className={desk}>
          <p className="text-sm text-rose-300">
            The public Supabase ledger is temporarily unavailable. Zero external odds calls are made
            from the frontend.
          </p>
        </div>
      ) : (
        <UpcomingPicksBoard initialPicks={picks} initialTier={initialTier} />
      )}
    </ForwardLayout>
  );
}
