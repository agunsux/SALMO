'use client';

import { useId, useState, type FormEvent } from 'react';
import { AlertCircle, CheckCircle2 } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { requestMagicLink } from '@/lib/auth/supabaseBrowser';
import { TelegramLink } from './MemberAccess';

export function MagicLinkForm({
  locale,
  dict,
  invalidLink,
  nextPath,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  invalidLink: boolean;
  nextPath?: string;
}) {
  const id = useId();
  const [state, setState] = useState<'idle' | 'busy' | 'sent' | 'error'>('idle');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [lastEmail, setLastEmail] = useState<string>('');

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (state === 'busy') return;
    const formData = new FormData(e.currentTarget);
    const email = String(formData.get('email') ?? '').trim();
    const website = String(formData.get('website') ?? '');
    setLastEmail(email);
    setErrorMessage(null);
    setState('busy');

    try {
      const result = await requestMagicLink(locale, email, { next: nextPath, website });
      if (result.ok) {
        setState('sent');
      } else {
        setErrorMessage(result.error ?? dict.member.error);
        setState('error');
      }
    } catch {
      setErrorMessage(dict.member.error);
      setState('error');
    }
  }

  if (state === 'sent') {
    return (
      <div
        role="status"
        className="space-y-4 rounded-xl border border-[var(--quant-positive-border)] bg-[var(--quant-positive-soft)] p-4 text-[var(--text-primary)]"
      >
        <div className="flex items-start gap-2.5">
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-[var(--quant-positive)]" aria-hidden="true" />
          <div className="space-y-1 text-sm">
            <p className="font-semibold text-[var(--text-primary)]">{dict.member.inbox}</p>
            {lastEmail && (
              <p className="font-quant text-xs text-[var(--text-secondary)]">
                Sent to {lastEmail} · expires in 1 hour.
              </p>
            )}
          </div>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-hairline)] pt-3">
          <TelegramLink dict={dict} />
          <button
            type="button"
            onClick={() => {
              setState('idle');
              setErrorMessage(null);
            }}
            className="text-xs font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {dict.member.send}
          </button>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      {/* Hidden honeypot field */}
      <div className="hidden" aria-hidden="true">
        <label htmlFor={`${id}-website`}>Website</label>
        <input id={`${id}-website`} name="website" type="text" tabIndex={-1} autoComplete="off" />
      </div>

      {invalidLink && state === 'idle' && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-[var(--quant-negative-border)] bg-[var(--quant-negative-soft)] px-3.5 py-3 text-xs leading-relaxed text-[var(--quant-negative)]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{dict.member.error}</span>
        </div>
      )}

      {state === 'error' && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-[var(--quant-negative-border)] bg-[var(--quant-negative-soft)] px-3.5 py-3 text-xs leading-relaxed text-[var(--quant-negative)]"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{errorMessage ?? dict.member.error}</span>
        </div>
      )}

      <div>
        <label
          htmlFor={id}
          className="block pb-1.5 text-sm font-semibold text-[var(--text-primary)]"
        >
          {dict.member.email}
        </label>
        <input
          id={id}
          name="email"
          autoComplete="email"
          type="email"
          required
          maxLength={254}
          defaultValue={lastEmail}
          placeholder="you@example.com"
          className="w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg-canvas)] px-3.5 py-3 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:border-[var(--accent-terracotta)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-terracotta-soft)]"
        />
      </div>

      <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
        {dict.member.notice}
      </p>

      <button
        type="submit"
        disabled={state === 'busy'}
        aria-busy={state === 'busy'}
        className="inline-flex min-h-[42px] items-center justify-center rounded-full bg-[var(--accent-terracotta)] px-6 py-2.5 text-sm font-bold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)] disabled:opacity-50"
      >
        {state === 'busy' ? 'Sending...' : dict.member.send}
      </button>
    </form>
  );
}
