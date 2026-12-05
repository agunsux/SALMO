import { cache } from 'react';
import { cookies } from 'next/headers';
import { sessionClient } from './sessionClient';

const SUPABASE_AUTH_COOKIE_RE = /^sb-.*-auth-token(?:\.\d+)?$/;

export async function supabaseServer() {
  const jar = await cookies();
  return sessionClient({
    getAll: () => jar.getAll(),
    setAll: (updates) => {
      try { for (const { name, value, options } of updates) jar.set(name, value, options); }
      catch { /* Middleware writes refreshed cookies for Server Components. */ }
    },
  });
}

export const currentMember = cache(async () => {
  try {
    const jar = await cookies();
    if (!jar.getAll().some(({ name }) => SUPABASE_AUTH_COOKIE_RE.test(name))) {
      return null;
    }
    const client = sessionClient({
      getAll: () => jar.getAll(),
      setAll: (updates) => {
        try { for (const { name, value, options } of updates) jar.set(name, value, options); }
        catch { /* Middleware writes refreshed cookies for Server Components. */ }
      },
    });
    if (!client) return null;
    const { data, error } = await client.auth.getUser();
    return !error && data.user?.email_confirmed_at ? data.user : null;
  } catch { return null; }
});
