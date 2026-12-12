const test = require('node:test');
const assert = require('node:assert/strict');
const { createHash } = require('node:crypto');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { formatMarketLabel, formatMarketSelection } = require('../src/lib/markets/marketLabels.ts');

const read = (path) => readFileSync(join(__dirname, '..', path), 'utf8');
const locales = {
  en: ['Moneyline', 'Asian Handicap', 'Over/Under', 'Both Teams to Score', 'Home', 'Yes'],
  id: ['Moneyline', 'Handikap Asia', 'Over/Under', 'Kedua Tim Mencetak Gol', 'Tuan Rumah', 'Ya'],
  es: ['Resultado del Partido', 'Hándicap Asiático', 'Más/Menos', 'Ambos Equipos Marcan', 'Local', 'Sí'],
  fr: ['Résultat du Match', 'Handicap Asiatique', 'Plus/Moins', 'Les Deux Équipes Marquent', 'Domicile', 'Oui'],
  de: ['Spielausgang', 'Asiatisches Handicap', 'Über/Unter', 'Beide Teams Treffen', 'Heim', 'Ja'],
  it: ['Esito della Partita', 'Handicap Asiatico', 'Over/Under', 'Entrambe le Squadre Segnano', 'Casa', 'Sì'],
  'pt-br': ['Resultado da Partida', 'Handicap Asiático', 'Mais/Menos', 'Ambos os Times Marcam', 'Mandante', 'Sim'],
  th: ['ผลการแข่งขัน', 'แฮนดิแคปเอเชีย', 'สูง/ต่ำ', 'ทั้งสองทีมทำประตู', 'เจ้าบ้าน', 'ใช่'],
  tr: ['Maç Sonucu', 'Asya Handikabı', 'Alt/Üst', 'Karşılıklı Gol', 'Ev Sahibi', 'Var'],
  vi: ['Kết Quả Trận Đấu', 'Kèo Chấp Châu Á', 'Tài/Xỉu', 'Cả Hai Đội Ghi Bàn', 'Chủ Nhà', 'Có'],
};
const aliases = [
  ['ML', '1X2', 'moneyline', 'h2h', '1X2 / Moneyline'],
  ['AH', 'asian_handicap', 'spreads', 'Asian Handicap'],
  ['OU', 'O/U', 'OU25', 'over_under', 'totals', 'Over / Under'],
  ['BTTS', 'btts', 'both_teams_to_score'],
];

for (const [locale, [ml, ah, ou, btts, home, yes]] of Object.entries(locales)) {
  test(`full market and selection labels: ${locale}`, () => {
    aliases.forEach((group, i) => group.forEach((alias) => {
      assert.equal(formatMarketLabel(alias, locale), [ml, ah, ou, btts][i]);
    }));
    assert.equal(formatMarketSelection('AH -0.75', locale), `${ah} -0.75`);
    assert.equal(formatMarketSelection('O/U 2.5', locale), `${ou} 2.5`);
    assert.equal(formatMarketSelection('OU 2.5', locale), `${ou} 2.5`);
    assert.equal(formatMarketSelection('BTTS YES', locale), `${btts} · ${yes}`);
    assert.equal(formatMarketSelection('ML HOME', locale), `${ml} · ${home}`);
    assert.equal(formatMarketSelection('AH', locale, 'HOME', 0.75), `${ah} · ${home} +0.75`);
    const { homeAiry } = JSON.parse(read(`src/i18n/messages/${locale}.json`));
    assert.deepEqual([homeAiry.mlName, homeAiry.ahName, homeAiry.ouName, homeAiry.bttsName], [ml, ah, ou, btts]);
    assert.doesNotMatch(homeAiry.subheadline, /\b(?:ML|AH|OU|BTTS)\b|O\/U\b/);
  });
}

test('primary UI surfaces format markets without changing filter and survey keys', () => {
  for (const path of [
    'editorial/EditorialPicksView', 'editorial/EditorialLedgerView', 'editorial/MemberAccess',
    'editorial/NoSignalMarketIntelligence', 'editorial/MatchProofClient', 'editorial/PickSealDrawer',
    'editorial/OnboardingSurveyModal', 'editorial/QuantToolsView', 'admin/AdminAnalyticsDashboard',
    'ledger/UpcomingPicksBoard', 'ledger/VerifiedLedgerBoard', 'ledger/SettledLedgerRows',
  ]) {
    const source = read(`src/components/${path}.tsx`);
    assert.match(source, /from '@\/lib\/markets\/marketLabels'/, path);
    assert.doesNotMatch(source, />(?:ML|AH|OU|O\/U|BTTS)<|\{(?:p|pick|row|v)\.market\}\s*[<·]/, path);
  }
  assert.match(read('src/components/editorial/EditorialPicksView.tsx'), /p\.market !== market/);
  assert.match(read('src/components/editorial/OnboardingSurveyModal.tsx'), /handleSelectStepOption\(field, opt\.value\)/);
});

test('market labels never become part of the SHA-256 canonical payload', () => {
  const sealPayload = '{"market":"BTTS","selection":"YES","line":null}';
  const sha = (text) => createHash('sha256').update(text).digest('hex');
  const rawHash = '2ff02dc591bd279609f2a1faa5b3ab201e3bf6d12da48d51eb9f076b901fd428';
  assert.equal(sha(sealPayload), rawHash);
  const pick = JSON.parse(sealPayload);
  assert.equal(formatMarketSelection(pick.market, 'en', pick.selection, pick.line), 'Both Teams to Score · Yes');
  assert.equal(sha(JSON.stringify(pick)), rawHash);
  for (const component of ['PickSealDrawer', 'MatchProofClient']) {
    const source = read(`src/components/editorial/${component}.tsx`);
    assert.match(source, /subtle\.digest\('SHA-256', new TextEncoder\(\)\.encode\(pick\.seal_payload\)\)/);
    assert.match(source, /<p\b[^>]*>\s*\{pick\.seal_payload\}\s*<\/p>/);
  }
});