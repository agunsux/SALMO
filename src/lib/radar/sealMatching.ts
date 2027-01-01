// Deterministic subset of scanner/team_dedupe.py; no token-subset or fuzzy fallback.
const affixes = new Set(('fc afc cf cfc sc ac as ss ssc us calcio fk sk sv bc cd ud sd rcd rc ca uc club vfl vfb tsg fsv bsc osc ogc aj kv krc kaa rsc sl gd spvgg rb').split(' '));
const aliases = new Map([
  ['juventus turin', 'juventus'], ['bologna 1909', 'bologna'],
  ['brighton and hove albion', 'brighton'], ['luton town', 'luton'],
  ['inter milan', 'inter'], ['internazionale', 'inter'], ['man united', 'manchester united'],
  ['tottenham hotspur', 'tottenham'], ['wolverhampton wanderers', 'wolves'],
  ['sudtirol bolzano', 'sudtirol'], ['erzurum bb', 'erzurumspor'], ['bb erzurumspor', 'erzurumspor'],
]);

export function canonicalizeClubName(name: string): string {
  const tokens = name.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase().replace(/[&+]/g, ' and ')
    .replace(/[^a-z0-9]+/g, ' ').trim().split(/ +/)
    .map((token, i, all) => token === 'utd' ? 'united' : token === 'st' && i === 0 && all.length > 1 ? 'saint' : token);
  const stripped = tokens.filter(token => !affixes.has(token));
  const key = (stripped.length ? stripped : tokens).join(' ');
  return aliases.get(key) ?? key;
}

export type OutcomeIdentity = {
  league_code?: string | null; home_team: string; away_team: string; kickoff_utc: string;
  market: string; selection: string; line: number | string | null;
};

export function matchesSealedOutcome(a: OutcomeIdentity, b: OutcomeIdentity): boolean {
  const sameTeam = (x: string, y: string) => {
    const key = canonicalizeClubName(x);
    return key !== '' && key === canonicalizeClubName(y);
  };
  const league = (x?: string | null) => x?.trim().toUpperCase();
  const line = (x: OutcomeIdentity['line']) => x === null ? null : typeof x === 'string' && !x.trim() ? NaN : Number(x);
  const left = line(a.line), right = line(b.line);
  return (!league(a.league_code) || !league(b.league_code) || league(a.league_code) === league(b.league_code))
    && Math.abs(Date.parse(a.kickoff_utc) - Date.parse(b.kickoff_utc)) <= 6 * 3_600_000
    && a.market === b.market && a.selection === b.selection
    && left === right && (left === null || Number.isFinite(left))
    && sameTeam(a.home_team, b.home_team) && sameTeam(a.away_team, b.away_team);
}

export type PendingSeal = { pick_id: string; sealed_at: string; ev_pct: number; odds: number | null };
export type SealEdgeStatus = 'INTACT' | 'COMPRESSED' | 'BELOW_FAIR' | 'UNKNOWN';

// Postgres timestamps have microseconds; Date.parse alone truncates them.
const fractionalMillis = (iso: string) => Number(`0.${iso.match(/\.(\d{3})(\d+)/)?.[2] ?? '0'}`);
const compareText = (a: string, b: string) => a < b ? -1 : a > b ? 1 : 0;

export function resolveSealedMatchForOutcome(matches: readonly PendingSeal[], fairOdds: number, nowMs: number) {
  const primarySeal = matches.filter(row => Number.isFinite(Date.parse(row.sealed_at)))
    .sort((a, b) => Date.parse(b.sealed_at) - Date.parse(a.sealed_at)
      || fractionalMillis(b.sealed_at) - fractionalMillis(a.sealed_at)
      || b.ev_pct - a.ev_pct || compareText(a.pick_id, b.pick_id))[0];
  if (!primarySeal) return null;
  const { odds, sealed_at: sealedAt } = primarySeal;
  const impliedEvNow = odds !== null && Number.isFinite(odds) && odds > 0 && Number.isFinite(fairOdds) && fairOdds > 0
    ? odds / fairOdds - 1 : null;
  const sealEdgeStatus: SealEdgeStatus = impliedEvNow === null ? 'UNKNOWN'
    : impliedEvNow < 0 ? 'BELOW_FAIR' : impliedEvNow < 0.02 ? 'COMPRESSED' : 'INTACT';
  return { sealedAt, sealedAgeHours: Math.max(0, (nowMs - Date.parse(sealedAt)) / 3_600_000),
    priorSealCount: matches.length - 1, sealEdgeStatus };
}
