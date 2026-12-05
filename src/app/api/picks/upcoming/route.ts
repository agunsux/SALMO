import { currentMember } from '@/lib/auth/supabaseServer';
import { isPublicOpenAccess, PUBLIC_READ_CACHE_CONTROL } from '@/lib/ledger/openAccess';
import { softGate } from '@/lib/ledger/softGate';
import { upcoming } from '@/lib/ledger/ledgerQueries';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const openAccess = isPublicOpenAccess();
    const [rows, member] = await Promise.all([
      upcoming(),
      openAccess ? Promise.resolve(null) : currentMember(),
    ]);
    const picks = softGate(rows, openAccess || Boolean(member));
    const cacheHeaders: Record<string, string> = openAccess
      ? {
          'Cache-Control': PUBLIC_READ_CACHE_CONTROL,
          'CDN-Cache-Control': PUBLIC_READ_CACHE_CONTROL,
        }
      : { 'Cache-Control': 'private, no-store' };

    return Response.json(
      {
        picks,
        total: picks.length,
        highConfidenceCount: picks.filter((p) => p.confidence_tier === 'HIGH_CONFIDENCE').length,
        openAccess,
        generatedAtUtc: new Date().toISOString(),
      },
      { headers: cacheHeaders }
    );
  } catch {
    return Response.json({ error: 'Upcoming picks unavailable' }, { status: 503 });
  }
}
