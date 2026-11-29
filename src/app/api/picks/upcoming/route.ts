import { upcoming } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const picks = await upcoming();
    return Response.json(
      {
        generatedAtUtc: new Date().toISOString(),
        totalPublished: picks.length,
        highConfidenceCount: picks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length,
        picks,
      },
      {
        headers: { 'Cache-Control': 'no-store' },
      }
    );
  } catch {
    return Response.json({ error: 'Upcoming picks unavailable' }, { status: 503 });
  }
}
