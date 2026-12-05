import { isLeaguePilot } from '@/lib/archive/edgePolicyConfig';

export function ForwardTrackRecord({
  settled = 0,
  locale,
  leagueCode,
  isPilot,
}: {
  settled?: number;
  locale: string;
  leagueCode?: string;
  isPilot?: boolean;
}) {
  const pilot = isPilot ?? isLeaguePilot(leagueCode);
  if (pilot) {
    const label =
      locale === 'id'
        ? 'Pilot · Membangun Rekam Jejak'
        : 'Pilot · Building Track Record';
    return (
      <span
        data-badge="pilot-track-record"
        className="rounded-full border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-2 py-0.5 font-quant text-[10px] font-semibold text-[var(--accent-terracotta)]"
      >
        {label} · {settled < 50 ? `${settled}/50` : settled}
      </span>
    );
  }
  const verified = settled >= 50;
  const label =
    locale === 'id'
      ? verified
        ? 'Terverifikasi'
        : 'Membangun Rekam Jejak'
      : verified
      ? 'Verified'
      : 'Building Track Record';
  return (
    <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-quant text-[10px] font-medium text-[var(--text-secondary)]">
      {label} · {verified ? settled : `${settled}/50`}
    </span>
  );
}
