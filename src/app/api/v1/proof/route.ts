import { publicLiveProof } from '@/lib/mcp/salmoMcp';
import { publicJson, preflight, readOnlyCors } from '@/lib/mcp/publicRest';

export const dynamic = 'force-dynamic';
export const OPTIONS = preflight;

export async function GET() {
  try {
    return publicJson(await publicLiveProof(), 60);
  } catch {
    return Response.json({ error: 'Public calibration evidence unavailable' }, {
      status: 503, headers: { ...readOnlyCors, 'Cache-Control': 'no-store' },
    });
  }
}
