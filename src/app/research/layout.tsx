import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Quantitative Football Research Ledger | SALMO',
  description:
    'Explore SALMO mathematical projection rows, probability calibration, and league efficiency audit records across canonical European football competitions.',
  alternates: {
    canonical: 'https://salmo.dev/research',
  },
  openGraph: {
    title: 'Quantitative Football Research Ledger | SALMO.DEV',
    description:
      'Direct mathematical projection ledger evaluating prematch permutations across canonical European football leagues.',
    url: 'https://salmo.dev/research',
    siteName: 'SALMO.DEV',
    type: 'website',
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Quantitative Football Research Ledger | SALMO.DEV',
    description:
      'Direct mathematical projection ledger evaluating prematch permutations across canonical European football leagues.',
  },
};

export default function ResearchLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
