import { NextRequest, NextResponse } from 'next/server';
import { getAdminSessionStatus } from '@/lib/auth/adminSession';
import { verifyAdminRequest } from '@/lib/auth/adminAuth';
import { parseAnalyticsRange } from '@/lib/analytics/analyticsCore';
import { getAdminAnalyticsSummary } from '@/lib/analytics/analyticsQueries';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const PRIVATE_NO_STORE = {
  'Cache-Control': 'private, no-store, max-age=0',
  'CDN-Cache-Control': 'no-store',
  'Cloudflare-CDN-Cache-Control': 'no-store',
};

export async function GET(request: NextRequest) {
  // Prohibit query-parameter credentials
  const sp = request.nextUrl.searchParams;
  if (sp.has('key') || sp.has('token') || sp.has('secret')) {
    return NextResponse.json(
      { ok: false, error: 'QUERY_PARAMETER_AUTH_PROHIBITED' },
      { status: 401, headers: PRIVATE_NO_STORE }
    );
  }

  // Primary: SSR cookie session check; secondary: Bearer token via hardened adminAuth
  const sessionStatus = await getAdminSessionStatus();
  if (sessionStatus.state !== 'authorized') {
    const hasBearer = Boolean(request.headers.get('authorization')?.startsWith('Bearer '));
    if (hasBearer) {
      const bearerRes = await verifyAdminRequest(request);
      if (!bearerRes.authorized) {
        return NextResponse.json(
          { ok: false, error: bearerRes.reason || 'UNAUTHORIZED' },
          { status: bearerRes.statusCode, headers: PRIVATE_NO_STORE }
        );
      }
    } else {
      return NextResponse.json(
        {
          ok: false,
          error: sessionStatus.state === 'forbidden' ? 'FORBIDDEN_ADMIN_ONLY' : 'UNAUTHENTICATED',
        },
        {
          status: sessionStatus.state === 'forbidden' ? 403 : 401,
          headers: PRIVATE_NO_STORE,
        }
      );
    }
  }

  const range = parseAnalyticsRange(sp.get('range'));
  try {
    const summary = await getAdminAnalyticsSummary(range);
    return NextResponse.json({ ok: true, data: summary }, { status: 200, headers: PRIVATE_NO_STORE });
  } catch (err) {
    console.error('[api/admin/analytics] query failed:', err instanceof Error ? err.message : 'unknown');
    return NextResponse.json(
      { ok: false, error: 'ANALYTICS_UNAVAILABLE' },
      { status: 503, headers: PRIVATE_NO_STORE }
    );
  }
}
