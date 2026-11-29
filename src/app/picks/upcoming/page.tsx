import { ForwardLayout } from '@/components/ledger/ForwardLayout';
import { UpcomingPicksBoard } from '@/components/ledger/UpcomingPicksBoard';
import { upcoming } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export default async function UpcomingPicksPage() {
  const picks = await upcoming().catch(() => null);

  return (
    <ForwardLayout
      active="picks"
      label="01 / PREMATCH SIGNALS · NEXT 7 DAYS · 10 EUROPEAN LEAGUES"
      title="High Confidence Prematch Picks"
      subtitle="Strict prematch-only +EV signals benchmarked against Pinnacle sharp fair odds across Moneyline, quarter-line Asian Handicap, and full Asian Goal Lines (0.75–4.25). Every pick is locked with a SHA-256 pre-kickoff seal and flat 1.00 Unit stake."
    >
      <UpcomingPicksBoard initialPicks={picks} />
    </ForwardLayout>
  );
}
