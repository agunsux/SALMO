const PILOT_TRACK_RECORD: Readonly<Record<string, string>> = {
  en: 'Pilot · Building Track Record',
  es: 'Piloto · Historial en construcción',
  'pt-br': 'Piloto · Construindo histórico',
  id: 'Pilot · Membangun Rekam Jejak',
  tr: 'Pilot · Performans geçmişi oluşturuluyor',
  it: 'Pilota · Storico in costruzione',
  de: 'Pilot · Leistungsnachweis im Aufbau',
  fr: 'Pilote · Historique en cours de constitution',
  vi: 'Thí điểm · Đang xây dựng hồ sơ thành tích',
  th: 'นำร่อง · กำลังสะสมประวัติผลงาน',
};

export function pilotTrackRecordLabel(locale: string): string {
  return PILOT_TRACK_RECORD[locale] ?? PILOT_TRACK_RECORD.en;
}