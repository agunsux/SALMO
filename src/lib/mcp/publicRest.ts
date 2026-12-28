import { createHash, randomBytes } from 'node:crypto';

export const readOnlyCors = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'GET, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, Accept',
};

export const PUBLIC_RATE_LIMIT = {
  maxRequests: 60,
  windowSeconds: 60,
} as const;

const RATE_LIMIT_WINDOW_MS = PUBLIC_RATE_LIMIT.windowSeconds * 1000;
const RATE_LIMIT_MAX_BUCKETS = 10_000;
const ipSalt = randomBytes(32).toString('hex');
const rateBuckets = new Map<string, { window: number; count: number }>();

export function extractClientIp(request: Request): string {
  const cfIp = request.headers.get('cf-connecting-ip')?.trim();
  if (cfIp) return cfIp;
  const xff = request.headers.get('x-forwarded-for');
  if (xff) {
    const first = xff.split(',')[0]?.trim();
    if (first) return first;
  }
  return 'unknown';
}

export function resetPublicRateLimitForTests(): void {
  rateBuckets.clear();
}

export function checkPublicRateLimit(request?: Request): {
  allowed: boolean;
  headers: Record<string, string>;
  response?: Response;
} {
  if (!request) {
    return {
      allowed: true,
      headers: {
        'X-RateLimit-Limit': String(PUBLIC_RATE_LIMIT.maxRequests),
      },
    };
  }

  const now = Date.now();
  const windowIdx = Math.floor(now / RATE_LIMIT_WINDOW_MS);
  const day = new Date(now).toISOString().slice(0, 10);
  const ip = extractClientIp(request);
  const key = createHash('sha256').update(`${ipSalt}:${day}:${ip}`).digest('hex');

  for (const [bucketKey, bucket] of rateBuckets) {
    if (bucket.window < windowIdx) rateBuckets.delete(bucketKey);
  }
  if (!rateBuckets.has(key) && rateBuckets.size >= RATE_LIMIT_MAX_BUCKETS) {
    const oldest = rateBuckets.keys().next().value;
    if (oldest !== undefined) rateBuckets.delete(oldest);
  }

  const current = rateBuckets.get(key);
  const count = current && current.window === windowIdx ? current.count + 1 : 1;
  rateBuckets.set(key, { window: windowIdx, count });

  if (count > PUBLIC_RATE_LIMIT.maxRequests) {
    const nextWindowMs = (windowIdx + 1) * RATE_LIMIT_WINDOW_MS;
    const retryAfterSeconds = Math.max(1, Math.ceil((nextWindowMs - now) / 1000));
    const headers: Record<string, string> = {
      ...readOnlyCors,
      'Cache-Control': 'no-store',
      'Retry-After': String(retryAfterSeconds),
      'X-RateLimit-Limit': String(PUBLIC_RATE_LIMIT.maxRequests),
      'X-RateLimit-Remaining': '0',
    };
    return {
      allowed: false,
      headers,
      response: Response.json(
        {
          error: 'Rate limit exceeded. Retry after the indicated delay.',
          code: 'RATE_LIMITED',
          retry_after_seconds: retryAfterSeconds,
        },
        { status: 429, headers },
      ),
    };
  }

  const remaining = Math.max(0, PUBLIC_RATE_LIMIT.maxRequests - count);
  return {
    allowed: true,
    headers: {
      'X-RateLimit-Limit': String(PUBLIC_RATE_LIMIT.maxRequests),
      'X-RateLimit-Remaining': String(remaining),
    },
  };
}

export function publicJson(
  value: unknown,
  seconds = 300,
  extraHeaders: Record<string, string> = {},
) {
  return Response.json(value, {
    headers: {
      ...readOnlyCors,
      'Cache-Control': `public, s-maxage=${seconds}, stale-while-revalidate=300`,
      ...extraHeaders,
    },
  });
}

export function preflight() {
  return new Response(null, { status: 204, headers: readOnlyCors });
}
