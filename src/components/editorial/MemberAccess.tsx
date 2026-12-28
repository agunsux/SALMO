import { formatMarketLabel } from '@/lib/markets/marketLabels';
import Link from 'next/link';
import { BarChart3, Lock, Send, ShieldCheck } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import type { GatedPick, LockedPick } from '@/lib/ledger/softGate';
import { isOpenPick } from '@/lib/ledger/softGate';
import type { MarketDriftRow, WeeklySettlementRecap } from '@/lib/ledger/marketIntelligence';
import { getTelegramChannelUrl } from '@/lib/config/community';
import { EditorialPicksView } from './EditorialPicksView';

type Localized = { locale: AppLocale; dict: EditorialDictionary };

export function TelegramLink({ dict }: Pick<Localized, 'dict'>) {
  const channelUrl = getTelegramChannelUrl();
  if (!channelUrl) return null;
  return <a className="inline-flex items-center gap-2 text-xs font-semibold text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] hover:underline"
    href={channelUrl} target="_blank" rel="noopener noreferrer">
    <Send className="size-3.5" aria-hidden="true" />{dict.member.telegram} (@{channelUrl.split('/').at(-1)})
  </a>;
}

export function UnlockCard({ locale, dict, nextPath }: Localized & { nextPath?: string }) {
  const loginHref = nextPath
    ? `/${locale}/login?next=${encodeURIComponent(nextPath)}`
    : `/${locale}/login?next=${encodeURIComponent(`/${locale}/picks`)}`;
  return (
    <Link
      href={loginHref}
      className="bento-card flex items-center gap-3 border-[var(--accent-terracotta-border)] p-5 transition-colors hover:bg-[var(--accent-terracotta-soft)]"
    >
      <Lock className="size-5 shrink-0 text-[var(--accent-terracotta)]" aria-hidden="true" />
      <span>
        <strong className="block text-[var(--accent-terracotta)]">
          Sign up / Log in Free to Unlock All Picks
        </strong>
        <small className="text-[var(--text-secondary)]">
          {dict.member.unlockDetail}
        </small>
      </span>
    </Link>
  );
}

export function BlurredLockedPicksOverlay({
  locale,
  dict,
  locked,
  nextPath,
}: Localized & { locked: LockedPick[]; nextPath?: string }) {
  if (!locked.length) return null;
  const loginHref = nextPath
    ? `/${locale}/login?next=${encodeURIComponent(nextPath)}`
    : `/${locale}/login?next=${encodeURIComponent(`/${locale}/picks`)}`;
  const previewRows = locked.slice(0, 6);

  return (
    <section
      className="relative overflow-hidden rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]"
      aria-label={dict.member.pending}
    >
      {/* Neatly blurred server-redacted pick cards (zero sensitive fields in DOM/JSON) */}
      <div
        aria-hidden="true"
        className="pointer-events-none select-none grid gap-3 p-5 opacity-55 blur-[5px] sm:grid-cols-2"
      >
        {previewRows.map((p) => (
          <div
            key={p.pick_id}
            className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-canvas)] p-4"
          >
            <div className="flex items-center justify-between gap-2 font-quant text-[11px] text-[var(--text-secondary)]">
              <span><span translate="no" className="notranslate">{p.league_code}</span> · <span translate="no" className="notranslate">{p.league_name}</span></span>
              <span>{new Date(p.kickoff_utc).toLocaleString('en-GB', { timeZone: 'UTC', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })} UTC</span>
            </div>
            <p className="mt-1.5 font-display text-sm font-bold text-[var(--text-primary)]">
              <span translate="no" className="notranslate">{p.home_team}</span> vs <span translate="no" className="notranslate">{p.away_team}</span>
            </p>
            <div className="mt-3 flex items-center justify-between font-quant text-xs">
              <span className="rounded bg-[var(--bg-subtle)] px-2 py-0.5 text-[var(--text-secondary)]">
                {formatMarketLabel(p.market, locale)} · •••
              </span>
              <span className="font-bold text-[var(--accent-terracotta)]">Odds •.••</span>
              <span className="rounded-full bg-[var(--quant-positive-soft)] px-2 py-0.5 font-semibold text-[var(--quant-positive)]">
                +<span translate="no" className="notranslate">{Number(p.ev_pct).toFixed(1)}</span>% EV
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Centered Free Sign-Up / Login CTA Overlay */}
      <div className="absolute inset-0 flex flex-col items-center justify-center bg-gradient-to-t from-[var(--bg-surface)] via-[var(--bg-surface)] to-[var(--bg-surface)] px-5 py-8 text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3 py-1 font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--accent-terracotta)]">
          <Lock className="h-3 w-3" aria-hidden="true" />
          +{locked.length} Active Prematch Picks Locked
        </span>
        <h3 className="font-display mt-3 text-xl font-extrabold text-[var(--text-primary)] sm:text-2xl">
          Sign up / Log in Free to Unlock All Picks
        </h3>
        <p className="mt-1.5 max-w-lg text-xs leading-relaxed text-[var(--text-secondary)]">
          100% free during Public Beta — instant one-click Magic Link, no password and no credit card.
          Public Verified Ledger, Track Record, KPIs, Tools, and League Stats remain 100% open without login.
        </p>
        <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
          <Link
            href={loginHref}
            className="inline-flex min-h-[42px] items-center justify-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-6 py-2.5 text-xs font-bold text-white shadow-sm transition-colors hover:bg-[var(--accent-terracotta-hover)]"
          >
            <Lock className="h-3.5 w-3.5" aria-hidden="true" />
            Sign up / Log in Free to Unlock All Picks
          </Link>
          <Link
            href={`/${locale}/ledger`}
            className="inline-flex min-h-[42px] items-center justify-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-5 py-2.5 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
          >
            {dict.nav.ledger} (100% Open) →
          </Link>
        </div>
      </div>
    </section>
  );
}

export function MemberSlate({
  locale,
  dict,
  picks,
  latestWaveIds,
  member,
  isAdmin = false,
  openAccess = false,
  settledByLeague,
  marketDrift = [],
  weeklyRecap,
  radarCount = 0,
}: Localized & {
  picks: GatedPick[];
  latestWaveIds?: string[];
  member: boolean;
  isAdmin?: boolean;
  openAccess?: boolean;
  settledByLeague: Record<string, number>;
  marketDrift?: MarketDriftRow[];
  weeklyRecap?: WeeklySettlementRecap;
  radarCount?: number;
}) {
  const locked = openAccess ? [] : picks.filter((p): p is LockedPick => p.isLocked);
  return <div className="space-y-5">
    {(member || openAccess) && <div className="bento-card flex flex-wrap items-center justify-between gap-3 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <strong className="inline-flex items-center gap-2 text-[var(--quant-positive)]">
          <ShieldCheck className="size-4" />
          {openAccess ? '100% Free Public Access · Full Slate Unlocked' : dict.member.active}
        </strong>
        {isAdmin && (
          <span
            data-testid="member-slate-admin-badge"
            className="inline-flex items-center rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2.5 py-0.5 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--accent-terracotta)]"
          >
            ADMIN
          </span>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        {isAdmin && (
          <Link
            href="/admin/analytics"
            data-testid="member-slate-admin-link"
            className="inline-flex items-center gap-1.5 rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3 py-1 font-quant text-xs font-semibold text-[var(--accent-terracotta)] transition-colors hover:bg-[var(--accent-terracotta)] hover:text-white"
          >
            <BarChart3 className="size-3.5" aria-hidden="true" />
            Admin Panel →
          </Link>
        )}
        <TelegramLink dict={dict} />
      </div>
    </div>}
    {!member && !openAccess && locked.length > 0 && (
      <div className="bento-card flex flex-wrap items-center justify-between gap-3 border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-4 py-3 text-xs">
        <span className="font-medium text-[var(--text-primary)]">
          Showing top {picks.filter(isOpenPick).length} free preview picks — sign up free to unlock all {picks.length} active signals.
        </span>
        <Link
          href={`/${locale}/login?next=${encodeURIComponent(`/${locale}/picks`)}`}
          className="font-quant font-semibold text-[var(--accent-terracotta)] hover:underline"
        >
          Sign up / Log in Free →
        </Link>
      </div>
    )}
    <EditorialPicksView
      locale={locale}
      dict={dict}
      picks={picks.filter(isOpenPick)}
      latestWaveIds={latestWaveIds}
      member={member}
      settledByLeague={settledByLeague}
      openAccess={openAccess}
      marketDrift={marketDrift}
      weeklyRecap={weeklyRecap}
      radarCount={radarCount}
    />
    {locked.length > 0 && (
      <BlurredLockedPicksOverlay
        locale={locale}
        dict={dict}
        locked={locked}
        nextPath={`/${locale}/picks`}
      />
    )}
  </div>;
}
