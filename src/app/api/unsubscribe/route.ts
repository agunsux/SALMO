import { NextRequest, NextResponse } from 'next/server';
import { createClient } from '@supabase/supabase-js';
import { isValidUnsubscribeToken } from '@/lib/gtm/subscribeValidation';

export const dynamic = 'force-dynamic';

function getServiceClient() {
  const url = process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL;
  const serviceKey = process.env.SUPABASE_SERVICE_ROLE_KEY;
  if (!url || !serviceKey) return null;
  return createClient(url, serviceKey, {
    auth: { persistSession: false, autoRefreshToken: false },
  });
}

function renderHtml(title: string, body: string, status = 200) {
  const html = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>${title} — SALMO</title>
  <style>
    body { margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #161513; color: #F5F2EB; display: grid; place-items: center; min-height: 100vh; padding: 24px; }
    .card { max-width: 480px; width: 100%; background: #1F1D1A; border: 1px solid #332F2A; border-radius: 14px; padding: 28px; }
    .eyebrow { color: #C85A32; font-size: 11px; letter-spacing: 0.18em; text-transform: uppercase; font-weight: 700; }
    h1 { font-size: 22px; margin: 10px 0 12px; }
    p { color: #B8B0A4; font-size: 14px; line-height: 1.6; margin: 0 0 20px; }
    a { display: inline-block; background: #C85A32; color: #fff; text-decoration: none; padding: 10px 18px; border-radius: 999px; font-size: 13px; font-weight: 600; }
  </style>
</head>
<body>
  <main class="card">
    <div class="eyebrow">SALMO · Subscription Preferences</div>
    <h1>${title}</h1>
    <p>${body}</p>
    <a href="/en/ledger">Return to Public Ledger</a>
  </main>
</body>
</html>`;
  return new NextResponse(html, {
    status,
    headers: { 'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store' },
  });
}

export async function GET(request: NextRequest) {
  const token = request.nextUrl.searchParams.get('token')?.trim() ?? '';
  const wantsJson = (request.headers.get('accept') ?? '').includes('application/json');

  if (!isValidUnsubscribeToken(token)) {
    if (wantsJson) {
      return NextResponse.json({ ok: false, error: 'Invalid unsubscribe token.' }, { status: 400 });
    }
    return renderHtml(
      'Invalid unsubscribe link',
      'This unsubscribe link is malformed or incomplete. No changes were made.',
      400
    );
  }

  const db = getServiceClient();
  if (!db) {
    if (wantsJson) {
      return NextResponse.json({ ok: false, error: 'Unsubscribe service unavailable.' }, { status: 503 });
    }
    return renderHtml(
      'Service temporarily unavailable',
      'We could not process your unsubscribe request right now. Please try again shortly.',
      503
    );
  }

  const { data, error } = await db
    .from('salmo_subscribers')
    .update({ is_active: false })
    .eq('unsubscribe_token', token.toLowerCase())
    .select('id')
    .maybeSingle();

  if (error) {
    console.error('[gtm] unsubscribe failed:', error.code ?? 'unknown');
    if (wantsJson) {
      return NextResponse.json({ ok: false, error: 'Unable to update subscription.' }, { status: 503 });
    }
    return renderHtml('Unable to process request', 'Please try again in a few moments.', 503);
  }

  if (!data) {
    if (wantsJson) {
      return NextResponse.json({ ok: true, unsubscribed: false, message: 'Token not found or already inactive.' });
    }
    return renderHtml(
      'Already unsubscribed',
      'This subscription is already inactive or no longer exists in our records.'
    );
  }

  if (wantsJson) {
    return NextResponse.json({ ok: true, unsubscribed: true, message: 'You have been unsubscribed.' });
  }
  return renderHtml(
    'You have been unsubscribed',
    'Your email has been opted out of all SALMO weekly ledger digests and early-access notifications.'
  );
}
