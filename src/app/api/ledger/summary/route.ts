import { summary } from '@/lib/ledger/ledgerQueries';
import { PUBLIC_READ_CACHE_CONTROL } from '@/lib/ledger/openAccess';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const data = await summary();
    return Response.json(data, {
      headers: {
        'Cache-Control': PUBLIC_READ_CACHE_CONTROL,
        'CDN-Cache-Control': PUBLIC_READ_CACHE_CONTROL,
      },
    });
  } catch {
    return Response.json({ error: 'Ledger summary unavailable' }, { status: 503 });
  }
}
