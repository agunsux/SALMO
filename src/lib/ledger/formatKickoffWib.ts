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

const shortDate = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Jakarta', day: 'numeric', month: 'short', year: 'numeric',
});
const fullDate = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Jakarta', weekday: 'long', day: 'numeric', month: 'long', year: 'numeric',
});

export function formatSettledMatchDate(kickoffUtc?: string | null, matchDate?: string | null) {
  for (const input of [kickoffUtc, matchDate]) {
    if (!input) continue;
    const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(input);
    const kickoff = new Date(input);
    if (!Number.isFinite(kickoff.getTime())) continue;
    const iso = kickoff.toISOString();
    if (dateOnly && iso.slice(0, 10) !== input) continue;
    return {
      dateTime: dateOnly ? input : iso,
      label: shortDate.format(kickoff),
      title: dateOnly ? fullDate.format(kickoff) : `${fullDate.format(kickoff)} · ${time.format(kickoff)} WIB`,
    };
  }
  return null;
}