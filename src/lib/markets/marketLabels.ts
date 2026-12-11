import type { AppLocale } from '@/i18n/locales';

type MarketCode = 'ML' | 'AH' | 'OU' | 'BTTS';
type Side = 'HOME' | 'DRAW' | 'AWAY' | 'OVER' | 'UNDER' | 'YES' | 'NO';
const aliases = new Map<string, MarketCode>([
  ...['ml', '1x2', 'moneyline', 'h2h', '1x2/moneyline'].map((s) => [s, 'ML'] as const),
  ...['ah', 'asian_handicap', 'asian handicap', 'spreads'].map((s) => [s, 'AH'] as const),
  ...['ou', 'o/u', 'ou25', 'over_under', 'over/under', 'totals'].map((s) => [s, 'OU'] as const),
  ...['btts', 'both_teams_to_score', 'both teams to score'].map((s) => [s, 'BTTS'] as const),
]);

const labels: Record<AppLocale, Record<MarketCode | Side, string>> = {
  en: { ML: 'Moneyline', AH: 'Asian Handicap', OU: 'Over/Under', BTTS: 'Both Teams to Score', HOME: 'Home', DRAW: 'Draw', AWAY: 'Away', OVER: 'Over', UNDER: 'Under', YES: 'Yes', NO: 'No' },
  id: { ML: 'Moneyline', AH: 'Handikap Asia', OU: 'Over/Under', BTTS: 'Kedua Tim Mencetak Gol', HOME: 'Tuan Rumah', DRAW: 'Seri', AWAY: 'Tim Tamu', OVER: 'Lebih', UNDER: 'Kurang', YES: 'Ya', NO: 'Tidak' },
  es: { ML: 'Resultado del Partido', AH: 'Hándicap Asiático', OU: 'Más/Menos', BTTS: 'Ambos Equipos Marcan', HOME: 'Local', DRAW: 'Empate', AWAY: 'Visitante', OVER: 'Más', UNDER: 'Menos', YES: 'Sí', NO: 'No' },
  fr: { ML: 'Résultat du Match', AH: 'Handicap Asiatique', OU: 'Plus/Moins', BTTS: 'Les Deux Équipes Marquent', HOME: 'Domicile', DRAW: 'Nul', AWAY: 'Extérieur', OVER: 'Plus', UNDER: 'Moins', YES: 'Oui', NO: 'Non' },
  de: { ML: 'Spielausgang', AH: 'Asiatisches Handicap', OU: 'Über/Unter', BTTS: 'Beide Teams Treffen', HOME: 'Heim', DRAW: 'Unentschieden', AWAY: 'Auswärts', OVER: 'Über', UNDER: 'Unter', YES: 'Ja', NO: 'Nein' },
  it: { ML: 'Esito della Partita', AH: 'Handicap Asiatico', OU: 'Over/Under', BTTS: 'Entrambe le Squadre Segnano', HOME: 'Casa', DRAW: 'Pareggio', AWAY: 'Trasferta', OVER: 'Over', UNDER: 'Under', YES: 'Sì', NO: 'No' },
  'pt-br': { ML: 'Resultado da Partida', AH: 'Handicap Asiático', OU: 'Mais/Menos', BTTS: 'Ambos os Times Marcam', HOME: 'Mandante', DRAW: 'Empate', AWAY: 'Visitante', OVER: 'Mais', UNDER: 'Menos', YES: 'Sim', NO: 'Não' },
  th: { ML: 'ผลการแข่งขัน', AH: 'แฮนดิแคปเอเชีย', OU: 'สูง/ต่ำ', BTTS: 'ทั้งสองทีมทำประตู', HOME: 'เจ้าบ้าน', DRAW: 'เสมอ', AWAY: 'ทีมเยือน', OVER: 'สูง', UNDER: 'ต่ำ', YES: 'ใช่', NO: 'ไม่' },
  tr: { ML: 'Maç Sonucu', AH: 'Asya Handikabı', OU: 'Alt/Üst', BTTS: 'Karşılıklı Gol', HOME: 'Ev Sahibi', DRAW: 'Beraberlik', AWAY: 'Deplasman', OVER: 'Üst', UNDER: 'Alt', YES: 'Var', NO: 'Yok' },
  vi: { ML: 'Kết Quả Trận Đấu', AH: 'Kèo Chấp Châu Á', OU: 'Tài/Xỉu', BTTS: 'Cả Hai Đội Ghi Bàn', HOME: 'Chủ Nhà', DRAW: 'Hòa', AWAY: 'Đội Khách', OVER: 'Tài', UNDER: 'Xỉu', YES: 'Có', NO: 'Không' },
};

function localeLabels(locale: string) {
  const key = locale.toLowerCase() === 'pt' ? 'pt-br' : locale.toLowerCase();
  return Object.hasOwn(labels, key) ? labels[key as AppLocale] : labels.en;
}

function marketCode(value: string) {
  return aliases.get(value.toLowerCase().replace(/\s*\/\s*/g, '/'));
}

/** Presentation only: never use these labels as a filter value or in a seal payload. */
export function formatMarketLabel(value: string | null | undefined, locale = 'en'): string {
  const text = value?.trim();
  if (!text) return '—';
  const code = marketCode(text);
  return code ? localeLabels(locale)[code] : text;
}

export function formatMarketSide(selection: string | null | undefined, locale = 'en'): string {
  const text = selection?.trim() ?? '';
  const side = text.toUpperCase();
  return /^(HOME|DRAW|AWAY|OVER|UNDER|YES|NO)$/.test(side) ? localeLabels(locale)[side as Side] : text;
}

export function formatMarketLine(market: string, line: number | string | null | undefined): string {
  if (line == null || line === '' || !Number.isFinite(Number(line))) return '';
  const n = Number(line);
  const value = n.toFixed(2).replace(/\.00$/, '.0').replace(/(\.\d)0$/, '$1');
  return marketCode(market) === 'AH' && n > 0 ? `+${value}` : value;
}

/** Format a combined badge, or pass the structured fields when available. */
export function formatMarketSelection(
  value: string, locale = 'en', selection?: string | null, line?: number | string | null,
): string {
  if (selection !== undefined || line !== undefined) {
    const detail = [formatMarketSide(selection, locale), formatMarketLine(value, line)].filter(Boolean).join(' ');
    return [formatMarketLabel(value, locale), detail].filter(Boolean).join(selection ? ' · ' : ' ');
  }
  const text = value.trim();
  const direct = marketCode(text);
  if (direct) return localeLabels(locale)[direct];
  // The market prefix ends before a selection or line; leave unknown strings alone.
  for (const match of text.matchAll(/\s+/g)) {
    const prefix = text.slice(0, match.index);
    const code = marketCode(prefix);
    if (!code) continue;
    const rest = text.slice(match.index! + match[0].length).replace(/^·\s*/, '');
    const [first, ...tail] = rest.split(/\s+/);
    const detail = [formatMarketSide(first, locale), ...tail].join(' ');
    return `${localeLabels(locale)[code]}${/^[+\-−]?\d/.test(detail) ? ' ' : ' · '}${detail}`;
  }
  return text;
}