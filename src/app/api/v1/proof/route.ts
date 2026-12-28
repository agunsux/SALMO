import { publicLiveProof } from '@/lib/mcp/salmoMcp';
import { checkPublicRateLimit, publicJson, preflight, readOnlyCors } from '@/lib/mcp/publicRest';

export const dynamic = 'force-dynamic';
export const OPTIONS = preflight;

export async function GET(request: Request) {
  const rl = checkPublicRateLimit(request);
  if (!rl.allowed && rl.response) return rl.response;
  try {
    return publicJson(await publicLiveProof(), 60, rl.headers);
  } catch {
    return Response.json({ error: 'Public calibration evidence unavailable' }, {
      status: 503,
      headers: { ...readOnlyCors, 'Cache-Control': 'no-store', ...rl.headers },
    });
  }
}
