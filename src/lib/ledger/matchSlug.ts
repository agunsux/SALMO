export function slugifySegment(value: string): string {
  return value
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48);
}

/**
 * Generates a clean, deterministic SEO slug ending with the first 8 hex chars of pick_id:
 * e.g. `arsenal-vs-man-city-d8e8a9f6`.
 */
export function buildMatchSlug(pick: {
  pick_id: string;
  home_team: string;
  away_team: string;
}): string {
  const shortId = pick.pick_id.replace(/-/g, '').slice(0, 8).toLowerCase();
  const home = slugifySegment(pick.home_team) || 'home';
  const away = slugifySegment(pick.away_team) || 'away';
  return `${home}-vs-${away}-${shortId}`;
}

const FULL_UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SHORT_SUFFIX_RE = /(?:^|-)([0-9a-f]{8})$/i;

export function parseMatchParam(rawParam: string): { kind: 'uuid'; uuid: string } | { kind: 'short'; prefix: string } | null {
  const clean = decodeURIComponent(rawParam || '').trim().toLowerCase();
  if (!clean) return null;
  if (FULL_UUID_RE.test(clean)) {
    return { kind: 'uuid', uuid: clean };
  }
  const match = clean.match(SHORT_SUFFIX_RE);
  if (match) {
    return { kind: 'short', prefix: match[1].toLowerCase() };
  }
  return null;
}
