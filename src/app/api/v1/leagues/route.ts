import { publicLeagueCatalog } from '@/lib/mcp/salmoMcp';
import { publicJson, preflight } from '@/lib/mcp/publicRest';

export const dynamic = 'force-dynamic';
export const OPTIONS = preflight;
export function GET() { return publicJson(publicLeagueCatalog()); }
