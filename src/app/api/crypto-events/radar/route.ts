import { getRadar } from '@/lib/cryptoEvents/feed';
import { allowRadar } from '@/lib/cryptoEvents/rateLimit';

export const dynamic = 'force-dynamic';

export async function GET(request: Request) {
  const retryAfter = allowRadar(request);
  if (retryAfter !== null) return Response.json({ error: 'Rate limit exceeded' }, { status: 429,
    headers: { 'Cache-Control': 'no-store', 'Retry-After': String(retryAfter) } });
  const radar = await getRadar();
  const ready = radar.venue_health.deribit === 'ok' && radar.venue_health.kalshi === 'ok' && radar.venue_health.polymarket !== 'loading';
  return Response.json(radar, { headers: { 'Cache-Control': ready ? 'public, s-maxage=60, stale-while-revalidate=180' : 'no-store' } });
}
