'use client';

import React from 'react';
import Link from 'next/link';
import { TerminalLayout } from '@/components/terminal/TerminalLayout';
import { ShieldCheck, Scale, AlertTriangle, FileText } from 'lucide-react';

export default function TermsOfServicePage() {
  return (
    <TerminalLayout showFilters={false}>
      <div className="space-y-6 max-w-4xl mx-auto text-terminal-textPrimary">
        <div className="border-b border-terminal-border pb-4">
          <div className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-wider text-terminal-accentEmerald font-semibold">
            <Scale className="h-3.5 w-3.5" />
            <span>LEGAL &amp; COMPLIANCE AGREEMENT</span>
          </div>
          <h1 className="mt-1 text-2xl sm:text-3xl font-extrabold tracking-tight text-terminal-textPrimary">
            Terms of Service
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-terminal-textSecondary leading-relaxed">
            Last Updated: January 2027. Governing terms for SALMO (salmo.dev) statistical analytics platform.
          </p>
        </div>

        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-amber-400 shrink-0 mt-0.5" />
          <div className="space-y-1 text-xs">
            <div className="font-bold text-amber-300 uppercase tracking-wide">
              Mandatory 18+ Requirement
            </div>
            <p className="text-terminal-textSecondary leading-relaxed">
              You must be at least 18 years of age (or the legal age of majority in your jurisdiction) to access or use SALMO. If you are under 18, you are strictly prohibited from using this platform.
            </p>
          </div>
        </div>

        <div className="rounded-xl border border-terminal-border bg-terminal-card p-5 space-y-3">
          <div className="flex items-center gap-2 text-terminal-accentEmerald font-bold text-sm">
            <ShieldCheck className="h-4 w-4" />
            <h2>1. Statistical Analytics Platform (Non-Gambling Operator)</h2>
          </div>
          <p className="text-xs text-terminal-textSecondary leading-relaxed">
            SALMO is strictly a software database and quantitative statistical research tool. We are NOT a sportsbook, gambling operator, bookmaker, or wagering agent. We do not accept, broker, place, or facilitate bets, wagers, deposits, contests, prize competitions, or gambling transactions.
          </p>
          <p className="text-xs text-terminal-textSecondary leading-relaxed">
            All derived probabilities, calibration metrics, and public ledger records are provided solely for statistical education, quantitative research, and informational review.
          </p>
        </div>

        <div className="rounded-xl border border-terminal-border bg-terminal-card p-5 space-y-3">
          <div className="flex items-center gap-2 text-terminal-textPrimary font-bold text-sm">
            <FileText className="h-4 w-4 text-terminal-accentCyan" />
            <h2>2. No Guarantees, Financial Advice, or Investment Solicitation</h2>
          </div>
          <p className="text-xs text-terminal-textSecondary leading-relaxed">
            Past performance, historical CLV, and Brier scores are not indicative of future results. Sports outcomes are inherently stochastic. We make zero warranties regarding profitability of any analytical output.
          </p>
        </div>

        <div className="rounded-xl border border-terminal-border bg-terminal-card p-5 space-y-3">
          <div className="flex items-center gap-2 text-terminal-textPrimary font-bold text-sm">
            <FileText className="h-4 w-4 text-terminal-accentEmerald" />
            <h2>3. Pre-Validation Access &amp; Acceptable Use</h2>
          </div>
          <p className="text-xs text-terminal-textSecondary leading-relaxed">
            During SALMO&apos;s forward-validation phase (targeting 150–200 settled picks), public discovery endpoints are read-only and free ($0/call, 60 req/min/IP). No recurring billing is active. See our{' '}
            <Link href="/en/acceptable-use" className="underline text-terminal-accentEmerald">
              Acceptable Use Policy
            </Link>
            ,{' '}
            <Link href="/en/terms" className="underline text-terminal-accentEmerald">
              localized Terms
            </Link>
            , and{' '}
            <Link href="/en/privacy" className="underline text-terminal-accentEmerald">
              Privacy Policy
            </Link>
            . Contact: admin@salmo.dev.
          </p>
        </div>
      </div>
    </TerminalLayout>
  );
}
