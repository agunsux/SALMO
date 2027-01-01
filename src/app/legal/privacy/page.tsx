'use client';

import React from 'react';
import Link from 'next/link';
import { TerminalLayout } from '@/components/terminal/TerminalLayout';
import { Lock, ShieldCheck, EyeOff, Globe } from 'lucide-react';

export default function PrivacyPolicyPage() {
  return (
    <TerminalLayout showFilters={false}>
      <div className="space-y-6 max-w-4xl mx-auto text-terminal-textPrimary">
        <div className="border-b border-terminal-border pb-4">
          <div className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-wider text-terminal-accentCyan font-semibold">
            <Lock className="h-3.5 w-3.5" />
            <span>GLOBAL DATA PROTECTION SPECIFICATION</span>
          </div>
          <h1 className="mt-1 text-2xl sm:text-3xl font-extrabold tracking-tight text-terminal-textPrimary">
            Privacy Policy
          </h1>
          <p className="mt-1 text-xs sm:text-sm text-terminal-textSecondary leading-relaxed">
            SALMO (salmo.dev) — aligned with EU GDPR and ASEAN Data Privacy Standards (Indonesia UU PDP, Thailand PDPA, Vietnam PDPD).
          </p>
        </div>

        <div className="rounded-xl border border-terminal-border bg-terminal-card p-5 space-y-3">
          <div className="flex items-center gap-2 text-terminal-accentEmerald font-bold text-sm">
            <EyeOff className="h-4 w-4" />
            <h2>1. Minimal Data Collection &amp; Zero Invasive Tracking</h2>
          </div>
          <p className="text-xs text-terminal-textSecondary leading-relaxed">
            We adhere strictly to data minimization. We do not sell personal data, browser fingerprints, or usage history to bookmakers, advertisers, or third-party brokers.
          </p>
          <ul className="list-disc pl-5 text-xs text-terminal-textSecondary space-y-1">
            <li>Optional email identity when requesting a Magic Link, digest, or B2B inquiry.</li>
            <li>Local browser preferences (theme, odds format, language) stored client-side.</li>
            <li>Ephemeral in-memory rate-limit counters for public API/MCP protection.</li>
          </ul>
        </div>

        <div className="rounded-xl border border-terminal-border bg-terminal-card p-5 space-y-3">
          <div className="flex items-center gap-2 text-terminal-textPrimary font-bold text-sm">
            <Globe className="h-4 w-4 text-terminal-accentCyan" />
            <h2>2. User Rights under GDPR, UU PDP, &amp; PDPA</h2>
          </div>
          <p className="text-xs text-terminal-textSecondary leading-relaxed">
            Request export or permanent deletion of your personal data at admin@salmo.dev. Review also our{' '}
            <Link href="/en/acceptable-use" className="underline text-terminal-accentCyan">
              Acceptable Use Policy
            </Link>{' '}
            and{' '}
            <Link href="/en/privacy" className="underline text-terminal-accentCyan">
              localized Privacy Policy
            </Link>
            .
          </p>
        </div>

        <div className="rounded-xl border border-terminal-border bg-terminal-card p-5 space-y-3">
          <div className="flex items-center gap-2 text-terminal-accentEmerald font-bold text-sm">
            <ShieldCheck className="h-4 w-4" />
            <h2>3. Security &amp; Row-Level Security (RLS)</h2>
          </div>
          <p className="text-xs text-terminal-textSecondary leading-relaxed">
            Database storage is protected by PostgreSQL Row-Level Security (RLS) and HTTPS/TLS transport encryption.
          </p>
        </div>
      </div>
    </TerminalLayout>
  );
}
