import { b2bDb, sha256 } from '@/lib/b2b/signals';

export const dynamic = 'force-dynamic';
const headers = { 'Cache-Control': 'private, no-store', 'X-Robots-Tag': 'noindex' };
const prelaunch = 'B2B Signals API is currently in pre-launch validation gate (target 150-200 settled picks). Use /api/v1/signals/sample for schema inspection.';

export async function GET(request: Request) {
  if (process.env.B2B_API_ENABLED !== 'true') return Response.json({ error: prelaunch }, { status: 503, headers });
  const key = request.headers.get('x-salmo-api-key');
  const unauthorized = () => Response.json({ error: 'Invalid API key' }, { status: 401, headers });
  if (!key || key.length > 256) return unauthorized();
  try {
    const { data, error } = await b2bDb().from('salmo_b2b_api_keys').select('id')
      .eq('key_hash_sha256', sha256(key)).eq('is_active', true)
      .or(`expires_at.is.null,expires_at.gt.${new Date().toISOString()}`).maybeSingle();
    if (error) throw error;
    if (!data) return unauthorized();
    return Response.json({ error: 'API key accepted; the production feed is not provisioned.' }, { status: 503, headers });
  } catch {
    return Response.json({ error: 'API key validation unavailable' }, { status: 503, headers });
  }
}