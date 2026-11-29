import { upcoming } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const picks = await upcoming();
    return Response.json(
      {
        picks,
        total: picks.length,
        highConfidenceCount: picks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length,
        generatedAtUtc: new Date().toISOString(),
      },
      { headers: { 'Cache-Control': 'no-store' } }
    );
  } catch {
    return Response.json({ error: 'Upcoming picks unavailable' }, { status: 503 });
  }
}
