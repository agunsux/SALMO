'use client';
import { useId, useState, type FormEvent } from 'react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { requestMagicLink } from '@/lib/auth/supabaseBrowser';
import { TelegramLink } from './MemberAccess';

export function MagicLinkForm({ locale, dict, invalidLink }: { locale: AppLocale; dict: EditorialDictionary; invalidLink: boolean }) {
  const id = useId();
  const [state, setState] = useState<'idle' | 'busy' | 'sent' | 'error'>('idle');
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (state === 'busy') return;
    const email = String(new FormData(e.currentTarget).get('email') ?? '');
    setState('busy');
    try { setState(await requestMagicLink(locale, email) ? 'sent' : 'error'); }
    catch { setState('error'); }
  }
  return state === 'sent' ? <div role="status" className="space-y-4"><p>{dict.member.inbox}</p><TelegramLink dict={dict} /></div>
    : <form onSubmit={submit} className="space-y-4">
      {invalidLink && state === 'idle' && <p role="alert">{dict.member.error}</p>}
      {state === 'error' && <p role="alert">{dict.member.error}</p>}
      <div><label htmlFor={id} className="block pb-1 text-sm font-semibold">{dict.member.email}</label>
        <input id={id} name="email" autoComplete="email" type="email" required maxLength={254} className="w-full rounded-lg border border-[var(--border-strong)] bg-[var(--bg-canvas)] p-3" /></div>
      <p className="text-xs text-[var(--text-secondary)]">{dict.member.notice}</p>
      <button disabled={state === 'busy'} aria-busy={state === 'busy'} className="rounded-full bg-[var(--accent-terracotta)] px-5 py-2.5 text-sm font-bold text-[#131712] disabled:opacity-50">{dict.member.send}</button>
    </form>;
}
