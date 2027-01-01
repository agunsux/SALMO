'use client';

import { SalmoBrandLogo } from '@/components/brand/SalmoBrandLogo';

import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  BookOpen,
  Calculator,
  Compass,
  FileWarning,
  Flame,
  Globe,
  HelpCircle,
  Home,
  Radar,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  ShieldCheck,
  Sun,
  Tag,
  X,
} from 'lucide-react';
import { APP_LOCALES, LOCALE_META, type AppLocale, type EditorialDictionary } from '@/i18n/locales';
import { ODDS_FORMATS, type OddsFormat } from '@/lib/odds/formatOdds';
import {
  ACTIVE_10_LEAGUES,
  PUBLIC_PUBLISHED_LEAGUES,
  SHADOW_OBSERVATION_LEAGUES,
} from '@/lib/leagues/leagueCatalog';
import { TelegramLink } from './MemberAccess';
import { X_HANDLE, X_URL, TELEGRAM_BOT_HANDLE, TELEGRAM_BOT_URL } from '@/lib/config/community';
import { AnalyticsBeacon } from './AnalyticsBeacon';
import { OnboardingSurveyModal } from './OnboardingSurveyModal';
import { useEditorial } from './EditorialContext';

const SIDEBAR_STORAGE_KEY = 'salmo_sidebar_collapsed';

export function EditorialShell({
  locale,
  dict,
  children,
  member,
  memberCode,
  isAdmin = false,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  children: React.ReactNode;
  member: boolean;
  memberCode?: string;
  isAdmin?: boolean;
}) {
  const pathname = usePathname() || `/${locale}`;
  const router = useRouter();
  const { theme, toggleTheme, oddsFormat, setOddsFormat } = useEditorial();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    try {
      setCollapsed(localStorage.getItem(SIDEBAR_STORAGE_KEY) === '1');
    } catch {
      // Ignore storage access errors in restricted WebViews
    }
  }, []);

  function toggleCollapsed() {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(SIDEBAR_STORAGE_KEY, next ? '1' : '0');
      } catch {
        // Ignore
      }
      return next;
    });
  }

  const dashboardPill = member && <Link href={`/${locale}/dashboard`} onClick={() => setMobileOpen(false)}
    className="whitespace-nowrap rounded-full border border-[var(--border-strong)] px-2.5 py-2 text-xs font-semibold hover:underline">
    {memberCode && <span translate="no" className="notranslate">{memberCode} · </span>}{dict.dashboard.title}
  </Link>;
  const authPill = member ? (
    <form action={`/api/auth/logout?locale=${locale}`} method="post">
      <button className="min-h-9 whitespace-nowrap rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3.5 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]">{dict.member.signOut}</button>
    </form>
  ) : <Link href={`/${locale}/login`} onClick={() => setMobileOpen(false)} className="inline-flex min-h-9 items-center whitespace-nowrap rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3.5 text-xs font-semibold text-[var(--accent-terracotta)] transition-colors hover:bg-[var(--accent-terracotta)] hover:text-white">{dict.member.signIn}</Link>;

  // Strictly 6 primary destinations in the calm desktop Left Sidebar
  const primaryNav = [
    { href: `/${locale}`, label: dict.nav.overview, icon: Home, exact: true, prefixes: [] as string[] },
    { href: `/${locale}/picks`, label: dict.nav.picks, icon: Flame, exact: false, prefixes: [`/${locale}/picks`] },
    { href: `/${locale}/radar`, label: dict.phase11.radarTitle, icon: Radar, exact: false, prefixes: [`/${locale}/radar`, `/${locale}/fixtures`] },
    {
      href: `/${locale}/ledger`,
      label: dict.nav.ledger,
      icon: ShieldCheck,
      exact: false,
      prefixes: [`/${locale}/ledger`, `/${locale}/match`],
    },
    {
      href: `/${locale}/blog`,
      label: dict.nav.blog,
      icon: BookOpen,
      exact: false,
      prefixes: [`/${locale}/blog`, `/${locale}/guides`],
    },
    {
      href: `/${locale}/glossary`,
      label: dict.nav.glossary,
      icon: HelpCircle,
      exact: false,
      prefixes: [`/${locale}/glossary`],
    },
    {
      href: `/${locale}/tools`,
      label: dict.nav.tools,
      icon: Calculator,
      exact: false,
      prefixes: [`/${locale}/tools`],
    },
  ];

  // Native-feeling 5-tab mobile bottom bar (< lg)
  const mobileTabs = [
    { href: `/${locale}`, label: dict.nav.home, icon: Home, exact: true, prefixes: [] as string[] },
    { href: `/${locale}/picks`, label: dict.nav.picks, icon: Flame, exact: false, prefixes: [`/${locale}/picks`] },
    { href: `/${locale}/radar`, label: dict.phase11.radarNav, icon: Radar, exact: false, prefixes: [`/${locale}/radar`, `/${locale}/fixtures`] },
    {
      href: `/${locale}/ledger`,
      label: dict.nav.ledger,
      icon: ShieldCheck,
      exact: false,
      prefixes: [`/${locale}/ledger`, `/${locale}/match`],
    },
    {
      href: `/${locale}/blog`,
      label: 'Blog',
      icon: BookOpen,
      exact: false,
      prefixes: [`/${locale}/blog`, `/${locale}/guides`],
    },
    {
      href: `/${locale}/glossary`,
      label: dict.nav.glossary,
      icon: HelpCircle,
      exact: false,
      prefixes: [`/${locale}/glossary`],
    },
  ];

  function isRouteActive(item: { href: string; exact: boolean; prefixes: string[] }): boolean {
    if (item.exact) return pathname === item.href;
    if (item.prefixes.length) {
      return item.prefixes.some((p) => pathname === p || pathname.startsWith(`${p}/`));
    }
    return pathname.startsWith(item.href);
  }
  const isTennisRoute = pathname === `/${locale}/tennis` || pathname.startsWith(`/${locale}/tennis/`);
  const cryptoHref = `/${locale}/crypto-events`;
  const isCryptoRoute = pathname === cryptoHref;
  const showCrypto = !['/ledger', '/picks', '/tennis/ledger'].some(path => pathname === `/${locale}${path}`);

  function switchLocale(nextLocale: AppLocale) {
    const segments = pathname.split('/').filter(Boolean);
    if (segments.length > 0 && (APP_LOCALES as readonly string[]).includes(segments[0])) {
      segments[0] = nextLocale;
    } else {
      segments.unshift(nextLocale);
    }
    try {
      document.cookie = `salmo_locale=${nextLocale}; path=/; max-age=31536000; SameSite=Lax`;
    } catch {
      // Ignore
    }
    router.push('/' + segments.join('/'));
  }

  function buildLocaleHref(nextLocale: AppLocale): string {
    const segments = pathname.split('/').filter(Boolean);
    if (segments.length >= 2 && segments[1] === 'mcp' && nextLocale !== 'en') {
      return `/${nextLocale}`;
    }
    if (segments.length > 0 && (APP_LOCALES as readonly string[]).includes(segments[0])) {
      segments[0] = nextLocale;
    } else {
      segments.unshift(nextLocale);
    }
    return '/' + segments.join('/');
  }

  return (
    <div className="salmo-editorial-root flex min-h-screen">
      {/* Desktop Slim Left Navigation Rail (lg+) */}
      <aside
        aria-label="Primary sidebar navigation"
        className={`sticky top-0 hidden h-screen shrink-0 flex-col justify-between border-r border-[var(--border-hairline)] bg-[var(--bg-surface)] backdrop-blur-md transition-[width] duration-200 lg:flex ${
          collapsed ? 'w-[72px]' : 'w-56'
        }`}
      >
        <div className="flex flex-col">
          {/* Brand Header */}
          <div
            className={`flex h-16 items-center border-b border-[var(--border-hairline)] ${
              collapsed ? 'justify-center px-2' : 'justify-between px-5'
            }`}
          >
            <Link href={`/${locale}`} className="flex items-center text-[var(--text-primary)]">
              <SalmoBrandLogo variant={collapsed ? 'mark' : 'header'} />
            </Link>
            {!collapsed && (
              <button
                type="button"
                onClick={toggleCollapsed}
                aria-label={dict.nav.collapseRail}
                title={dict.nav.collapseRail}
                className="flex h-7 w-7 items-center justify-center rounded-lg text-[var(--text-tertiary)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
              >
                <PanelLeftClose className="h-4 w-4" />
              </button>
            )}
          </div>

          {collapsed && (
            <div className="flex justify-center pt-3">
              <button
                type="button"
                onClick={toggleCollapsed}
                aria-label={dict.nav.expandRail}
                title={dict.nav.expandRail}
                className="flex h-8 w-8 items-center justify-center rounded-lg text-[var(--text-tertiary)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]"
              >
                <PanelLeftOpen className="h-4 w-4" />
              </button>
            </div>
          )}

          {/* 6 Calm Primary Destinations */}
          <nav className={`mt-5 flex flex-col gap-1.5 ${collapsed ? 'px-2.5' : 'px-3.5'}`}>
            {primaryNav.map((item) => {
              const Icon = item.icon;
              const active = isRouteActive(item);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  title={collapsed ? item.label : undefined}
                  className={`group flex min-h-[42px] items-center gap-3 rounded-xl px-3 py-2 text-[13px] font-medium transition-colors ${
                    collapsed ? 'justify-center px-0' : ''
                  } ${
                    active
                      ? 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)] font-semibold'
                      : 'text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  <Icon className="h-[18px] w-[18px] shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </Link>
              );
            })}
          </nav>

          {/* Isolated vertical navigation */}
          <div className={`mt-4 border-t border-[var(--border-hairline)] pt-3 ${collapsed ? 'px-2.5' : 'px-3.5'}`}>
            <Link
              href={`/${locale}/tennis`}
              data-testid="sidebar-tennis-beta-link"
              title={collapsed ? dict.tennis.switchTennis : undefined}
              className={`flex min-h-[40px] items-center justify-between gap-2 rounded-xl px-3 py-2 text-[13px] font-medium transition-colors ${
                collapsed ? 'justify-center px-0' : ''
              } ${
                isTennisRoute
                  ? 'bg-[var(--accent-terracotta-soft)] font-semibold text-[var(--accent-terracotta)]'
                  : 'text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]'
              }`}
            >
              <span className="flex min-w-0 items-center gap-3">
                <Activity className="h-[18px] w-[18px] shrink-0" />
                {!collapsed && <span className="truncate">{dict.nav.tennis}</span>}
              </span>
              {!collapsed && (
                <span className="rounded border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-1.5 py-0.5 font-quant text-[9px] font-bold uppercase tracking-wider text-[var(--accent-terracotta)]">
                  BETA
                </span>
              )}
            </Link>
            {showCrypto && <Link href={cryptoHref} aria-current={isCryptoRoute ? 'page' : undefined} aria-label={dict.nav.cryptoEvents}
              title={dict.nav.cryptoEvents} data-testid="sidebar-crypto-lab-link"
              className={`flex min-h-10 items-center gap-3 rounded-xl px-3 py-2 text-[13px] text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] aria-current:text-[var(--accent-terracotta)] ${collapsed ? 'justify-center px-0' : ''}`}>
              <BarChart3 className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
              {!collapsed && <><span className="truncate">{dict.nav.cryptoEvents}</span><span className="ml-auto font-quant text-[9px] font-bold text-[var(--accent-terracotta)]">LAB</span></>}
            </Link>}
          </div>
        </div>

        {/* Subtle Bottom Rail Utility Links */}
        <div className={`border-t border-[var(--border-hairline)] py-4 ${collapsed ? 'px-2.5' : 'px-3.5'}`}>
          <div className="flex flex-col gap-1">
            {isAdmin && (
              <Link
                href="/admin/analytics"
                data-testid="sidebar-admin-panel-link"
                title={collapsed ? 'Admin Panel' : undefined}
                className={`flex min-h-[38px] items-center justify-between gap-2 rounded-xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3 py-1.5 text-xs font-semibold text-[var(--accent-terracotta)] transition-colors hover:bg-[var(--accent-terracotta)] hover:text-white ${
                  collapsed ? 'justify-center px-0' : ''
                }`}
              >
                <span className="flex min-w-0 items-center gap-3">
                  <BarChart3 className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">Admin Panel</span>}
                </span>
                {!collapsed && (
                  <span className="rounded px-1 py-0.5 font-quant text-[9px] font-bold uppercase tracking-wider">
                    ADMIN
                  </span>
                )}
              </Link>
            )}
            <Link
              href={`/${locale}/pricing`}
              title={collapsed ? dict.nav.pricing : undefined}
              className={`flex min-h-[38px] items-center gap-3 rounded-xl px-3 py-1.5 text-xs font-medium transition-colors ${
                collapsed ? 'justify-center px-0' : ''
              } ${
                pathname.startsWith(`/${locale}/pricing`)
                  ? 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]'
                  : 'text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]'
              }`}
            >
              <Tag className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{dict.nav.pricing}</span>}
            </Link>
            <Link
              href={`/${locale}/disclaimer`}
              title={collapsed ? dict.nav.disclaimer : undefined}
              className={`flex min-h-[38px] items-center gap-3 rounded-xl px-3 py-1.5 text-xs font-medium transition-colors ${
                collapsed ? 'justify-center px-0' : ''
              } ${
                pathname.startsWith(`/${locale}/disclaimer`)
                  ? 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]'
                  : 'text-[var(--text-tertiary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]'
              }`}
            >
              <FileWarning className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{dict.nav.disclaimer}</span>}
            </Link>
          </div>
          {!collapsed && <div className="px-3 pt-3"><TelegramLink dict={dict} /></div>}
        </div>
      </aside>

      {/* Main Column: Minimal Top Utility Bar + Airy Canvas + Footer */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] backdrop-blur-md">
          <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 px-3 sm:gap-3 sm:px-6 lg:px-10">
            {/* Left: Mobile Brand Mark / Desktop Calm Status Pill */}
            <div className={`flex min-w-0 items-center ${showCrypto ? 'gap-1.5 sm:gap-2' : 'gap-3'}`}>
              <Link href={`/${locale}`} className="flex items-center text-[var(--text-primary)] lg:hidden">
                <SalmoBrandLogo variant="header" />
              </Link>
              <Link href={`/${locale}/tennis`} aria-current={isTennisRoute ? 'true' : undefined}
                data-testid="mobile-tennis-beta-link"
                className="shrink-0 whitespace-nowrap rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2 py-1 font-quant text-[10px] text-[var(--text-primary)] aria-current:border-[var(--accent-terracotta)] sm:hidden">
                {dict.nav.tennis} <span className="font-bold text-[var(--accent-terracotta)]">· BETA</span>
              </Link>
              {showCrypto && <Link href={cryptoHref} aria-current={isCryptoRoute ? 'page' : undefined} data-testid="mobile-crypto-lab-link"
                className="shrink-0 whitespace-nowrap rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-1.5 py-1 font-quant text-[10px] text-[var(--text-primary)] aria-current:border-[var(--accent-terracotta)] sm:hidden">
                {dict.nav.cryptoEvents} <span className="font-bold text-[var(--accent-terracotta)]">· LAB</span>
              </Link>}
              <span className={`hidden items-center gap-2 whitespace-nowrap font-quant text-[11px] uppercase tracking-[0.16em] text-[var(--text-tertiary)] ${showCrypto ? '2xl:inline-flex' : 'lg:inline-flex'}`}>
                <ShieldCheck className="h-3.5 w-3.5 text-[var(--quant-positive)]" />
                {dict.brand.badge}
              </span>
              <div
                className="hidden items-center whitespace-nowrap rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-0.5 font-quant text-[11px] sm:inline-flex"
                data-testid="header-sport-switcher"
              >
                <Link
                  href={`/${locale}/picks`}
                  aria-current={!isTennisRoute && !isCryptoRoute ? 'page' : undefined}
                  className={`rounded-full px-2.5 py-1 transition-colors ${
                    !isTennisRoute && !isCryptoRoute
                      ? 'bg-[var(--accent-terracotta)] font-semibold text-white shadow-sm'
                      : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  {dict.nav.football}
                </Link>
                <Link
                  href={`/${locale}/tennis`}
                  aria-current={isTennisRoute ? 'page' : undefined}
                  className={`rounded-full px-2.5 py-1 transition-colors ${
                    isTennisRoute
                      ? 'bg-[var(--accent-terracotta)] font-semibold text-white shadow-sm'
                      : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  {dict.nav.tennis} <span className={`text-[9px] font-bold uppercase ${isTennisRoute ? 'text-white' : 'text-[var(--accent-terracotta)]'}`}>· BETA</span>
                </Link>
                {showCrypto && <Link href={cryptoHref} aria-current={isCryptoRoute ? 'page' : undefined} data-testid="header-crypto-lab-link"
                  className="rounded-full px-2.5 py-1 text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)] aria-current:bg-[var(--accent-terracotta)] aria-current:text-white">
                  {dict.nav.cryptoEvents} <span className="text-[9px] font-bold">· LAB</span>
                </Link>}
              </div>
            </div>

            {/* Right: utility controls and member access */}
            <div className="flex shrink-0 items-center gap-2">
              <select translate="no"
                aria-label="Odds format"
                value={oddsFormat}
                onChange={(e) => setOddsFormat(e.target.value as OddsFormat)}
                className="notranslate hidden rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-2.5 py-1.5 font-quant text-[11px] font-medium text-[var(--text-primary)] outline-none transition-colors hover:border-[var(--accent-terracotta)] sm:block"
              >
                {ODDS_FORMATS.map((f) => (
                  <option translate="no" key={f.id} value={f.id} className="notranslate bg-[var(--bg-surface)] text-[var(--text-primary)]">
                    {f.shortLabel}
                  </option>
                ))}
              </select>

              <div className="relative flex items-center">
                <Globe className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[var(--text-secondary)]" />
                <select translate="no"
                  aria-label="Language"
                  value={locale}
                  onChange={(e) => switchLocale(e.target.value as AppLocale)}
                  className="notranslate max-w-24 rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] py-1.5 pl-7 pr-2.5 font-quant text-[11px] font-medium text-[var(--text-primary)] outline-none transition-colors hover:border-[var(--accent-terracotta)] sm:max-w-none"
                >
                  {APP_LOCALES.map((loc) => (
                    <option translate="no" key={loc} value={loc} className="notranslate bg-[var(--bg-surface)] text-[var(--text-primary)]">
                      {LOCALE_META[loc].label}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="button"
                onClick={toggleTheme}
                aria-label="Toggle color theme"
                className="hidden h-9 w-9 items-center justify-center rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] text-[var(--text-secondary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--text-primary)] min-[400px]:flex"
              >
                {theme === 'light' ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
              </button>

              {isAdmin && (
                <>
                  <span
                    data-testid="admin-role-badge"
                    className="hidden sm:inline-flex items-center gap-1 rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2.5 py-1 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--accent-terracotta)]"
                  >
                    ADMIN
                  </span>
                  <Link
                    href="/admin/analytics"
                    data-testid="admin-panel-link"
                    className="hidden sm:inline-flex min-h-9 items-center gap-1.5 whitespace-nowrap rounded-full border border-[var(--border-strong)] bg-[var(--bg-surface)] px-3 text-xs font-semibold text-[var(--text-primary)] transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
                  >
                    <BarChart3 className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" aria-hidden="true" />
                    Admin Panel
                  </Link>
                </>
              )}

              <div className="hidden items-center gap-2 sm:flex">{dashboardPill}{authPill}</div>

              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open menu"
                className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-primary)] lg:hidden"
              >
                <Menu className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        {/* Airy Main Canvas */}
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-20 pt-8 sm:px-6 sm:pt-12 lg:px-10 lg:pb-24">
          {children}
        </main>

        {/* Dino-Blueprint 5-Column B2B Footer */}
        <footer className="border-t border-[var(--border-hairline)] bg-[var(--bg-surface)] pb-[calc(5.5rem+env(safe-area-inset-bottom))] lg:pb-12">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-10">
            <div className="grid gap-10 lg:grid-cols-12">
              {/* Left Brand Column */}
              <div className="lg:col-span-3 space-y-3">
                <div className="flex flex-wrap items-center gap-2 text-[var(--text-primary)]">
                  <SalmoBrandLogo variant="footer" />
                </div>
                <p className="font-quant text-[11px] font-semibold text-[var(--text-secondary)]">
                  {dict.phase11d.footerTagline}
                </p>
                <p className="max-w-xs text-xs leading-relaxed text-[var(--text-secondary)]">
                  {dict.phase13a.footerSubtitle}
                </p>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3 py-1 font-quant text-[10px] text-[var(--quant-positive)]">
                    <ShieldCheck className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    <span>{dict.brand.badge}</span>
                  </span>
                </div>
              </div>

              {/* 5 Clean Navigation Columns */}
              <div className="grid grid-cols-2 gap-8 sm:grid-cols-3 lg:col-span-9 lg:grid-cols-5">
                <div>
                  <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                    {dict.phase13a.colCoverage}
                  </p>
                  <ul className="mt-3 space-y-2 text-xs text-[var(--text-secondary)]" data-testid="footer-active-leagues">
                    <li><Link href={`/${locale}/coverage#e0`} className="hover:text-[var(--accent-terracotta)]">Premier League (E0)</Link></li>
                    <li><Link href={`/${locale}/coverage#e1`} className="hover:text-[var(--accent-terracotta)]">Championship (E1)</Link></li>
                    <li><Link href={`/${locale}/coverage#i1`} className="hover:text-[var(--accent-terracotta)]">Serie A (I1)</Link></li>
                    <li><Link href={`/${locale}/coverage#d1`} className="hover:text-[var(--accent-terracotta)]">Bundesliga (D1)</Link></li>
                    <li><Link href={`/${locale}/coverage`} className="font-medium text-[var(--text-primary)] hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerAllLeagues}</Link></li>
                  </ul>
                </div>

                <div>
                  <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                    {dict.phase13a.colBenchmarks}
                  </p>
                  <ul className="mt-3 space-y-2 text-xs text-[var(--text-secondary)]">
                    <li><Link href={`/${locale}/ledger`} className="hover:text-[var(--accent-terracotta)]">{dict.nav.ledger}</Link></li>
                    <li><Link href={`/${locale}/radar`} className="hover:text-[var(--accent-terracotta)]">{dict.phase11.radarTitle}</Link></li>
                    <li><Link href={`/${locale}/coverage#benchmarks`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerPinnacleBfeClv}</Link></li>
                    <li><Link href={`/${locale}/tennis/ledger`} className="hover:text-[var(--accent-terracotta)]">{dict.nav.tennisLedger}</Link></li>
                  </ul>
                </div>

                <div>
                  <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                    {dict.phase13a.colDevelopers}
                  </p>
                  <ul className="mt-3 space-y-2 text-xs text-[var(--text-secondary)]">
                    <li><Link href={`/${locale}/quickstart`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerQuickstart}</Link></li>
                    <li><Link href="/en/mcp" className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerMcpServer}</Link></li>
                    <li><Link href={`/${locale}/api-docs`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerApiDocs}</Link></li>
                    <li><Link href={`/${locale}/changelog`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerChangelog}</Link></li>
                    <li><a href="/openapi.json" className="hover:text-[var(--accent-terracotta)]">OpenAPI 3.1</a></li>
                    <li><a href="/llms.txt" className="hover:text-[var(--accent-terracotta)]">llms.txt</a></li>
                  </ul>
                </div>

                <div>
                  <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                    {dict.phase13a.colResources}
                  </p>
                  <ul className="mt-3 space-y-2 text-xs text-[var(--text-secondary)]">
                    <li><Link href={`/${locale}/compare`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerCompare}</Link></li>
                    <li><Link href={`/${locale}/calculators/clv`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerClvCalc}</Link></li>
                    <li><Link href={`/${locale}/calculators/no-vig`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerNoVigCalc}</Link></li>
                    <li><Link href={`/${locale}/calculators/kelly`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerKellyCalc}</Link></li>
                    <li><Link href={`/${locale}/calculators`} className="font-medium text-[var(--text-primary)] hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerAllCalcs}</Link></li>
                  </ul>
                </div>

                <div>
                  <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                    {dict.phase13a.colCompany}
                  </p>
                  <ul className="mt-3 space-y-2 text-xs text-[var(--text-secondary)]">
                    <li><Link href={`/${locale}/b2b`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerB2bPilot}</Link></li>
                    <li><Link href={`/${locale}/status`} className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerStatus}</Link></li>
                    <li><a href="mailto:admin@salmo.dev" className="hover:text-[var(--accent-terracotta)]">{dict.phase13a.footerSupport}</a></li>
                    <li><a href={X_URL} target="_blank" rel="noopener noreferrer" className="hover:text-[var(--accent-terracotta)]">X: {X_HANDLE}</a></li>
                    <li><a href={TELEGRAM_BOT_URL} target="_blank" rel="noopener noreferrer" className="hover:text-[var(--accent-terracotta)]">Telegram: {TELEGRAM_BOT_HANDLE}</a></li>
                    <li><TelegramLink dict={dict} /></li>
                  </ul>
                </div>
              </div>
            </div>

            {/* Open Crawlable 10-Locale Language Switcher */}
            <nav
              aria-label="Language switcher"
              data-testid="footer-locale-switcher"
              className="mt-10 flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-[var(--border-hairline)] pt-6 text-xs"
            >
              {APP_LOCALES.map((loc) => {
                const isCurrent = loc === locale;
                return (
                  <Link
                    key={loc}
                    href={buildLocaleHref(loc)}
                    hrefLang={LOCALE_META[loc].hreflang}
                    translate="no"
                    className={`notranslate whitespace-nowrap transition-colors ${
                      isCurrent
                        ? 'font-semibold text-[var(--accent-terracotta)]'
                        : 'text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:underline'
                    }`}
                  >
                    {LOCALE_META[loc].nativeName}
                  </Link>
                );
              })}
            </nav>

            {/* Bottom Legal Bar */}
            <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-t border-[var(--border-hairline)] pt-6 font-quant text-[11px] text-[var(--text-tertiary)]">
              <span>© {new Date().getFullYear()} {dict.footer.rights.split(/(SALMO)/g).map((part, index) => part === 'SALMO' ? <span key={index} translate="no" className="notranslate">{part}</span> : part)}</span>
              <span>{dict.phase13a.footerNotice}</span>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <Link href={`/${locale}/terms`} className="hover:text-[var(--text-primary)] hover:underline">{dict.phase13a.footerTerms}</Link>
                <span aria-hidden="true">·</span>
                <Link href={`/${locale}/privacy`} className="hover:text-[var(--text-primary)] hover:underline">{dict.phase13a.footerPrivacy}</Link>
                <span aria-hidden="true">·</span>
                <Link href={`/${locale}/acceptable-use`} className="hover:text-[var(--text-primary)] hover:underline">{dict.phase13a.footerAcceptableUse}</Link>
              </div>
            </div>
          </div>
        </footer>
      </div>

      {/* Mobile Native-App Sticky Bottom Tab Bar (< lg) */}
      <nav
        aria-label="Mobile bottom navigation"
        className="fixed inset-x-0 bottom-0 z-40 border-t border-[var(--border-hairline)] bg-[var(--bg-surface)] pb-[env(safe-area-inset-bottom)] backdrop-blur-md lg:hidden"
      >
        <div className="mx-auto grid max-w-lg grid-cols-5">
          {mobileTabs.map((tab) => {
            const Icon = tab.icon;
            const active = isRouteActive(tab);
            return (
              <Link
                key={tab.href}
                href={tab.href}
                className={`relative flex min-h-[56px] flex-col items-center justify-center gap-1 px-1 py-1.5 text-[10px] font-medium transition-colors ${
                  active ? 'text-[var(--accent-terracotta)]' : 'text-[var(--text-secondary)]'
                }`}
              >
                {active && (
                  <span className="absolute top-0 h-0.5 w-8 rounded-full bg-[var(--accent-terracotta)]" />
                )}
                <Icon className="h-[18px] w-[18px]" />
                <span className="max-w-[64px] truncate">{tab.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      {/* Mobile Slide-Over Drawer for Tools, Pricing, Leagues, Odds & Disclaimer */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/50 backdrop-blur-xs lg:hidden"
          onClick={() => setMobileOpen(false)}
          role="dialog"
          aria-modal="true"
          aria-label="Navigation menu"
        >
          <div
            className="flex h-full w-full max-w-xs flex-col overflow-y-auto border-l border-[var(--border-hairline)] bg-[var(--bg-surface)] p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-[var(--border-hairline)] pb-4">
              <span className="flex items-center gap-2 font-display text-base font-bold text-[var(--text-primary)]">
                <SalmoBrandLogo variant="mark" /> {dict.nav.more}
              </span>
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                aria-label="Close menu"
                className="flex h-9 w-9 items-center justify-center rounded-full border border-[var(--border-hairline)] text-[var(--text-secondary)]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 flex flex-col items-start gap-3">
              <div className="flex flex-wrap items-center gap-2">
                {authPill}
                {dashboardPill}
                {isAdmin && (
                  <span
                    data-testid="mobile-admin-role-badge"
                    className="inline-flex items-center rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2.5 py-1 font-quant text-[10px] font-bold uppercase tracking-wider text-[var(--accent-terracotta)]"
                  >
                    ADMIN
                  </span>
                )}
              </div>
              <TelegramLink dict={dict} />
            </div>
            <div className="mt-4 flex flex-col gap-1">
              {isAdmin && (
                <Link
                  href="/admin/analytics"
                  data-testid="mobile-admin-panel-link"
                  onClick={() => setMobileOpen(false)}
                  className="flex min-h-[44px] items-center gap-3 rounded-xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-3 py-2 text-sm font-semibold text-[var(--accent-terracotta)]"
                >
                  <BarChart3 className="h-4 w-4 shrink-0" />
                  Admin Panel
                </Link>
              )}
              {[
                { href: `/${locale}/tennis`, label: `${dict.nav.tennis} [BETA]`, icon: Activity },
                ...(showCrypto ? [{ href: cryptoHref, label: `${dict.nav.cryptoEvents} · LAB`, icon: BarChart3 }] : []),
                { href: `/${locale}/tennis/ledger`, label: dict.nav.tennisLedger, icon: ShieldCheck },
                { href: `/${locale}/tools`, label: dict.nav.tools, icon: Calculator },
                { href: `/${locale}/guides`, label: dict.nav.guides, icon: BookOpen },
                { href: `/${locale}/pricing`, label: dict.nav.pricing, icon: Tag },
                { href: `/${locale}/leagues/serie-a`, label: dict.nav.leagues, icon: Compass },
                { href: `/${locale}/disclaimer`, label: dict.nav.disclaimer, icon: FileWarning },
              ].map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setMobileOpen(false)}
                    className="flex min-h-[44px] items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--bg-subtle)]"
                  >
                    <Icon className="h-4 w-4 text-[var(--accent-terracotta)]" />
                    {item.label}
                  </Link>
                );
              })}
            </div>

            <div className="mt-5 space-y-3 border-t border-[var(--border-hairline)] pt-4">
              <div className="flex items-center justify-between">
                <span className="font-quant text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                  Odds Format
                </span>
                <select translate="no"
                  aria-label="Mobile odds format"
                  value={oddsFormat}
                  onChange={(e) => setOddsFormat(e.target.value as OddsFormat)}
                  className="notranslate rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1.5 font-quant text-xs text-[var(--text-primary)]"
                >
                  {ODDS_FORMATS.map((f) => (
                    <option translate="no" className="notranslate" key={f.id} value={f.id}>
                      {f.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-tertiary)]">
                  {dict.nav.leagues} (10)
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {PUBLIC_PUBLISHED_LEAGUES.map((lg) => (
                    <Link
                      key={lg.code}
                      href={`/${locale}/leagues/${lg.slug}`}
                      onClick={() => setMobileOpen(false)}
                      title={
                        lg.policyTier === 'PILOT_WATCHLIST'
                          ? pilotTrackRecordLabel(locale)
                          : 'Core GO · Live'
                      }
                      className="inline-flex items-center gap-1 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[11px] text-[var(--text-primary)]"
                    >
                      <span><span translate="no" className="notranslate">{lg.name}</span></span>
                      {lg.policyTier === 'PILOT_WATCHLIST' && (
                        <span className="rounded bg-[var(--accent-terracotta-soft)] px-1 font-quant text-[9px] font-bold uppercase text-[var(--accent-terracotta)]">
                          {pilotTrackRecordLabel(locale)}
                        </span>
                      )}
                    </Link>
                  ))}
                  {SHADOW_OBSERVATION_LEAGUES.map((lg) => (
                    <Link
                      key={lg.code}
                      href={`/${locale}/leagues/${lg.slug}`}
                      onClick={() => setMobileOpen(false)}
                      title="Shadow · Private Observation"
                      className="inline-flex items-center gap-1 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1 text-[11px] text-[var(--text-tertiary)]"
                    >
                      <span><span translate="no" className="notranslate">{lg.name}</span></span>
                      <span className="rounded bg-[var(--bg-subtle)] px-1 font-quant text-[9px] font-semibold uppercase text-[var(--text-tertiary)]">
                        SHADOW
                      </span>
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
      <AnalyticsBeacon isAdmin={isAdmin} />
      <OnboardingSurveyModal locale={locale} member={member} isAdmin={isAdmin} />
    </div>
  );
}
