import type { Metadata } from 'next';
import Link from 'next/link';
import { redirect } from 'next/navigation';
import { ShieldAlert } from 'lucide-react';
import { getAdminSessionStatus } from '@/lib/auth/adminSession';
import { getAdminAnalyticsSummary } from '@/lib/analytics/analyticsQueries';
import { AdminAnalyticsDashboard } from '@/components/admin/AdminAnalyticsDashboard';

export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: 'Admin Traffic & Geo Analytics — SALMO',
  robots: { index: false, follow: false },
};

export default async function AdminAnalyticsPage() {
  const status = await getAdminSessionStatus();

  if (status.state === 'unauthenticated') {
    redirect('/en/login?next=/admin/analytics');
  }

  if (status.state === 'forbidden') {
    return (
      <main className="flex min-h-screen items-center justify-center bg-[var(--bg-canvas)] px-4 text-[var(--text-primary)]">
        <section className="bento-card max-w-md space-y-4 border-t-2 border-t-[var(--quant-negative)] p-7 text-center">
          <ShieldAlert className="mx-auto h-9 w-9 text-[var(--quant-negative)]" />
          <h1 className="font-display text-2xl font-bold">403 — Admin Access Required</h1>
          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
            Your signed-in account ({status.email}) is not authorized to view SALMO private analytics.
            Ensure your email is listed in server <code className="font-quant">ADMIN_EMAILS</code>.
          </p>
          <div className="pt-2">
            <Link
              href="/en/picks"
              className="inline-flex rounded-full bg-[var(--accent-terracotta)] px-5 py-2 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
            >
              Return to SALMO
            </Link>
          </div>
        </section>
      </main>
    );
  }

  const initialData = await getAdminAnalyticsSummary('7d');
  return <AdminAnalyticsDashboard initialData={initialData} adminEmail={status.email} />;
}
