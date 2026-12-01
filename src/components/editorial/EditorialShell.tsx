'use client';

import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useState } from 'react';
import { Globe, Menu, Moon, ShieldCheck, Sun, X } from 'lucide-react';
import { APP_LOCALES, LOCALE_META, type AppLocale, type EditorialDictionary } from '@/i18n/locales';
import { ODDS_FORMATS, type OddsFormat } from '@/lib/odds/formatOdds';
import { ACTIVE_10_LEAGUES } from '@/lib/leagues/leagueCatalog';
import { useEditorial } from './EditorialContext';

export function EditorialShell({
  locale,
  dict,
  children,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  children: React.ReactNode;
}) {
  const pathname = usePathname() || `/${locale}`;
  const router = useRouter();
  const { theme, toggleTheme, oddsFormat, setOddsFormat } = useEditorial();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { href: `/${locale}`, label: dict.nav.home, exact: true },
    { href: `/${locale}/picks`, label: dict.nav.picks, exact: false },
    { href: `/${locale}/ledger`, label: dict.nav.ledger, exact: false },
    { href: `/${locale}/leagues/serie-a`, label: dict.nav.leagues, matchPrefix: `/${locale}/leagues` },
    { href: `/${locale}/tools`, label: dict.nav.tools, exact: false },
    { href: `/${locale}/pricing`, label: dict.nav.pricing, exact: false },
  ];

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

  return (
    <div className="salmo-editorial-root flex min-h-screen flex-col">
      {/* Architectural Sticky Navbar */}
      <header className="sticky top-0 z-40 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)]/92 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-5 xl:gap-7">
            <Link href={`/${locale}`} className="group flex shrink-0 items-center gap-2 whitespace-nowrap">
              <span className="font-display text-xl font-extrabold tracking-tight text-[var(--text-primary)]">
                SALMO
              </span>
              <span className="h-2 w-2 rounded-full bg-[var(--accent-terracotta)] transition-transform group-hover:scale-125" />
            </Link>

            <nav className="hidden items-center gap-0.5 lg:flex xl:gap-1" aria-label="Primary navigation">
              {navItems.map((item) => {
                const isActive = item.exact
                  ? pathname === item.href
                  : pathname.startsWith(item.matchPrefix ?? item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`whitespace-nowrap rounded-full px-2.5 py-1.5 text-[13px] font-medium transition-colors xl:px-3 ${
                      isActive
                        ? 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)]'
                        : 'text-[var(--text-secondary)] hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)]'
                    }`}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          {/* Right Global Controls: Odds Format, 10-Locale Switcher, Theme, Primary CTA */}
          <div className="flex shrink-0 items-center gap-2">
            {/* Odds Format Switcher */}
            <select
              aria-label="Odds format"
              value={oddsFormat}
              onChange={(e) => setOddsFormat(e.target.value as OddsFormat)}
              className="hidden rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 py-1.5 font-quant text-[11px] font-medium text-[var(--text-primary)] outline-none transition-colors hover:border-[var(--border-strong)] sm:block"
            >
              {ODDS_FORMATS.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.shortLabel}
                </option>
              ))}
            </select>

            {/* 10-Language Switcher */}
            <div className="relative flex items-center">
              <Globe className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-[var(--text-secondary)]" />
              <select
                aria-label="Language"
                value={locale}
                onChange={(e) => switchLocale(e.target.value as AppLocale)}
                className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] py-1.5 pl-7 pr-2.5 font-quant text-[11px] font-medium text-[var(--text-primary)] outline-none transition-colors hover:border-[var(--border-strong)]"
              >
                {APP_LOCALES.map((loc) => (
                  <option key={loc} value={loc}>
                    {LOCALE_META[loc].label} · {LOCALE_META[loc].nativeName}
                  </option>
                ))}
              </select>
            </div>

            {/* Warm Obsidian / Architectural Limestone Toggle */}
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
              className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-secondary)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--text-primary)]"
            >
              {theme === 'light' ? <Moon className="h-3.5 w-3.5" /> : <Sun className="h-3.5 w-3.5" />}
            </button>

            <Link
              href={`/${locale}/picks`}
              className="hidden shrink-0 whitespace-nowrap rounded-full bg-[var(--accent-terracotta)] px-4 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)] md:inline-flex"
            >
              {dict.nav.cta}
            </Link>

            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label="Toggle mobile menu"
              className="flex h-8 w-8 items-center justify-center rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] text-[var(--text-primary)] lg:hidden"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className="border-t border-[var(--border-hairline)] bg-[var(--bg-surface)] px-4 py-4 lg:hidden">
            <div className="flex flex-col gap-1">
              {navItems.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className="rounded-lg px-3 py-2 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--bg-subtle)]"
                >
                  {item.label}
                </Link>
              ))}
            </div>
            <div className="mt-3 flex items-center justify-between border-t border-[var(--border-hairline)] pt-3">
              <span className="font-quant text-[11px] text-[var(--text-secondary)]">Odds Format</span>
              <select
                value={oddsFormat}
                onChange={(e) => setOddsFormat(e.target.value as OddsFormat)}
                className="rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2.5 py-1 font-quant text-xs text-[var(--text-primary)]"
              >
                {ODDS_FORMATS.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        )}
      </header>

      {/* Main Canvas */}
      <main className="mx-auto w-full max-w-7xl flex-1 px-4 pb-20 pt-8 sm:px-6 sm:pt-10 lg:px-8">
        {children}
      </main>

      {/* Architectural Editorial Footer with 18+ Compliance & Programmatic League Links */}
      <footer className="border-t border-[var(--border-hairline)] bg-[var(--bg-surface)]">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid gap-8 md:grid-cols-4">
            <div className="md:col-span-2">
              <div className="flex items-center gap-2">
                <span className="font-display text-lg font-extrabold tracking-tight text-[var(--text-primary)]">
                  SALMO
                </span>
                <span className="h-2 w-2 rounded-full bg-[var(--accent-terracotta)]" />
                <span className="font-quant text-[11px] text-[var(--text-secondary)]">
                  {dict.brand.tagline}
                </span>
              </div>
              <p className="mt-3 max-w-md text-xs leading-relaxed text-[var(--text-secondary)]">
                {dict.footer.compliance}
              </p>
              <div className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3 py-1 font-quant text-[11px] text-[var(--quant-positive)]">
                <ShieldCheck className="h-3.5 w-3.5" />
                <span>{dict.brand.badge}</span>
              </div>
            </div>

            <div>
              <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                Platform
              </p>
              <ul className="mt-3 space-y-2 text-xs text-[var(--text-secondary)]">
                <li>
                  <Link href={`/${locale}/picks`} className="hover:text-[var(--accent-terracotta)]">
                    {dict.nav.picks}
                  </Link>
                </li>
                <li>
                  <Link href={`/${locale}/ledger`} className="hover:text-[var(--accent-terracotta)]">
                    {dict.nav.ledger}
                  </Link>
                </li>
                <li>
                  <Link href={`/${locale}/tools`} className="hover:text-[var(--accent-terracotta)]">
                    {dict.nav.toolsFooter}
                  </Link>
                </li>
                <li>
                  <Link href={`/${locale}/guides`} className="hover:text-[var(--accent-terracotta)]">
                    {dict.nav.guides}
                  </Link>
                </li>
                <li>
                  <Link href={`/${locale}/pricing`} className="hover:text-[var(--accent-terracotta)]">
                    {dict.nav.pricing}
                  </Link>
                </li>
              </ul>
            </div>

            <div>
              <p className="font-quant text-[11px] font-semibold uppercase tracking-wider text-[var(--text-primary)]">
                {dict.nav.leagues} (10)
              </p>
              <ul className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5 text-xs text-[var(--text-secondary)]">
                {ACTIVE_10_LEAGUES.map((lg) => (
                  <li key={lg.code}>
                    <Link
                      href={`/${locale}/leagues/${lg.slug}`}
                      className="hover:text-[var(--accent-terracotta)]"
                    >
                      {lg.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div className="mt-10 flex flex-wrap items-center justify-between gap-4 border-t border-[var(--border-hairline)] pt-6 font-quant text-[11px] text-[var(--text-tertiary)]">
            <span>© {new Date().getFullYear()} {dict.footer.rights}</span>
            <span>18+ · Analytics Only · Zero Wager Facilitation</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
