import { redirect } from 'next/navigation';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { currentMember } from '@/lib/auth/supabaseServer';
import { loadDashboard } from '@/lib/member/memberDashboard';
import { MemberDashboardView } from '@/components/editorial/MemberDashboardView';

export const dynamic = 'force-dynamic';
export const metadata = { robots: { index: false, follow: false } };

export default async function Dashboard({ params }: { params: Promise<{ locale: string }> }) {
  const locale = normalizeLocale((await params).locale);
  const member = await currentMember();
  if (!member) redirect(`/${locale}/login?next=/${locale}/dashboard`);
  const dict = getDictionary(locale);
  const data = await loadDashboard(member).catch(() => null);
  return data ? <MemberDashboardView locale={locale} dict={dict} data={data} />
    : <section className="bento-card p-6"><h1 className="font-display text-2xl font-bold">{dict.dashboard.title}</h1><p>{dict.dashboard.unavailable}</p></section>;
}