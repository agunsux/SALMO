import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';
import { detectCountryFromHeaders } from '@/lib/pricing/pppEngine';
import {
  getLocalizedSubscribeSuccess,
  SlidingWindowRateLimiter,
  validateSubscriptionPayload,
} from '@/lib/gtm/subscribeValidation';

export const dynamic = 'force-dynamic';

const rateLimiter = new SlidingWindowRateLimiter(6, 60_000);

function getServiceClient() {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !serviceKey) return null;
  return createClient(url, serviceKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}

function resolveClientIp(request: NextRequest): string {
  const forwarded = request.headers.get('x-forwarded-for');
  if (forwarded) {
    const first = forwarded.split(',')[0]?.trim();
    if (first) return first;
  }
  return request.headers.get('x-real-ip')?.trim() || 'unknown';
}

export async function POST(request: NextRequest) {
  const ip = resolveClientIp(request);
  if (!rateLimiter.allow(ip)) {
    return NextResponse.json(
      { ok: false, error: 'Too many requests. Please wait a minute and try again.' },
      { status: 429 }
    );
  }

  let rawBody: unknown;
  try {
    rawBody = await request.json();
  } catch {
    return NextResponse.json(
      { ok: false, error: 'Invalid JSON request payload.' },
      { status: 400 }
    );
  }

  const parsed = validateSubscriptionPayload(rawBody);
  if (!parsed.ok) {
    return NextResponse.json(
      { ok: false, error: parsed.message },
      { status: parsed.status }
    );
  }

  const db = getServiceClient();
  if (!db) {
    return NextResponse.json(
      { ok: false, error: 'Subscription service is temporarily unavailable.' },
      { status: 503 }
    );
  }

  const countryCode =
    parsed.data.country_code ||
    detectCountryFromHeaders((h) => request.headers.get(h), parsed.data.locale);

  const { error } = await db.from('salmo_subscribers').upsert(
    {
      email: parsed.data.email,
      locale: parsed.data.locale,
      country_code: countryCode,
      channel_preference: parsed.data.channel_preference,
      intent: parsed.data.intent,
      source_path: parsed.data.source_path,
      is_active: true,
    },
    { onConflict: 'email' }
  );

  if (error) {
    console.error('[gtm] subscriber upsert failed:', error.code ?? 'unknown');
    return NextResponse.json(
      { ok: false, error: 'Unable to save subscription right now.' },
      { status: 503 }
    );
  }

  return NextResponse.json(
    {
      ok: true,
      intent: parsed.data.intent,
      locale: parsed.data.locale,
      message: getLocalizedSubscribeSuccess(parsed.data.locale, parsed.data.intent),
    },
    {
      status: 200,
      headers: { 'Cache-Control': 'no-store' },
    }
  );
}
