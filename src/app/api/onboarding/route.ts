import { NextRequest, NextResponse } from 'next/server';
import { currentMember } from '@/lib/auth/supabaseServer';
import { isAdminUser } from '@/lib/auth/adminIdentity';
import {
  extractGeoAndDeviceFromHeaders,
  getWtpOptionsForTier,
  type PppTier,
} from '@/lib/pppTier';
import { validateOnboardingPayload } from '@/lib/onboarding/onboardingConfig';
import {
  ensureMemberProfile,
  markMemberOnboardingSkipped,
  saveMemberOnboardingAnswers,
} from '@/lib/onboarding/memberProfileService';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';

const PRIVATE_NO_STORE = {
  'Cache-Control': 'private, no-store, max-age=0',
  'CDN-Cache-Control': 'no-store',
  'Cloudflare-CDN-Cache-Control': 'no-store',
};

export async function GET(request: NextRequest) {
  const user = await currentMember();
  if (!user || !user.id || !user.email) {
    return NextResponse.json(
      { ok: false, error: 'UNAUTHENTICATED' },
      { status: 401, headers: PRIVATE_NO_STORE }
    );
  }

  if (isAdminUser(user)) {
    return NextResponse.json(
      { ok: true, needsOnboarding: false, isAdmin: true },
      { status: 200, headers: PRIVATE_NO_STORE }
    );
  }

  const geo = extractGeoAndDeviceFromHeaders((name) => request.headers.get(name));
  try {
    const profile = await ensureMemberProfile({
      userId: user.id,
      email: user.email,
      ...geo,
    });

    const pppTier: PppTier = profile?.ppp_tier ?? geo.pppTier;
    const countryCode = profile?.country_code ?? geo.countryCode;
    const needsOnboarding = profile
      ? profile.onboarding_completed_at === null && !profile.onboarding_skipped
      : true;

    return NextResponse.json(
      {
        ok: true,
        needsOnboarding,
        pppTier,
        countryCode,
        city: profile?.city ?? geo.city,
        deviceType: profile?.device_type ?? geo.deviceType,
        onboardingCompletedAt: profile?.onboarding_completed_at ?? null,
        onboardingSkipped: profile?.onboarding_skipped ?? false,
        wtpOptions: getWtpOptionsForTier(pppTier),
      },
      { status: 200, headers: PRIVATE_NO_STORE }
    );
  } catch (err) {
    console.error('[api/onboarding] GET failed:', err instanceof Error ? err.message : 'unknown');
    return NextResponse.json(
      { ok: false, error: 'ONBOARDING_STATUS_UNAVAILABLE' },
      { status: 503, headers: PRIVATE_NO_STORE }
    );
  }
}

export async function POST(request: NextRequest) {
  const user = await currentMember();
  if (!user || !user.id || !user.email) {
    return NextResponse.json(
      { ok: false, error: 'UNAUTHENTICATED' },
      { status: 401, headers: PRIVATE_NO_STORE }
    );
  }

  let rawBody: unknown;
  try {
    rawBody = await request.json();
  } catch {
    return NextResponse.json(
      { ok: false, error: 'INVALID_JSON' },
      { status: 400, headers: PRIVATE_NO_STORE }
    );
  }

  const geo = extractGeoAndDeviceFromHeaders((name) => request.headers.get(name));

  try {
    const existing = await ensureMemberProfile({
      userId: user.id,
      email: user.email,
      ...geo,
    });
    const effectivePppTier: PppTier = existing?.ppp_tier ?? geo.pppTier;
    const effectiveCountry = existing?.country_code ?? geo.countryCode;
    const effectiveCity = existing?.city ?? geo.city;

    const parsed = validateOnboardingPayload(rawBody, effectivePppTier);
    if (!parsed.ok) {
      return NextResponse.json(
        { ok: false, error: parsed.error },
        { status: parsed.status, headers: PRIVATE_NO_STORE }
      );
    }

    if (parsed.action === 'skip') {
      const updated = await markMemberOnboardingSkipped({
        userId: user.id,
        email: user.email,
        countryCode: effectiveCountry,
        city: effectiveCity,
        pppTier: effectivePppTier,
        deviceType: geo.deviceType,
      });
      return NextResponse.json(
        {
          ok: true,
          action: 'skip',
          onboardingSkipped: updated?.onboarding_skipped ?? true,
          needsOnboarding: false,
        },
        { status: 200, headers: PRIVATE_NO_STORE }
      );
    }

    const updated = await saveMemberOnboardingAnswers(
      {
        userId: user.id,
        email: user.email,
        countryCode: effectiveCountry,
        city: effectiveCity,
        pppTier: effectivePppTier,
        deviceType: geo.deviceType,
      },
      parsed.answers
    );

    return NextResponse.json(
      {
        ok: true,
        action: 'submit',
        pppTier: updated?.ppp_tier ?? effectivePppTier,
        willingnessToPay: updated?.willingness_to_pay ?? parsed.answers.willingness_to_pay,
        onboardingCompletedAt: updated?.onboarding_completed_at ?? new Date().toISOString(),
        needsOnboarding: false,
      },
      { status: 200, headers: PRIVATE_NO_STORE }
    );
  } catch (err) {
    console.error('[api/onboarding] POST failed:', err instanceof Error ? err.message : 'unknown');
    return NextResponse.json(
      { ok: false, error: 'ONBOARDING_SAVE_FAILED' },
      { status: 503, headers: PRIVATE_NO_STORE }
    );
  }
}
