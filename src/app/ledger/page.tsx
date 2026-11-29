import { ForwardLayout, desk } from '@/components/ledger/ForwardLayout';
import { LedgerDashboard } from '@/components/ledger/LedgerDashboard';
import { loadWalkForwardAudit, settled, summary } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export default async function PublicLedgerPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const raw = Number((await searchParams).page ?? 1);
  const page = Number.isSafeInteger(raw) && raw > 0 && raw <= 100000 ? raw - 1 : 0;

  const data = await Promise.all([summary(), settled(page)]).catch(() => null);
  const audit = loadWalkForwardAudit();

  return (
    <ForwardLayout
      activeRoute="ledger"
      label="02 / Public Track Record · Flat 1.00-Unit Stake · Immutable SHA-256 Ledger"
      title="Verified 1-Unit Public Ledger"
      subtitle="Append-only pre-kickoff prediction ledger with PostgreSQL immutability triggers, exact 5-outcome quarter-line Asian settlement, and zero-quota Pinnacle closing CLV verification."
    >
      {!data ? (
        <div className={desk}>
          <p className="text-sm text-rose-300">
            The public Supabase ledger is temporarily unavailable. Please verify Supabase environment
            configuration.
          </p>
        </div>
      ) : (
        <LedgerDashboard
          overall={data[0].overall}
          kpis={data[0].kpis}
          curve={data[0].curve}
          settledRows={data[1].rows}
          settledTotalCount={data[1].count}
          page={page}
          audit={audit}
        />
      )}
    </ForwardLayout>
  );
}
