import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Daily Qualified Football Value Picks | SALMO',
  description:
    'Daily vetted prematch football selections from SALMO canonical pricing pipeline across Asian Handicap, Over/Under, and Both Teams to Score. Fail-closed with zero synthetic picks.',
  alternates: {
    canonical: 'https://salmo.dev/daily-picks',
  },
  openGraph: {
    title: 'Daily Qualified Football Value Picks | SALMO.DEV',
    description:
      'Fail-closed daily prematch football intelligence selections verified against sharp closing benchmarks.',
    url: 'https://salmo.dev/daily-picks',
    siteName: 'SALMO.DEV',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Daily Qualified Football Value Picks | SALMO.DEV',
    description:
      'Fail-closed daily prematch football intelligence selections verified against sharp closing benchmarks.',
  },
};

export default function DailyPicksLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
