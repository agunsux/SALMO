export type OddsFormat = 'decimal' | 'hk' | 'indo' | 'malay' | 'american';

export const ODDS_FORMATS: ReadonlyArray<{ id: OddsFormat; label: string; shortLabel: string }> = [
  { id: 'decimal', label: 'Decimal (1.95)', shortLabel: 'DEC' },
  { id: 'hk', label: 'Hong Kong (0.95)', shortLabel: 'HK' },
  { id: 'indo', label: 'Indo (-1.05)', shortLabel: 'INDO' },
  { id: 'malay', label: 'Malay (+0.95)', shortLabel: 'MY' },
  { id: 'american', label: 'American (-105)', shortLabel: 'US' },
];

export function defaultOddsFormatForLocale(locale: string): OddsFormat {
  const norm = locale.toLowerCase();
  if (norm === 'en-us') return 'american';
  // Global standard Decimal; SEA locales (id/vi/th) default to Decimal with 1-click Indo/HK/Malay toggle
  return 'decimal';
}

export function decimalToHongKong(decimal: number): number {
  if (!Number.isFinite(decimal) || decimal <= 1.0) throw new Error(`Invalid decimal odds: ${decimal}`);
  return Number((decimal - 1.0).toFixed(4));
}

export function hongKongToDecimal(hk: number): number {
  if (!Number.isFinite(hk) || hk <= 0.0) throw new Error(`Invalid Hong Kong odds: ${hk}`);
  return Number((hk + 1.0).toFixed(4));
}

export function decimalToIndo(decimal: number): number {
  if (!Number.isFinite(decimal) || decimal <= 1.0) throw new Error(`Invalid decimal odds: ${decimal}`);
  if (decimal >= 2.0) return Number((decimal - 1.0).toFixed(4));
  return Number((-1.0 / (decimal - 1.0)).toFixed(4));
}

export function indoToDecimal(indo: number): number {
  if (!Number.isFinite(indo) || indo === 0 || (indo > -1 && indo < 1)) {
    throw new Error(`Invalid Indonesian odds: ${indo}`);
  }
  if (indo >= 1.0) return Number((indo + 1.0).toFixed(4));
  return Number((1.0 - 1.0 / indo).toFixed(4));
}

export function decimalToMalay(decimal: number): number {
  if (!Number.isFinite(decimal) || decimal <= 1.0) throw new Error(`Invalid decimal odds: ${decimal}`);
  if (decimal <= 2.0) return Number((decimal - 1.0).toFixed(4));
  return Number((-1.0 / (decimal - 1.0)).toFixed(4));
}

export function malayToDecimal(malay: number): number {
  if (!Number.isFinite(malay) || malay === 0 || malay > 1.0 || malay < -1.0) {
    throw new Error(`Invalid Malay odds: ${malay}`);
  }
  if (malay > 0) return Number((1.0 + malay).toFixed(4));
  return Number((1.0 - 1.0 / malay).toFixed(4));
}

export function decimalToAmerican(decimal: number): number {
  if (!Number.isFinite(decimal) || decimal <= 1.0) throw new Error(`Invalid decimal odds: ${decimal}`);
  if (decimal >= 2.0) return Math.round((decimal - 1.0) * 100);
  return Math.round(-100 / (decimal - 1.0));
}

export function americanToDecimal(american: number): number {
  if (!Number.isFinite(american) || (american > -100 && american < 100)) {
    throw new Error(`Invalid American odds: ${american}`);
  }
  if (american >= 100) return Number((1.0 + american / 100).toFixed(4));
  return Number((1.0 + 100 / Math.abs(american)).toFixed(4));
}

/**
 * Formats canonical Decimal odds into any target display format (`decimal`, `hk`, `indo`, `malay`, `american`).
 */
export function formatOdds(decimal: number | null | undefined, format: OddsFormat = 'decimal'): string {
  if (decimal === null || decimal === undefined || !Number.isFinite(Number(decimal)) || Number(decimal) <= 1.0) {
    return '—';
  }
  const d = Number(decimal);
  switch (format) {
    case 'decimal':
      return d.toFixed(2);
    case 'hk':
      return decimalToHongKong(d).toFixed(2);
    case 'indo': {
      const v = decimalToIndo(d);
      return `${v >= 0 ? '+' : ''}${v.toFixed(2)}`;
    }
    case 'malay': {
      const v = decimalToMalay(d);
      return `${v >= 0 ? '+' : ''}${v.toFixed(2)}`;
    }
    case 'american': {
      const v = decimalToAmerican(d);
      return `${v > 0 ? '+' : ''}${v}`;
    }
  }
}
