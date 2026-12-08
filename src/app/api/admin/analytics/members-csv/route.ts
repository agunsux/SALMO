import { NextRequest, NextResponse } from 'next/server';
import { getAdminSessionStatus } from '@/lib/auth/adminSession';
import { parseAnalyticsExcludedEmails } from '@/lib/auth/adminIdentity';
import { listAllMemberProfiles } from '@/lib/onboarding/memberProfileService';
import { buildMemberProfilesCsv } from '@/lib/onboarding/gtmAnalytics';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const PRIVATE_NO_STORE = {
  'Cache-Control': 'private, no-store, max-age=0',
  'CDN-Cache-Control': 'no-store',
  'Cloudflare-CDN-Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
};

export async function GET(request: NextRequest) {
  const sp = request.nextUrl.searchParams;
  if (sp.has('key') || sp.has('token') || sp.has('secret')) {
    return NextResponse.json(
      { ok: false, error: 'QUERY_PARAMETER_AUTH_PROHIBITED' },
      { status: 401, headers: PRIVATE_NO_STORE }
    );
  }

  const sessionStatus = await getAdminSessionStatus();
  if (sessionStatus.state !== 'authorized') {
    const forbidden = sessionStatus.state === 'forbidden';
    return NextResponse.json(
      { ok: false, error: forbidden ? 'FORBIDDEN_ADMIN_ONLY' : 'UNAUTHENTICATED' },
      { status: forbidden ? 403 : 401, headers: PRIVATE_NO_STORE }
    );
  }

  try {
    const profiles = await listAllMemberProfiles();
    const excludedEmailSet = new Set(parseAnalyticsExcludedEmails(process.env));
    const nonExcludedProfiles = profiles.filter(
      (p) => !excludedEmailSet.has((p.email || '').trim().toLowerCase())
    );
    const csv = buildMemberProfilesCsv(nonExcludedProfiles);
    const today = new Date().toISOString().slice(0, 10);
    return new NextResponse(csv, {
      status: 200,
      headers: {
        ...PRIVATE_NO_STORE,
        'Content-Type': 'text/csv; charset=utf-8',
        'Content-Disposition': `attachment; filename="salmo-member-profiles-${today}.csv"`,
      },
    });
  } catch (err) {
    console.error('[api/admin/analytics/members-csv] export failed:', err instanceof Error ? err.message : 'unknown');
    return NextResponse.json(
      { ok: false, error: 'CSV_EXPORT_UNAVAILABLE' },
      { status: 503, headers: PRIVATE_NO_STORE }
    );
  }
}
