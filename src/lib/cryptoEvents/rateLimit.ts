import { createHash, randomBytes } from 'node:crypto';

// Separate quota from the football and public proof APIs.
const salt = randomBytes(16);
const buckets = new Map<string, number>();
let windowId = -1;

export function allowRadar(request: Request) {
  const now = Date.now();
  const minute = Math.floor(now / 60_000);
  if (minute !== windowId) { windowId = minute; buckets.clear(); }
  const ip = request.headers.get('cf-connecting-ip')?.trim() || request.headers.get('x-forwarded-for')?.split(',')[0]?.trim() || 'unknown';
  const key = createHash('sha256').update(salt).update(ip).digest('hex');
  const count = buckets.get(key) ?? 0;
  if (count >= 60 || (!buckets.has(key) && buckets.size >= 10_000)) return Math.ceil((60_000 - now % 60_000) / 1000);
  buckets.set(key, count + 1);
  return null;
}
