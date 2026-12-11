import { getB2BProof } from '@/lib/b2b/signals';

export const dynamic = 'force-dynamic';

export async function GET() {
  try {
    const { sample } = await getB2BProof();
    const cache = 'public, s-maxage=300, stale-while-revalidate=600';
    return Response.json(sample, { headers: { 'Cache-Control': cache, 'CDN-Cache-Control': cache } });
  } catch {
    return Response.json({ error: 'Public settled sample unavailable' }, { status: 503, headers: { 'Cache-Control': 'no-store' } });
  }
}