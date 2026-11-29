import en from './messages/en.json';
import es from './messages/es.json';
import ptBr from './messages/pt-br.json';
import id from './messages/id.json';
import tr from './messages/tr.json';
import it from './messages/it.json';
import de from './messages/de.json';
import fr from './messages/fr.json';
import vi from './messages/vi.json';
import th from './messages/th.json';

export const APP_LOCALES = [
  'en',
  'es',
  'pt-br',
  'id',
  'tr',
  'it',
  'de',
  'fr',
  'vi',
  'th',
] as const;

export type AppLocale = (typeof APP_LOCALES)[number];
export const DEFAULT_LOCALE: AppLocale = 'en';

export interface LocaleMeta {
  code: AppLocale;
  hreflang: string;
  label: string;
  nativeName: string;
  regionHint: string;
}

export const LOCALE_META: Record<AppLocale, LocaleMeta> = {
  en: { code: 'en', hreflang: 'en', label: 'EN', nativeName: 'English', regionHint: 'Global' },
  es: { code: 'es', hreflang: 'es', label: 'ES', nativeName: 'Español', regionHint: 'España & LatAm' },
  'pt-br': { code: 'pt-br', hreflang: 'pt-BR', label: 'PT', nativeName: 'Português (BR)', regionHint: 'Brasil & Portugal' },
  id: { code: 'id', hreflang: 'id', label: 'ID', nativeName: 'Bahasa Indonesia', regionHint: 'Indonesia' },
  tr: { code: 'tr', hreflang: 'tr', label: 'TR', nativeName: 'Türkçe', regionHint: 'Türkiye' },
  it: { code: 'it', hreflang: 'it', label: 'IT', nativeName: 'Italiano', regionHint: 'Italia' },
  de: { code: 'de', hreflang: 'de', label: 'DE', nativeName: 'Deutsch', regionHint: 'DACH' },
  fr: { code: 'fr', hreflang: 'fr', label: 'FR', nativeName: 'Français', regionHint: 'France & BE' },
  vi: { code: 'vi', hreflang: 'vi', label: 'VI', nativeName: 'Tiếng Việt', regionHint: 'Việt Nam' },
  th: { code: 'th', hreflang: 'th', label: 'TH', nativeName: 'ไทย', regionHint: 'ประเทศไทย' },
};

export type EditorialDictionary = typeof en;

const DICTIONARIES: Record<AppLocale, EditorialDictionary> = {
  en,
  es,
  'pt-br': ptBr,
  id,
  tr,
  it,
  de,
  fr,
  vi,
  th,
};

export function isAppLocale(value: string | undefined | null): value is AppLocale {
  return Boolean(value && (APP_LOCALES as readonly string[]).includes(value.toLowerCase()));
}

export function normalizeLocale(value: string | undefined | null): AppLocale {
  const norm = String(value ?? '').trim().toLowerCase();
  return isAppLocale(norm) ? norm : DEFAULT_LOCALE;
}

export function getDictionary(locale: string): EditorialDictionary {
  return DICTIONARIES[normalizeLocale(locale)];
}

export function detectLocaleFromAcceptLanguage(headerValue: string | null | undefined): AppLocale {
  if (!headerValue) return DEFAULT_LOCALE;
  const parts = headerValue
    .toLowerCase()
    .split(',')
    .map((p) => p.split(';')[0].trim());
  for (const raw of parts) {
    if (raw === 'pt-br' || raw.startsWith('pt')) return 'pt-br';
    if (raw.startsWith('id') || raw.startsWith('in')) return 'id';
    if (raw.startsWith('es')) return 'es';
    if (raw.startsWith('tr')) return 'tr';
    if (raw.startsWith('it')) return 'it';
    if (raw.startsWith('de')) return 'de';
    if (raw.startsWith('fr')) return 'fr';
    if (raw.startsWith('vi')) return 'vi';
    if (raw.startsWith('th')) return 'th';
    if (raw.startsWith('en')) return 'en';
  }
  return DEFAULT_LOCALE;
}
