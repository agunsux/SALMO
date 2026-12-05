import { currentMember } from './supabaseServer';
import { isAdminUser } from './adminIdentity';
export { isAdminUser, type AdminUserLike } from './adminIdentity';

export type AdminSessionStatus =
  | { state: 'unauthenticated' }
  | { state: 'forbidden'; email: string }
  | { state: 'authorized'; email: string; userId: string };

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
