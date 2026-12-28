import type { Metadata } from 'next';
import { CryptoEventsLabView } from '@/components/CryptoEventsLabView';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';

const subtitle = 'Institutional Options-Implied Fair Probability (Deribit) vs. Binary Event Contracts (Kalshi & Polymarket) · Read-Only · Gross EV Before Venue Fees';
type Props = { params: Promise<{ locale: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const locale = normalizeLocale((await params).locale);
  return buildLocalizedMetadata({ locale, pathSuffix: '/crypto-events', title: 'Crypto Events Lab — SALMO', description: subtitle });
}

export default async function CryptoEventsPage({ params }: Props) {
  const locale = normalizeLocale((await params).locale);
  return <CryptoEventsLabView locale={locale} label={getDictionary(locale).nav.cryptoEvents} subtitle={subtitle} />;
}
