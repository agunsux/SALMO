import type { Metadata } from 'next';
import Link from 'next/link';
import { SalmoBrandLogo } from '@/components/brand/SalmoBrandLogo';

export const metadata: Metadata = {
  title: 'Offline',
  robots: { index: false, follow: false },
};

export default function OfflinePage() {
  return (
    <main className="grid min-h-dvh place-items-center px-6" style={{ background: '#141517', color: '#F3F0E8' }}>
      <section className="max-w-md space-y-5 text-center">
        <SalmoBrandLogo variant="stacked" surface="dark" align="center" />
        <h1 className="font-display text-3xl font-bold">You’re offline</h1>
        <p className="text-sm leading-relaxed">Reconnect to view current picks and the verified ledger.</p>
        <Link href="/en" className="inline-flex min-h-11 items-center rounded-full border border-current px-5 text-sm font-semibold">Return home</Link>
      </section>
    </main>
  );
}