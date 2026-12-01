export function ForwardTrackRecord({ settled = 0, locale }: { settled?: number; locale: string }) {
  const verified = settled >= 50;
  const label = locale === 'id'
    ? (verified ? 'Terverifikasi' : 'Membangun Rekam Jejak')
    : (verified ? 'Verified' : 'Building Track Record');
  return <span className="rounded bg-[var(--bg-subtle)] px-1.5 py-0.5 font-quant text-[10px] font-medium text-[var(--text-secondary)]">
    {label} · {verified ? settled : `${settled}/50`}
  </span>;
}