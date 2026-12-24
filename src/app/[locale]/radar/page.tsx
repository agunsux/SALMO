import type { Metadata } from 'next';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { getUpcomingFairPriceFixtures } from '@/lib/ledger/fairPriceQueries';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';
import { FairPriceRadar } from '@/components/editorial/FairPriceRadar';

export const revalidate = 120;

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale: raw } = await params;
  const locale = normalizeLocale(raw);
  return buildLocalizedMetadata({ locale, pathSuffix: '/radar', title: `${getDictionary(locale).phase11.radarTitle} — SALMO`, description: getDictionary(locale).phase11.radarDescription });
}

export default async function RadarPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale: raw } = await params;
  const locale = normalizeLocale(raw);
  const fixtures = await getUpcomingFairPriceFixtures();
  return <FairPriceRadar fixtures={fixtures} locale={locale} />;
}