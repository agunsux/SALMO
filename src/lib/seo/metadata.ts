import type { Metadata } from 'next';
import { X_HANDLE, X_URL, TELEGRAM_BOT_URL } from '@/lib/config/community';
import { FOOTBALL_THIRD_PARTY_MIRRORS } from '@/lib/ledger/thirdPartyMirrors';
import { APP_LOCALES, LOCALE_META, type AppLocale, type EditorialDictionary } from '@/i18n/locales';
import type { CountryPricingProfile } from '@/lib/pricing/pppEngine';

export function resolveSiteOrigin(): string {
  const candidates = [
    process.env.NEXT_PUBLIC_SITE_URL,
    process.env.NEXT_PUBLIC_APP_URL,
    process.env.VERCEL_PROJECT_PRODUCTION_URL
      ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
      : undefined,
  ];
  for (const raw of candidates) {
    if (!raw) continue;
    const trimmed = raw.trim().replace(/\/+$/, '');
    if (
      /^https?:\/\//i.test(trimmed) &&
      !/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(trimmed)
    ) {
      return trimmed;
    }
  }
  return 'https://salmo.dev';
}

export const SITE_ORIGIN = resolveSiteOrigin();

function normalizeSeoPathSuffix(pathSuffix: string): string {
  const withoutQuery = pathSuffix.split(/[?#]/)[0].trim();
  const withoutTrailing = withoutQuery.replace(/\/+$/, '');
  if (!withoutTrailing || withoutTrailing === '/') return '';
  return withoutTrailing.startsWith('/') ? withoutTrailing : `/${withoutTrailing}`;
}

export function buildHreflangMap(pathSuffix: string): Record<string, string> {
  const cleanSuffix = normalizeSeoPathSuffix(pathSuffix);
  const languages: Record<string, string> = {};
  for (const loc of APP_LOCALES) {
    languages[LOCALE_META[loc].hreflang] = `${SITE_ORIGIN}/${loc}${cleanSuffix}`;
  }
  languages['x-default'] = `${SITE_ORIGIN}/en${cleanSuffix}`;
  return languages;
}

export function buildLocalizedMetadata({
  locale,
  pathSuffix,
  title,
  description,
}: {
  locale: AppLocale;
  pathSuffix: string;
  title: string;
  description: string;
}): Metadata {
  const cleanSuffix = normalizeSeoPathSuffix(pathSuffix);
  const canonical = `${SITE_ORIGIN}/${locale}${cleanSuffix}`;
  return {
    title,
    description,
    alternates: {
      canonical,
      languages: buildHreflangMap(cleanSuffix),
    },
    openGraph: {
      title,
      description,
      url: canonical,
      siteName: 'SALMO',
      locale: LOCALE_META[locale].hreflang,
      type: 'website',
    },
    twitter: {
      card: 'summary_large_image',
      site: X_HANDLE,
      creator: X_HANDLE,
      title,
      description,
    },
  };
}

export function buildOrganizationJsonLd() {
  return {
    '@context': 'https://schema.org',
    '@type': 'Organization',
    name: 'SALMO',
    url: SITE_ORIGIN,
    sameAs: [X_URL, TELEGRAM_BOT_URL, ...FOOTBALL_THIRD_PARTY_MIRRORS.map((mirror) => mirror.url)],
    description:
      'Quantitative football market efficiency analytics and cryptographically sealed 1-Unit prematch +EV intelligence platform.',
  };
}

export function buildSoftwareAppJsonLd(ppp: CountryPricingProfile, locale: AppLocale) {
  return {
    '@context': 'https://schema.org',
    '@type': 'SoftwareApplication',
    name: 'SALMO Football Intelligence',
    applicationCategory: 'SportsAnalyticsApplication',
    operatingSystem: 'Web',
    url: `${SITE_ORIGIN}/${locale}`,
    inLanguage: LOCALE_META[locale].hreflang,
    offers: [
      {
        '@type': 'Offer',
        name: 'Free Explorer',
        price: '0',
        priceCurrency: 'USD',
      },
      {
        '@type': 'Offer',
        name: `30-Day Pro Pass (${ppp.countryName})`,
        price: ppp.proPassUsd.toFixed(2),
        priceCurrency: 'USD',
        availability: 'https://schema.org/InStock',
      },
    ],
  };
}

export function buildLedgerDatasetJsonLd(locale: AppLocale, settledCount: number, oosMatches: number) {
  return {
    '@context': 'https://schema.org',
    '@type': 'Dataset',
    name: 'SALMO Verified 1-Unit Prematch Football +EV Ledger',
    description:
      `Append-only, SHA-256 pre-kickoff sealed 1.00 Unit flat-stake football prediction ledger covering Moneyline, quarter-line Asian Handicap, and full Asian Goal Lines (0.75–4.25), backed by a ${oosMatches.toLocaleString()}-match out-of-sample walk-forward audit (${settledCount} live forward settlements).`,
    url: `${SITE_ORIGIN}/${locale}/ledger`,
    inLanguage: LOCALE_META[locale].hreflang,
    creator: {
      '@type': 'Organization',
      name: 'SALMO',
      url: SITE_ORIGIN,
    },
    isAccessibleForFree: true,
    variableMeasured: ['ROI / Yield (%)', 'Net Profit (Units)', 'Closing Line Value (CLV %)', 'SHA-256 Seal Integrity'],
  };
}

export function buildFaqJsonLd(dict: EditorialDictionary) {
  const pairs = [
    [dict.faq.q1, dict.faq.a1],
    [dict.faq.q2, dict.faq.a2],
    [dict.faq.q3, dict.faq.a3],
    [dict.faq.q4, dict.faq.a4],
  ];
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: pairs.map(([q, a]) => ({
      '@type': 'Question',
      name: q,
      acceptedAnswer: {
        '@type': 'Answer',
        text: a,
      },
    })),
  };
}

export function buildToolsWebAppJsonLd(locale: AppLocale, dict: EditorialDictionary) {
  return {
    '@context': 'https://schema.org',
    '@type': 'WebApplication',
    name: dict.tools.title,
    description: dict.tools.subtitle,
    url: `${SITE_ORIGIN}/${locale}/tools`,
    applicationCategory: 'UtilitiesApplication',
    operatingSystem: 'Web',
    inLanguage: LOCALE_META[locale].hreflang,
    isAccessibleForFree: true,
    offers: {
      '@type': 'Offer',
      price: '0',
      priceCurrency: 'USD',
    },
    publisher: {
      '@type': 'Organization',
      name: 'SALMO',
      url: SITE_ORIGIN,
    },
  };
}

export function buildCompareArticleJsonLd({
  locale,
  pathSuffix,
  headline,
  description,
  dateModified = '2026-11-30',
}: {
  locale: AppLocale;
  pathSuffix: string;
  headline: string;
  description: string;
  dateModified?: string;
}) {
  const cleanSuffix = pathSuffix.startsWith('/') ? pathSuffix : `/${pathSuffix}`;
  const url = `${SITE_ORIGIN}/${locale}${cleanSuffix}`;
  return {
    '@context': 'https://schema.org',
    '@type': 'Article',
    headline,
    description,
    datePublished: '2026-11-30',
    dateModified,
    inLanguage: LOCALE_META[locale].hreflang,
    mainEntityOfPage: {
      '@type': 'WebPage',
      '@id': url,
    },
    author: {
      '@type': 'Organization',
      name: 'SALMO',
      url: SITE_ORIGIN,
    },
    publisher: {
      '@type': 'Organization',
      name: 'SALMO',
      url: SITE_ORIGIN,
    },
  };
}

export function buildCompareFaqJsonLd(
  items: ReadonlyArray<{ question: string; answer: string }>
) {
  return {
    '@context': 'https://schema.org',
    '@type': 'FAQPage',
    mainEntity: items.map(({ question, answer }) => ({
      '@type': 'Question',
      name: question,
      acceptedAnswer: {
        '@type': 'Answer',
        text: answer,
      },
    })),
  };
}

export function buildBreadcrumbJsonLd(
  items: ReadonlyArray<{ name: string; url: string }>
) {
  return {
    '@context': 'https://schema.org',
    '@type': 'BreadcrumbList',
    itemListElement: items.map((item, idx) => ({
      '@type': 'ListItem',
      position: idx + 1,
      name: item.name,
      item: item.url,
    })),
  };
}

export function buildSportsEventJsonLd({
  locale,
  slug,
  homeTeam,
  awayTeam,
  leagueName,
  kickoffUtc,
  settled,
}: {
  locale: AppLocale;
  slug: string;
  homeTeam: string;
  awayTeam: string;
  leagueName: string;
  kickoffUtc: string;
  settled: boolean;
}) {
  return {
    '@context': 'https://schema.org',
    '@type': 'SportsEvent',
    name: `${homeTeam} vs ${awayTeam}`,
    description: `Cryptographically sealed pre-kickoff market efficiency proof for ${homeTeam} vs ${awayTeam} (${leagueName}).`,
    startDate: kickoffUtc,
    eventStatus: settled
      ? 'https://schema.org/EventCompleted'
      : 'https://schema.org/EventScheduled',
    sport: 'Soccer',
    url: `${SITE_ORIGIN}/${locale}/match/${slug}`,
    homeTeam: { '@type': 'SportsTeam', name: homeTeam },
    awayTeam: { '@type': 'SportsTeam', name: awayTeam },
    organizer: { '@type': 'SportsOrganization', name: leagueName },
  };
}
