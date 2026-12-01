'use server';

import { isAppLocale } from '@/i18n/locales';
import { SITE_ORIGIN } from '@/lib/seo/metadata';
import { supabaseServer } from './supabaseServer';

export async function requestMagicLink(locale: string, rawEmail: string): Promise<boolean> {
  if (!isAppLocale(locale) || typeof rawEmail !== 'string') return false;
  const email = rawEmail.trim().toLowerCase();
  if (email.length > 254 || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return false;
  try {
    const client = await supabaseServer();
    if (!client) return false;
    const { error } = await client.auth.signInWithOtp({
      email, options: { emailRedirectTo: `${SITE_ORIGIN}/auth/callback?next=/${locale}/picks` },
    });
    return !error;
  } catch { return false; }
}
