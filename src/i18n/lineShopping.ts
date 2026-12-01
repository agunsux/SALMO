const en = {
  myBooks: 'My Bookmakers', allBooks: 'All Books', selected: 'selected',
  best: 'Best Price', minimum: 'Min Playable Odds', fair: 'Fair Odds',
  coverage: 'Books +EV', quoted: 'Quoted', stale: 'Over 30 min old',
  compare: 'Compare Books', bookmaker: 'Bookmaker', odds: 'Odds', net: 'Net Odds',
  band: 'Execution Band', below: 'Below fair odds', atFair: 'At fair odds', outside: 'Outside odds band',
  unavailable: 'No bookmaker snapshot for this pick.',
  noPick: 'No +EV on your selected books — min playable',
  badge: { PLAYABLE: 'Playable', MARGINAL: 'Marginal', SKIP: 'Skip', OUTLIER_REJECTED: 'Outlier rejected' },
};

const id: typeof en = {
  myBooks: 'Bandar Pilihan Saya', allBooks: 'Semua Bandar', selected: 'dipilih',
  best: 'Odds Terbaik', minimum: 'Odds Minimum Layak', fair: 'Odds Wajar',
  coverage: 'Bandar +EV', quoted: 'Waktu Kuotasi', stale: 'Lebih dari 30 menit',
  compare: 'Bandingkan Bandar', bookmaker: 'Bandar', odds: 'Odds', net: 'Odds Bersih',
  band: 'Kelayakan', below: 'Di bawah odds wajar', atFair: 'Setara odds wajar', outside: 'Di luar rentang odds',
  unavailable: 'Tidak ada rekaman kuotasi bandar untuk pilihan ini.',
  noPick: 'Tidak ada +EV di bandar pilihan Anda — odds minimum',
  badge: { PLAYABLE: 'Layak', MARGINAL: 'Marginal', SKIP: 'Lewati', OUTLIER_REJECTED: 'Anomali ditolak' },
};

export const lineShoppingLabels = (locale: string) => locale === 'id' ? id : en;