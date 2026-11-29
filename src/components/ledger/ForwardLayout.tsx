import Link from 'next/link';
import type { ReactNode } from 'react';
import { IBM_Plex_Mono, IBM_Plex_Sans, Newsreader } from 'next/font/google';
import { ShieldCheck, Lock } from 'lucide-react';

const newsreader = Newsreader({
  subsets: ['latin'],
  weight: ['500', '600', '700'],
  variable: '--font-salmo-serif',
  display: 'swap',
});

const plexSans = IBM_Plex_Sans({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-salmo-sans',
  display: 'swap',
});

const plexMono = IBM_Plex_Mono({
  subsets: ['latin'],
  weight: ['400', '500', '600', '700'],
  variable: '--font-salmo-mono',
  display: 'swap',
});

export function ForwardLayout({
  activeRoute,
  label,
  title,
  subtitle,
  children,
}: {
  activeRoute?: 'picks' | 'ledger';
  label: string;
  title: string;
  subtitle?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={`${newsreader.variable} ${plexSans.variable} ${plexMono.variable} min-h-screen bg-[#07090D] text-[#E8EDF4] selection:bg-emerald-500/25 selection:text-emerald-200`}
      style={{
        fontFamily: 'var(--font-salmo-sans), sans-serif',
        backgroundImage:
          'radial-gradient(ellipse 80% 45% at 50% -10%, rgba(16, 185, 129, 0.09), transparent 65%), radial-gradient(ellipse 55% 40% at 90% 10%, rgba(56, 189, 248, 0.06), transparent 60%)',
      }}
    >
      <header className="sticky top-0 z-40 border-b border-[#18202B] bg-[#07090D]/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-5 sm:px-8">
          <div className="flex items-center gap-8">
            <Link href="/" className="group flex items-baseline gap-1.5">
              <span
                className="text-2xl font-semibold tracking-tight text-white transition-colors group-hover:text-emerald-300"
                style={{ fontFamily: 'var(--font-salmo-serif), Georgia, serif' }}
              >
                SALMO
              </span>
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              <span
                className="ml-1.5 hidden text-[10px] uppercase tracking-[0.22em] text-[#64748B] sm:inline"
                style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
              >
                QUANT DESK
              </span>
            </Link>

            <nav
              className="flex items-center gap-1 text-xs"
              style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
            >
              <Link
                href="/picks/upcoming"
                className={`rounded-md px-3 py-1.5 transition-colors ${
                  activeRoute === 'picks'
                    ? 'bg-[#121923] text-emerald-300 ring-1 ring-emerald-500/30'
                    : 'text-[#8B9BB0] hover:bg-[#0E131B] hover:text-white'
                }`}
              >
                <span className="mr-1.5 text-[#475569]">01</span>Prematch Picks
              </Link>
              <Link
                href="/ledger"
                className={`rounded-md px-3 py-1.5 transition-colors ${
                  activeRoute === 'ledger'
                    ? 'bg-[#121923] text-sky-300 ring-1 ring-sky-500/30'
                    : 'text-[#8B9BB0] hover:bg-[#0E131B] hover:text-white'
                }`}
              >
                <span className="mr-1.5 text-[#475569]">02</span>1-Unit Ledger
              </Link>
              <Link
                href="/research"
                className="hidden rounded-md px-3 py-1.5 text-[#8B9BB0] transition-colors hover:bg-[#0E131B] hover:text-white md:inline-block"
              >
                <span className="mr-1.5 text-[#475569]">03</span>Research
              </Link>
            </nav>
          </div>

          <div
            className="hidden items-center gap-2.5 text-[11px] lg:flex"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
              <ShieldCheck className="h-3.5 w-3.5" />
              PREMATCH ONLY · 1.00 U FLAT
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-sky-500/25 bg-sky-500/10 px-2.5 py-1 text-sky-300">
              <Lock className="h-3 w-3" />
              SHA-256 SEALED
            </span>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 pb-24 pt-10 sm:px-8">
        <div className="mb-9 border-b border-[#18202B] pb-7">
          <p
            className="text-[11px] uppercase tracking-[0.26em] text-emerald-400/90"
            style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
          >
            {label}
          </p>
          <h1
            className="mt-2.5 text-4xl font-semibold tracking-tight text-white sm:text-5xl"
            style={{ fontFamily: 'var(--font-salmo-serif), Georgia, serif' }}
          >
            {title}
          </h1>
          {subtitle && <p className="mt-3 max-w-3xl text-sm leading-relaxed text-[#94A3B8]">{subtitle}</p>}
        </div>

        {children}
      </main>
    </div>
  );
}

export const desk = 'rounded-xl border border-[#1A2330] bg-[#0D1219]/95 p-5 shadow-[0_8px_30px_rgba(0,0,0,0.28)]';

export const marketName = (s: string) => {
  if (s === 'OU') return 'Asian O/U';
  if (s === 'AH') return 'Asian Handicap';
  if (s === 'ML') return 'Moneyline 1X2';
  if (s === 'BTTS') return 'BTTS';
  return s;
};

export const formatLine = (market: string, line: number | null) => {
  if (line == null) return '';
  const n = Number(line);
  if (market === 'AH') {
    return n > 0 ? `+${n.toFixed(2).replace(/\.00$/, '.0').replace(/(\.\d)0$/, '$1')}` : n.toFixed(2).replace(/\.00$/, '.0').replace(/(\.\d)0$/, '$1');
  }
  return n.toFixed(2).replace(/\.00$/, '.0').replace(/(\.\d)0$/, '$1');
};

export const wib = (s: string) =>
  new Intl.DateTimeFormat('en-GB', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
    timeZone: 'Asia/Jakarta',
  }).format(new Date(s)) + ' WIB';

export const number = (n: number | null | undefined, digits = 2) => (n == null || Number.isNaN(Number(n)) ? '—' : Number(n).toFixed(digits));
