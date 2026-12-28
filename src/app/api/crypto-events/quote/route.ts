import { getDeribit } from '@/lib/cryptoEvents/feed';
import { manualQuote, number } from '@/lib/cryptoEvents/pricing';

export const dynamic = 'force-dynamic';
const headers = { 'Cache-Control': 'no-store' };

export async function GET(request: Request) {
  const q = new URL(request.url).searchParams;
  const asset = q.get('asset')?.toUpperCase();
  const strike = number(q.get('strike')), hours = number(q.get('hours')), ask = number(q.get('ask') ?? q.get('poly_ask'));
  const no = q.get('no_ask'), noAsk = number(no);
  if ((asset !== 'BTC' && asset !== 'ETH') || strike === null || strike <= 0 || hours === null || hours < 0.5 || hours > 840 ||
      ask === null || ask < 0.01 || ask > 0.99 || (no !== null && (noAsk === null || noAsk < 0.01 || noAsk > 0.99))) {
    return Response.json({ error: 'Use BTC or ETH, positive strike, 0.5–840 hours, and asks from 0.01 to 0.99.' }, { status: 400, headers });
  }
  const snapshot = await getDeribit(asset);
  const result = snapshot.data && manualQuote(snapshot.data.options, snapshot.data.spot, asset, strike, hours, ask, Date.now(), noAsk);
  return result ? Response.json({ ...result, deribit_health: snapshot.health }, { headers })
    : Response.json({ error: 'Deribit reference unavailable; retry shortly.', deribit_health: snapshot.health }, { status: 503, headers });
}
