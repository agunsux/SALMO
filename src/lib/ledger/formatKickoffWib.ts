const date = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Jakarta', weekday: 'short', day: 'numeric', month: 'short',
});
const time = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Jakarta', hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});

export function formatKickoffWib(iso: string): string {
  const kickoff = new Date(iso);
  if (!Number.isFinite(kickoff.getTime())) return '—';
  const parts = date.formatToParts(kickoff);
  const part = (type: Intl.DateTimeFormatPartTypes) => parts.find((item) => item.type === type)?.value;
  return `${part('weekday')}, ${part('day')} ${part('month')} · ${time.format(kickoff)} WIB`;
}