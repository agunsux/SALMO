import { ForwardLayout, desk } from '@/components/ledger/ForwardLayout';
import { VerifiedLedgerBoard } from '@/components/ledger/VerifiedLedgerBoard';
import { loadHistoricalAuditPreview, settled, summary } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export default async function PublicLedgerPage({
  searchParams,
}: {
  searchParams: Promise<{ page?: string }>;
}) {
  const raw = Number((await searchParams).page ?? 1);
  const page = Number.isSafeInteger(raw) && raw > 0 && raw <= 100_000 ? raw - 1 : 0;

  const [data, auditPreview] = await Promise.all([
    Promise.all([summary(), settled(page)]).catch(() => null),
    Promise.resolve(loadHistoricalAuditPreview()),
  ]);

  return (
    <ForwardLayout
      active="ledger"
      label="02 / CRYPTOGRAPHIC AUDIT TRAIL · 1.00 U FLAT STAKE · APPEND-ONLY"
      title="Public Verified 1-Unit Ledger"
      subtitle="Every prediction is sealed with SHA-256 prior to kickoff and protected by PostgreSQL post-kickoff immutability triggers. Settled with exact 5-outcome quarter/integer Asian math and zero-quota Pinnacle closing CLV."
    >
      {!data ? (
        <div className={`${desk} text-sm text-rose-300`}>
          The public verified ledger is temporarily unavailable. Check Supabase connectivity.
        </div>
      ) : (
        <VerifiedLedgerBoard
          overall={data[0].overall}
          byMarket={data[0].byMarket}
          byLeague={data[0].byLeague}
          curve={data[0].curve}
          settledRows={data[1].rows}
          settledTotal={data[1].count}
          page={page}
          auditPreview={auditPreview}
        />
      )}
    </ForwardLayout>
  );
}
