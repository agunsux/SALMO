// Shared by Edge middleware and the server session guard. No server-only imports.
export interface AdminUserLike {
  id?: string;
  email?: string | null;
  app_metadata?: Record<string, unknown> | null;
}

function stripOuterQuoteIfWholeWrapper(value: string): string {
  const trimmed = value.trim();
  if (trimmed.length >= 2) {
    const first = trimmed[0];
    const last = trimmed[trimmed.length - 1];
    if ((first === '"' || first === "'") && first === last) {
      const inner = trimmed.slice(1, -1);
      if (!inner.includes(first)) {
        return inner.trim();
      }
    }
  }
  return trimmed;
}

function stripWrappingQuotes(value: string): string {
  let out = value.trim();
  while (
    out.length >= 2 &&
    ((out.startsWith('"') && out.endsWith('"')) || (out.startsWith("'") && out.endsWith("'")))
  ) {
    out = out.slice(1, -1).trim();
  }
  return out;
}

export function parseAdminEmails(raw: string | undefined | null): string[] {
  const cleaned = stripOuterQuoteIfWholeWrapper(raw || '');
  if (!cleaned) return [];
  return cleaned
    .split(',')
    .map((entry) => stripWrappingQuotes(entry).toLowerCase())
    .filter(Boolean);
}

export function parseAnalyticsExcludedEmails(
  env: Record<string, string | undefined> = process.env
): string[] {
  return Array.from(
    new Set([
      ...parseAdminEmails(env.ADMIN_EMAILS),
      ...parseAdminEmails(env.ANALYTICS_EXCLUDED_EMAILS),
    ])
  );
}

export function isAdminUser(
  user: AdminUserLike | null | undefined,
  env: Record<string, string | undefined> = process.env
): boolean {
  if (!user) return false;
  const role =
    typeof user.app_metadata?.role === 'string'
      ? stripWrappingQuotes(user.app_metadata.role).toLowerCase()
      : '';
  if (role === 'admin' || role === 'superadmin') return true;
  const email = user.email?.trim().toLowerCase();
  if (!email) return false;
  return parseAdminEmails(env.ADMIN_EMAILS).includes(email);
}

export function isAnalyticsExcludedUser(
  user: AdminUserLike | null | undefined,
  env: Record<string, string | undefined> = process.env
): boolean {
  if (isAdminUser(user, env)) return true;
  const email = user?.email?.trim().toLowerCase();
  if (!email) return false;
  return parseAnalyticsExcludedEmails(env).includes(email);
}
