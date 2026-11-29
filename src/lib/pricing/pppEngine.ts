/**
 * SALMO — 4-Tier Purchasing Power Parity (PPP) Fair-Access Pricing Engine.
 *
 * Principles:
 * - Zero scammy "70% OFF SALE!" strikethroughs — calm, dignified Regional Fair-Access Pricing.
 * - Non-recurring 30-Day Pro Pass hero (zero auto-renew traps).
 * - Public Verified 1-Unit Ledger stays 100% free & unlocked forever.
 * - Fail-closed unknown country -> Tier 1 (1.00x) to prevent VPN arbitrage.
 */

export type PppTierNumber = 1 | 2 | 3 | 4;
export type PlanId = 'free' | 'pro_pass_30d' | 'pro_pass_annual' | 'quant_pro';

export interface CountryPricingProfile {
  countryCode: string;
  countryName: string;
  tier: PppTierNumber;
  multiplier: number;
  currency: string;
  proPassUsd: number;
  proPassAnnualUsd: number;
  quantProUsd: number;
  proPassLocalDisplay: string;
  proPassAnnualMonthlyDisplay: string;
  proPassAnnualTotalDisplay: string;
  quantProLocalDisplay: string;
  paymentMethods: string[];
  isPppAdjusted: boolean;
}

interface CountryOverride {
  name: string;
  tier: PppTierNumber;
  currency: string;
  proPassLocal: string;
  proPassAnnualMonthlyLocal: string;
  proPassAnnualTotalLocal: string;
  quantProLocal: string;
  payments: string[];
}

const TIER_BASE_USD: Record<PppTierNumber, { multiplier: number; proPass: number; quantPro: number }> = {
  1: { multiplier: 1.0, proPass: 24.99, quantPro: 49.99 },
  2: { multiplier: 0.65, proPass: 15.99, quantPro: 32.99 },
  3: { multiplier: 0.45, proPass: 10.99, quantPro: 21.99 },
  4: { multiplier: 0.3, proPass: 7.49, quantPro: 14.99 },
};

const TIER1_EU_PAYMENTS = ['Card', 'Apple Pay', 'SEPA'];
const TIER1_GLOBAL_PAYMENTS = ['Card', 'Apple Pay'];

const COUNTRIES: Record<string, CountryOverride> = {
  // Tier 1 (1.00x)
  US: { name: 'United States', tier: 1, currency: 'USD', proPassLocal: '$24.99', proPassAnnualMonthlyLocal: '$17.49', proPassAnnualTotalLocal: '$209.90', quantProLocal: '$49.99', payments: TIER1_GLOBAL_PAYMENTS },
  GB: { name: 'United Kingdom', tier: 1, currency: 'GBP', proPassLocal: '£19.99', proPassAnnualMonthlyLocal: '£13.99', proPassAnnualTotalLocal: '£167.90', quantProLocal: '£39.99', payments: ['Card', 'Apple Pay', 'Faster Payments'] },
  DE: { name: 'Germany', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: TIER1_EU_PAYMENTS },
  FR: { name: 'France', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: TIER1_EU_PAYMENTS },
  CH: { name: 'Switzerland', tier: 1, currency: 'CHF', proPassLocal: 'CHF 22.90', proPassAnnualMonthlyLocal: 'CHF 15.90', proPassAnnualTotalLocal: 'CHF 191.00', quantProLocal: 'CHF 44.90', payments: ['Card', 'Apple Pay', 'TWINT'] },
  AU: { name: 'Australia', tier: 1, currency: 'AUD', proPassLocal: 'A$37.90', proPassAnnualMonthlyLocal: 'A$26.50', proPassAnnualTotalLocal: 'A$318.00', quantProLocal: 'A$74.90', payments: TIER1_GLOBAL_PAYMENTS },
  CA: { name: 'Canada', tier: 1, currency: 'CAD', proPassLocal: 'CA$33.90', proPassAnnualMonthlyLocal: 'CA$23.70', proPassAnnualTotalLocal: 'CA$284.00', quantProLocal: 'CA$67.90', payments: TIER1_GLOBAL_PAYMENTS },
  SG: { name: 'Singapore', tier: 1, currency: 'SGD', proPassLocal: 'S$33.90', proPassAnnualMonthlyLocal: 'S$23.70', proPassAnnualTotalLocal: 'S$284.00', quantProLocal: 'S$67.90', payments: ['Card', 'Apple Pay', 'PayNow'] },
  NL: { name: 'Netherlands', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: ['Card', 'Apple Pay', 'iDEAL', 'SEPA'] },
  BE: { name: 'Belgium', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: ['Card', 'Bancontact', 'SEPA'] },
  SE: { name: 'Sweden', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: TIER1_EU_PAYMENTS },
  NO: { name: 'Norway', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: TIER1_GLOBAL_PAYMENTS },
  DK: { name: 'Denmark', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: TIER1_EU_PAYMENTS },
  IE: { name: 'Ireland', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: TIER1_EU_PAYMENTS },
  AT: { name: 'Austria', tier: 1, currency: 'EUR', proPassLocal: '€23.90', proPassAnnualMonthlyLocal: '€16.70', proPassAnnualTotalLocal: '€199.90', quantProLocal: '€46.90', payments: TIER1_EU_PAYMENTS },

  // Tier 2 (0.65x)
  IT: { name: 'Italy', tier: 2, currency: 'EUR', proPassLocal: '€14.90', proPassAnnualMonthlyLocal: '€10.40', proPassAnnualTotalLocal: '€124.90', quantProLocal: '€29.90', payments: TIER1_EU_PAYMENTS },
  ES: { name: 'Spain', tier: 2, currency: 'EUR', proPassLocal: '€14.90', proPassAnnualMonthlyLocal: '€10.40', proPassAnnualTotalLocal: '€124.90', quantProLocal: '€29.90', payments: TIER1_EU_PAYMENTS },
  PT: { name: 'Portugal', tier: 2, currency: 'EUR', proPassLocal: '€14.90', proPassAnnualMonthlyLocal: '€10.40', proPassAnnualTotalLocal: '€124.90', quantProLocal: '€29.90', payments: ['Card', 'MB WAY', 'SEPA'] },
  PL: { name: 'Poland', tier: 2, currency: 'EUR', proPassLocal: '€14.90', proPassAnnualMonthlyLocal: '€10.40', proPassAnnualTotalLocal: '€124.90', quantProLocal: '€29.90', payments: ['Card', 'BLIK', 'SEPA'] },
  GR: { name: 'Greece', tier: 2, currency: 'EUR', proPassLocal: '€14.90', proPassAnnualMonthlyLocal: '€10.40', proPassAnnualTotalLocal: '€124.90', quantProLocal: '€29.90', payments: TIER1_EU_PAYMENTS },
  CZ: { name: 'Czechia', tier: 2, currency: 'EUR', proPassLocal: '€14.90', proPassAnnualMonthlyLocal: '€10.40', proPassAnnualTotalLocal: '€124.90', quantProLocal: '€29.90', payments: TIER1_EU_PAYMENTS },
  CL: { name: 'Chile', tier: 2, currency: 'USD', proPassLocal: '$15.99', proPassAnnualMonthlyLocal: '$11.19', proPassAnnualTotalLocal: '$134.30', quantProLocal: '$32.99', payments: TIER1_GLOBAL_PAYMENTS },
  UY: { name: 'Uruguay', tier: 2, currency: 'USD', proPassLocal: '$15.99', proPassAnnualMonthlyLocal: '$11.19', proPassAnnualTotalLocal: '$134.30', quantProLocal: '$32.99', payments: TIER1_GLOBAL_PAYMENTS },

  // Tier 3 (0.45x)
  ID: { name: 'Indonesia', tier: 3, currency: 'IDR', proPassLocal: 'Rp 149.000', proPassAnnualMonthlyLocal: 'Rp 104.000', proPassAnnualTotalLocal: 'Rp 1.249.000', quantProLocal: 'Rp 329.000', payments: ['QRIS', 'GoPay / OVO', 'Card', 'Virtual Account'] },
  BR: { name: 'Brazil', tier: 3, currency: 'BRL', proPassLocal: 'R$ 54,90', proPassAnnualMonthlyLocal: 'R$ 38,40', proPassAnnualTotalLocal: 'R$ 461,00', quantProLocal: 'R$ 109,90', payments: ['Pix', 'Card', 'Apple Pay'] },
  TR: { name: 'Türkiye', tier: 3, currency: 'TRY', proPassLocal: '₺379', proPassAnnualMonthlyLocal: '₺265', proPassAnnualTotalLocal: '₺3.180', quantProLocal: '₺749', payments: ['Card', 'Troy', 'Apple Pay'] },
  MX: { name: 'Mexico', tier: 3, currency: 'MXN', proPassLocal: 'MX$199', proPassAnnualMonthlyLocal: 'MX$139', proPassAnnualTotalLocal: 'MX$1,669', quantProLocal: 'MX$399', payments: ['Card', 'SPEI', 'Apple Pay'] },
  CO: { name: 'Colombia', tier: 3, currency: 'USD', proPassLocal: '$10.99', proPassAnnualMonthlyLocal: '$7.69', proPassAnnualTotalLocal: '$92.30', quantProLocal: '$21.99', payments: ['Card', 'PSE'] },
  TH: { name: 'Thailand', tier: 3, currency: 'THB', proPassLocal: '฿389', proPassAnnualMonthlyLocal: '฿272', proPassAnnualTotalLocal: '฿3,269', quantProLocal: '฿769', payments: ['PromptPay', 'Card', 'Apple Pay'] },
  MY: { name: 'Malaysia', tier: 3, currency: 'MYR', proPassLocal: 'RM 49', proPassAnnualMonthlyLocal: 'RM 34', proPassAnnualTotalLocal: 'RM 409', quantProLocal: 'RM 99', payments: ['FPX', 'GrabPay', 'Card'] },
  ZA: { name: 'South Africa', tier: 3, currency: 'USD', proPassLocal: '$10.99', proPassAnnualMonthlyLocal: '$7.69', proPassAnnualTotalLocal: '$92.30', quantProLocal: '$21.99', payments: TIER1_GLOBAL_PAYMENTS },

  // Tier 4 (0.30x)
  VN: { name: 'Vietnam', tier: 4, currency: 'VND', proPassLocal: '₫189.000', proPassAnnualMonthlyLocal: '₫132.000', proPassAnnualTotalLocal: '₫1.589.000', quantProLocal: '₫379.000', payments: ['VietQR', 'MoMo', 'Card'] },
  PH: { name: 'Philippines', tier: 4, currency: 'PHP', proPassLocal: '₱429', proPassAnnualMonthlyLocal: '₱299', proPassAnnualTotalLocal: '₱3,590', quantProLocal: '₱849', payments: ['GCash', 'Maya', 'Card'] },
  IN: { name: 'India', tier: 4, currency: 'INR', proPassLocal: '₹629', proPassAnnualMonthlyLocal: '₹439', proPassAnnualTotalLocal: '₹5,269', quantProLocal: '₹1,249', payments: ['UPI', 'Card'] },
  NG: { name: 'Nigeria', tier: 4, currency: 'USD', proPassLocal: '$7.49', proPassAnnualMonthlyLocal: '$5.24', proPassAnnualTotalLocal: '$62.90', quantProLocal: '$14.99', payments: ['Card', 'Bank Transfer'] },
  KE: { name: 'Kenya', tier: 4, currency: 'USD', proPassLocal: '$7.49', proPassAnnualMonthlyLocal: '$5.24', proPassAnnualTotalLocal: '$62.90', quantProLocal: '$14.99', payments: ['M-Pesa', 'Card'] },
  PE: { name: 'Peru', tier: 4, currency: 'USD', proPassLocal: '$7.49', proPassAnnualMonthlyLocal: '$5.24', proPassAnnualTotalLocal: '$62.90', quantProLocal: '$14.99', payments: ['Card', 'Yape'] },
};

export const SELECTABLE_PPP_COUNTRIES: ReadonlyArray<{ code: string; name: string; tier: PppTierNumber }> = [
  { code: 'US', name: 'United States (Tier 1)', tier: 1 },
  { code: 'GB', name: 'United Kingdom (Tier 1)', tier: 1 },
  { code: 'DE', name: 'Germany / EU (Tier 1)', tier: 1 },
  { code: 'FR', name: 'France (Tier 1)', tier: 1 },
  { code: 'IT', name: 'Italy (Tier 2)', tier: 2 },
  { code: 'ES', name: 'Spain (Tier 2)', tier: 2 },
  { code: 'PT', name: 'Portugal (Tier 2)', tier: 2 },
  { code: 'ID', name: 'Indonesia (Tier 3)', tier: 3 },
  { code: 'BR', name: 'Brazil (Tier 3)', tier: 3 },
  { code: 'TR', name: 'Türkiye (Tier 3)', tier: 3 },
  { code: 'TH', name: 'Thailand (Tier 3)', tier: 3 },
  { code: 'MX', name: 'Mexico (Tier 3)', tier: 3 },
  { code: 'VN', name: 'Vietnam (Tier 4)', tier: 4 },
  { code: 'PH', name: 'Philippines (Tier 4)', tier: 4 },
  { code: 'IN', name: 'India (Tier 4)', tier: 4 },
  { code: 'NG', name: 'Nigeria (Tier 4)', tier: 4 },
];

export function defaultCountryForLocale(locale: string): string {
  const map: Record<string, string> = {
    en: 'US',
    es: 'ES',
    'pt-br': 'BR',
    id: 'ID',
    tr: 'TR',
    it: 'IT',
    de: 'DE',
    fr: 'FR',
    vi: 'VN',
    th: 'TH',
  };
  return map[locale.toLowerCase()] ?? 'US';
}

export function getPppPricing(countryCode?: string | null): CountryPricingProfile {
  const norm = String(countryCode ?? '').trim().toUpperCase();
  const entry = COUNTRIES[norm];

  if (!entry) {
    // Fail-closed unknown country -> Tier 1 (1.00x) standard global pricing
    const base = TIER_BASE_USD[1];
    return {
      countryCode: norm && /^[A-Z]{2}$/.test(norm) ? norm : 'US',
      countryName: 'Global (Standard)',
      tier: 1,
      multiplier: base.multiplier,
      currency: 'USD',
      proPassUsd: base.proPass,
      proPassAnnualUsd: Number((base.proPass * 12 * 0.7).toFixed(2)),
      quantProUsd: base.quantPro,
      proPassLocalDisplay: `$${base.proPass.toFixed(2)}`,
      proPassAnnualMonthlyDisplay: `$${(base.proPass * 0.7).toFixed(2)}`,
      proPassAnnualTotalDisplay: `$${(base.proPass * 12 * 0.7).toFixed(2)}`,
      quantProLocalDisplay: `$${base.quantPro.toFixed(2)}`,
      paymentMethods: TIER1_GLOBAL_PAYMENTS,
      isPppAdjusted: false,
    };
  }

  const base = TIER_BASE_USD[entry.tier];
  return {
    countryCode: norm,
    countryName: entry.name,
    tier: entry.tier,
    multiplier: base.multiplier,
    currency: entry.currency,
    proPassUsd: base.proPass,
    proPassAnnualUsd: Number((base.proPass * 12 * 0.7).toFixed(2)),
    quantProUsd: base.quantPro,
    proPassLocalDisplay: entry.proPassLocal,
    proPassAnnualMonthlyDisplay: entry.proPassAnnualMonthlyLocal,
    proPassAnnualTotalDisplay: entry.proPassAnnualTotalLocal,
    quantProLocalDisplay: entry.quantProLocal,
    paymentMethods: entry.payments,
    isPppAdjusted: entry.tier > 1,
  };
}

export function detectCountryFromHeaders(
  getHeader: (name: string) => string | null | undefined,
  fallbackLocale = 'en'
): string {
  const raw = getHeader('x-vercel-ip-country') || getHeader('cf-ipcountry') || getHeader('x-salmo-country');
  if (raw && /^[A-Za-z]{2}$/.test(raw.trim())) {
    return raw.trim().toUpperCase();
  }
  return defaultCountryForLocale(fallbackLocale);
}
