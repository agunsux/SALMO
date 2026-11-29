'use client';

import { useEffect, useState, type ReactNode } from 'react';
import { Clock } from 'lucide-react';

export function PrematchClock({ kickoff, children }: { kickoff: string; children: ReactNode }) {
  const [remainingMs, setRemainingMs] = useState<number | null>(null);

  useEffect(() => {
    const update = () => setRemainingMs(Date.parse(kickoff) - Date.now());
    update();
    const timer = setInterval(update, 15_000);
    return () => clearInterval(timer);
  }, [kickoff]);

  // Strict prematch-only UI rule: hide card immediately if kickoff has elapsed
  if (remainingMs !== null && remainingMs <= 0) {
    return null;
  }

  let label = 'PREMATCH';
  if (remainingMs !== null) {
    const totalMins = Math.max(1, Math.floor(remainingMs / 60_000));
    const days = Math.floor(totalMins / 1440);
    const hours = Math.floor((totalMins % 1440) / 60);
    const mins = totalMins % 60;
    label = days > 0 ? `T-${days}D ${hours}H` : `T-${hours}H ${mins}M`;
  }

  return (
    <div className="flex h-full flex-col">
      <div className="mb-3 flex items-center justify-between">
        <span
          className="inline-flex items-center gap-1.5 rounded-full border border-amber-400/25 bg-amber-400/10 px-2.5 py-0.5 text-[10px] font-medium uppercase tracking-wider text-amber-300"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          <Clock className="h-3 w-3" />
          {label}
        </span>
      </div>
      {children}
    </div>
  );
}
