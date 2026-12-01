export interface MagicLinkClientResult {
  ok: boolean;
  error?: string;
}

export async function requestMagicLink(
  locale: string,
  rawEmail: string,
  options?: { next?: string; website?: string }
): Promise<MagicLinkClientResult> {
  const email = typeof rawEmail === 'string' ? rawEmail.trim().toLowerCase() : '';
  if (!email || email.length > 254 || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    return { ok: false, error: 'Please enter a valid email address.' };
  }

  try {
    const response = await fetch('/api/auth/magic-link', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email,
        locale,
        next: options?.next,
        website: options?.website ?? '',
      }),
    });

    const payload = (await response.json().catch(() => null)) as
      | { ok?: boolean; error?: string }
      | null;

    if (response.ok && payload?.ok) {
      return { ok: true };
    }
    return {
      ok: false,
      error: typeof payload?.error === 'string' ? payload.error : undefined,
    };
  } catch {
    return { ok: false };
  }
}
