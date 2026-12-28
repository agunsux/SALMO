import { publicLeagueCatalog } from '@/lib/mcp/salmoMcp';
import { checkPublicRateLimit, publicJson, preflight } from '@/lib/mcp/publicRest';

export const dynamic = 'force-dynamic';
export const OPTIONS = preflight;

export function GET(request: Request) {
  const rl = checkPublicRateLimit(request);
  if (!rl.allowed && rl.response) return rl.response;
  return publicJson(publicLeagueCatalog(), 300, rl.headers);
}
