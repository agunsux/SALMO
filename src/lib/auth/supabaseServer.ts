import { cache } from 'react';
import { cookies } from 'next/headers';
import { sessionClient } from './sessionClient';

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
    const client = await supabaseServer();
    if (!client) return null;
    const { data, error } = await client.auth.getUser();
    return !error && data.user?.email_confirmed_at ? data.user : null;
  } catch { return null; }
});
