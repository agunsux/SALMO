import Link from 'next/link';
import type { ReactNode } from 'react';
import { IBM_Plex_Mono, IBM_Plex_Sans, Newsreader } from 'next/font/google';
import { ShieldCheck } from 'lucide-react';

const displaySerif = Newsreader({
  subsets: ['latin'],
  weight: ['500', '600', '700'],
  variable: '--font-salmo-serif',
  display: 'swap',
});

const bodySans = IBM_Plex_Sans({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-salmo-sans',
  display: 'swap',
});

const mono = IBM_Plex_Mono({
  subsets: ['latin'],
  weight: ['400', '500', '600'],
  variable: '--font-salmo-mono',
  display: 'swap',
});

export function ForwardLayout({
  active,
  label,
  title,
  subtitle,
  children,
}: {
  active: 'picks' | 'ledger';
  label: string;
  title: string;
  subtitle?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={`${displaySerif.variable} ${bodySans.variable} ${mono.variable} min-h-screen bg-[#07090D] text-[#EEF2F6] selection:bg-emerald-500/25 selection:text-emerald-200`}
      style={{
        fontFamily: 'var(--font-salmo-sans), sans-serif',
        backgroundImage:
          'radial-gradient(circle at 15% 0%, rgba(16,185,129,0.08), transparent 36%), radial-gradient(circle at 88% 8%, rgba(56,189,248,0.07), transparent 32%), radial-gradient(rgba(148,163,184,0.08) 1px, transparent 1px)',
        backgroundSize: '100% 100%, 100% 100%, 28px 28px',
      }}
    >
      <header className="sticky top-0 z-40 border-b border-[#1A222E] bg-[#07090D]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-8">
            <Link href="/" className="group flex items-baseline gap-2">
              <span
                className="text-2xl font-semibold tracking-tight text-white transition-colors group-hover:text-emerald-400"
                style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
              >
                SALMO
              </span>
              <span
                className="text-[10px] uppercase tracking-[0.22em] text-[#6E7D91]"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                PREMATCH DESK
              </span>
            </Link>

            <nav
              className="flex items-center gap-1.5 text-xs"
              style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
            >
              <Link
                href="/picks/upcoming"
                className={`rounded-md px-3 py-1.5 transition-all ${
                  active === 'picks'
                    ? 'border border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                    : 'text-[#8B9BB0] hover:bg-[#111722] hover:text-white'
                }`}
              >
                01 / HIGH CONFIDENCE PICKS
              </Link>
              <Link
                href="/ledger"
                className={`rounded-md px-3 py-1.5 transition-all ${
                  active === 'ledger'
                    ? 'border border-sky-400/40 bg-sky-400/10 text-sky-300'
                    : 'text-[#8B9BB0] hover:bg-[#111722] hover:text-white'
                }`}
              >
                02 / 1-UNIT VERIFIED LEDGER
              </Link>
              <Link
                href="/research"
                className="hidden rounded-md px-3 py-1.5 text-[#8B9BB0] transition-all hover:bg-[#111722] hover:text-white md:inline-block"
              >
                03 / RESEARCH
              </Link>
            </nav>
          </div>

          <div
            className="hidden items-center gap-2 rounded-full border border-emerald-500/25 bg-emerald-500/5 px-3 py-1 text-[11px] text-emerald-300 sm:flex"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
            <span>PREMATCH SEALED · 1.00 U FLAT · SHA-256</span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 pb-24 pt-10 sm:px-8">
        <div className="mb-9 border-b border-[#1A222E] pb-7">
          <p
            className="text-[11px] uppercase tracking-[0.26em] text-emerald-400"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            {label}
          </p>
          <h1
            className="mt-2 text-4xl font-semibold tracking-tight text-white sm:text-5xl"
            style={{ fontFamily: 'var(--font-salmo-serif), serif' }}
          >
            {title}
          </h1>
          {subtitle && (
            <p className="mt-3 max-w-3xl text-sm leading-relaxed text-[#94A3B8]">{subtitle}</p>
          )}
        </div>
        {children}
      </main>
    </div>
  );
}

export const desk = 'rounded-lg border border-[#1B2432] bg-[#0D1219]/95 p-5 shadow-[0_8px_30px_rgba(0,0,0,0.32)]';

export function marketName(s: string): string {
  if (s === 'OU') return 'Asian O/U';
  if (s === 'AH') return 'Asian Hcp';
  if (s === 'ML') return 'Moneyline';
  return s;
}

export function formatLine(market: string, line: number | null): string {
  if (line === null || line === undefined) return '';
  const n = Number(line);
  if (market === 'AH') {
    const sign = n > 0 ? '+' : '';
    return `${sign}${n.toFixed(2).replace(/\.00$/, '.0').replace(/(\.\d)0$/, '$1')}`;
  }
  return n.toFixed(2).replace(/\.00$/, '.0').replace(/(\.\d)0$/, '$1');
}

export function wib(s: string): string {
  return (
    new Intl.DateTimeFormat('en-GB', {
      day: '2-digit',
      month: 'short',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZone: 'Asia/Jakarta',
    }).format(new Date(s)) + ' WIB'
  );
}

export function number(n: number | null | undefined, digits = 2): string {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return '—';
  return Number(n).toFixed(digits);
}

export function signedNumber(n: number | null | undefined, digits = 2, suffix = ''): string {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return '—';
  const v = Number(n);
  const sign = v > 0 ? '+' : '';
  return `${sign}${v.toFixed(digits)}${suffix}`;
}
