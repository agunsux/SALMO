import { publicLeagueCatalog } from '@/lib/mcp/salmoMcp';
import { checkPublicRateLimit, publicJson, preflight } from '@/lib/mcp/publicRest';

export const dynamic = 'force-dynamic';
export const OPTIONS = preflight;

export function GET(request: Request) {
  const rl = checkPublicRateLimit(request);
  if (!rl.allowed && rl.response) {
    rl.response.headers.set('Content-Type', 'application/json; charset=utf-8');
    return rl.response;
  }
  try {
    return publicJson(publicLeagueCatalog(), 300, { ...rl.headers, 'Content-Type': 'application/json; charset=utf-8' });
  } catch {
    return Response.json({ error: 'Public data unavailable' }, { status: 503, headers: { ...rl.headers, 'Cache-Control': 'no-store', 'Content-Type': 'application/json; charset=utf-8' } });
  }
}
