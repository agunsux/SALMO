export type ScoreInput = {
  settlement_status: string;
  final_home_goals?: number | null;
  final_away_goals?: number | null;
};

export function formatFinalScore(status: string, home: unknown, away: unknown, api = false) {
  const goal = (n: unknown) => typeof n === 'number' && Number.isSafeInteger(n) && n >= 0;
  return ['WIN', 'LOSS', 'HALF_WIN', 'HALF_LOSS', 'PUSH'].includes(status) && goal(home) && goal(away)
    ? `${home}${api ? '-' : '–'}${away}` : null;
}

export function scoreFields(row: ScoreInput, api = false) {
  const { final_home_goals: home, final_away_goals: away } = row;
  const final_score = formatFinalScore(row.settlement_status, home, away, api);
  return { final_score, home_score: final_score ? home! : null, away_score: final_score ? away! : null };
}