import { currentMember } from '@/lib/auth/supabaseServer';
import { loadProfile } from '@/lib/member/memberDashboard';
import { isAdminUser } from '@/lib/auth/adminIdentity';
import { headers } from 'next/headers';
import { notFound } from 'next/navigation';
import { getDictionary, isAppLocale, type AppLocale } from '@/i18n/locales';
import { detectCountryFromHeaders } from '@/lib/pricing/pppEngine';
import { EditorialProvider } from '@/components/editorial/EditorialContext';
import { EditorialShell } from '@/components/editorial/EditorialShell';

export const dynamic = 'force-dynamic';

export default async function LocalizedEditorialLayout({
  children,
  params,
}: {
  children: React.ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale: rawLocale } = await params;
  const normalized = rawLocale.toLowerCase();
  if (!isAppLocale(normalized)) {
    notFound();
  }
  const locale: AppLocale = normalized;
  const dict = getDictionary(locale);
  const [hdrs, member] = await Promise.all([headers(), currentMember()]);
  const isAdmin = isAdminUser(member);
  const profile = member ? await loadProfile(member).catch(() => null) : null;
  const initialCountryCode = detectCountryFromHeaders((name) => hdrs.get(name), locale);

  return (
    <EditorialProvider locale={locale} initialCountryCode={initialCountryCode}>
      <EditorialShell locale={locale} dict={dict} member={Boolean(member)} isAdmin={isAdmin} memberCode={profile?.member_code}>
        {children}
      </EditorialShell>
    </EditorialProvider>
  );
}
