'use client';

import { useEffect, useState, type ReactNode } from 'react';
import { Clock } from 'lucide-react';

export function PrematchClock({ kickoff, children }: { kickoff: string; children: ReactNode }) {
  const [remainingMs, setRemainingMs] = useState<number | null>(null);

  useEffect(() => {
    const tick = () => { if (!document.hidden) setRemainingMs(Date.parse(kickoff) - Date.now()); };
    tick();
    const id = setInterval(tick, 1000);
    document.addEventListener('visibilitychange', tick);
    return () => { clearInterval(id); document.removeEventListener('visibilitychange', tick); };
  }, [kickoff]);

  // Strict Prematch Invariant: hide card automatically the instant kickoff arrives
  if (remainingMs !== null && remainingMs <= 0) return null;

  let label = 'PREMATCH';
  if (remainingMs !== null) {
    const totalMin = Math.ceil(remainingMs / 60_000);
    const days = Math.floor(totalMin / 1440);
    const hours = Math.floor((totalMin % 1440) / 60);
    const mins = totalMin % 60;
    label = days > 0 ? `T-${days}D ${hours}H ${mins}M` : `T-${hours}H ${mins}M`;
  }

  return (
    <div className="flex h-full flex-col justify-between">
      <div className="mb-3 flex items-center justify-between gap-2">
        <span
          className="inline-flex items-center gap-1.5 rounded border border-[#1E293B] bg-[#090D14] px-2 py-0.5 text-[11px] text-[#94A3B8]"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          <Clock className="h-3 w-3 text-amber-400" />
          {label}
        </span>
        <span
          className="text-[10px] uppercase tracking-widest text-emerald-400/90"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          SEALED PREMATCH
        </span>
      </div>
      {children}
    </div>
  );
}
