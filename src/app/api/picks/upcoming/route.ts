import { currentMember } from '@/lib/auth/supabaseServer';
import { softGate } from '@/lib/ledger/softGate';
import { upcoming } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const [rows, member] = await Promise.all([upcoming(), currentMember()]);
    const picks = softGate(rows, Boolean(member));
    return Response.json(
      {
        picks,
        total: picks.length,
        highConfidenceCount: picks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length,
        generatedAtUtc: new Date().toISOString(),
      },
      { headers: { 'Cache-Control': 'private, no-store' } }
    );
  } catch {
    return Response.json({ error: 'Upcoming picks unavailable' }, { status: 503 });
  }
}
