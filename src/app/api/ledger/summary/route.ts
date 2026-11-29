import { loadWalkForwardAudit, summary } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const data = await summary();
    return Response.json(
      {
        ...data,
        walkForwardAudit: loadWalkForwardAudit(),
      },
      {
        headers: { 'Cache-Control': 'public, s-maxage=30, stale-while-revalidate=60' },
      }
    );
  } catch {
    return Response.json({ error: 'Ledger summary unavailable' }, { status: 503 });
  }
}
