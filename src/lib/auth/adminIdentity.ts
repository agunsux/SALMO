// Shared by Edge middleware and the server session guard. No server-only imports.
export interface AdminUserLike {
  id?: string;
  email?: string | null;
  app_metadata?: Record<string, unknown> | null;
}

export function isAdminUser(
  user: AdminUserLike | null | undefined,
  env: Record<string, string | undefined> = process.env
): boolean {
  if (!user) return false;
  const role = typeof user.app_metadata?.role === 'string'
    ? user.app_metadata.role.trim().toLowerCase()
    : '';
  if (role === 'admin' || role === 'superadmin') return true;
  const email = user.email?.trim().toLowerCase();
  if (!email) return false;
  return (env.ADMIN_EMAILS || '').split(',')
    .some((entry) => entry.trim().toLowerCase() === email);
}