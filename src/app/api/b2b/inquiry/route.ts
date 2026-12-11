import type { NextRequest } from 'next/server';
import { b2bDb } from '@/lib/b2b/signals';
import { inquiryAttribution, makeDailyLimiter, readObject, validateInquiry } from '@/lib/b2b/inquiries';

const allow = makeDailyLimiter();
const headers = { 'Cache-Control': 'private, no-store' };
const fail = (error: string, status: number) => Response.json({ ok: false, error }, { status, headers });

export async function POST(request: NextRequest) {
  if (!allow(request.headers)) return fail('RATE_LIMITED', 429);
  const body = await readObject(request).catch(() => null);
  const input = body && validateInquiry(body);
  if (!input) return fail('INVALID_INQUIRY', 400);
  try {
    const attribution = inquiryAttribution(request.cookies.get('salmo_attr')?.value, request.headers.get('cf-ipcountry'));
    const { error } = await b2bDb().from('salmo_b2b_inquiries').insert({ ...input, ...attribution });
    if (error) throw error;
    // Existing analytics event_type CHECK does not allow b2b_inquiry_submitted.
    return Response.json({ ok: true }, { status: 201, headers });
  } catch {
    return fail('INQUIRY_UNAVAILABLE', 503);
  }
}