import { currentMember } from './supabaseServer';

export interface AdminUserLike {
  id?: string;
  email?: string | null;
  app_metadata?: Record<string, unknown> | null;
}

export type AdminSessionStatus =
  | { state: 'unauthenticated' }
  | { state: 'forbidden'; email: string }
  | { state: 'authorized'; email: string; userId: string };

/**
 * Pure server-side admin check.
 * - Fail-closed: unauthenticated users or missing ADMIN_EMAILS/role always return false.
 * - Inspects ONLY server-controlled `app_metadata.role` and server env `ADMIN_EMAILS`.
 * - NEVER trusts user-editable `user_metadata`.
 */
export function isAdminUser(
  user: AdminUserLike | null | undefined,
  env: Record<string, string | undefined> = process.env
): boolean {
  if (!user) return false;

  const role = typeof user.app_metadata?.role === 'string'
    ? user.app_metadata.role.trim().toLowerCase()
    : '';
  if (role === 'admin' || role === 'superadmin') {
    return true;
  }

  const email = user.email?.trim().toLowerCase();
  if (!email) return false;

  const allowlist = (env.ADMIN_EMAILS || '')
    .split(',')
    .map((entry) => entry.trim().toLowerCase())
    .filter(Boolean);

  return allowlist.includes(email);
}

export async function getAdminSessionStatus(): Promise<AdminSessionStatus> {
  const user = await currentMember();
  if (!user) {
    return { state: 'unauthenticated' };
  }

  const email = user.email?.trim().toLowerCase() || '';
  if (!isAdminUser(user)) {
    return { state: 'forbidden', email };
  }

  return {
    state: 'authorized',
    email,
    userId: user.id,
  };
}
