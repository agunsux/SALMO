import Link from 'next/link';
import { Lock, Send, ShieldCheck } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import type { GatedPick } from '@/lib/ledger/softGate';
import { isOpenPick } from '@/lib/ledger/softGate';
import { telegramHandle, telegramUrl } from '@/lib/config/community';
import { buildMatchSlug } from '@/lib/ledger/matchSlug';
import { EditorialPicksView } from './EditorialPicksView';

type Localized = { locale: AppLocale; dict: EditorialDictionary };

export function TelegramLink({ dict }: Pick<Localized, 'dict'>) {
  return <a className="inline-flex items-center gap-2 text-xs font-semibold text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] hover:underline"
    href={telegramUrl} target="_blank" rel="noopener noreferrer">
    <Send className="size-3.5" aria-hidden="true" />{dict.member.telegram} ({telegramHandle})
  </a>;
}

export function UnlockCard({ locale, dict }: Localized) {
  return <Link href={`/${locale}/login`} className="bento-card flex items-center gap-3 border-[var(--accent-terracotta-border)] p-5 hover:bg-[var(--accent-terracotta-soft)]">
    <Lock className="size-5 shrink-0 text-[var(--accent-terracotta)]" aria-hidden="true" />
    <span><strong className="block text-[var(--accent-terracotta)]">{dict.member.unlock}</strong>
      <small className="text-[var(--text-secondary)]">{dict.member.unlockDetail}</small></span>
  </Link>;
}

export function MemberSlate({ locale, dict, picks, member, openAccess = false, settledByLeague }: Localized & {
  picks: GatedPick[]; member: boolean; openAccess?: boolean; settledByLeague: Record<string, number>;
}) {
  const locked = openAccess ? [] : picks.filter(p => p.isLocked);
  return <div className="space-y-5">
    {(member || openAccess) && <div className="bento-card flex flex-wrap items-center justify-between gap-3 p-4">
      <strong className="inline-flex items-center gap-2 text-[var(--quant-positive)]">
        <ShieldCheck className="size-4" />
        {openAccess ? '100% Free Public Access · Full Slate Unlocked' : dict.member.active}
      </strong>
      <TelegramLink dict={dict} />
    </div>}
    <EditorialPicksView
      locale={locale}
      dict={dict}
      picks={picks.filter(isOpenPick)}
      settledByLeague={settledByLeague}
      openAccess={openAccess}
    />
    {locked.length > 0 && <section className="space-y-3" aria-label={dict.member.pending}>
      <UnlockCard locale={locale} dict={dict} />
      <ul className="grid gap-3 sm:grid-cols-2">
        {locked.map(p => <li key={p.pick_id} className="bento-card p-4">
          <p className="text-xs text-[var(--text-secondary)]">{p.league_name} · {new Date(p.kickoff_utc).toLocaleString(locale, { timeZone: 'UTC', dateStyle: 'medium', timeStyle: 'short' })} UTC</p>
          <Link href={`/${locale}/match/${buildMatchSlug(p)}`} className="mt-1 block font-semibold text-[var(--text-primary)] hover:text-[var(--accent-terracotta)] hover:underline">{p.home_team} vs {p.away_team}</Link>
          <span className="font-quant text-xs text-[var(--quant-positive)]">{Number(p.ev_pct) >= 0 ? '+' : ''}{Number(p.ev_pct).toFixed(2)}% EV</span>
        </li>)}
      </ul>
    </section>}
  </div>;
}
