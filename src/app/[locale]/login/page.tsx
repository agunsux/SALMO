import { redirect } from 'next/navigation';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { currentMember } from '@/lib/auth/supabaseServer';
import { MagicLinkForm } from '@/components/editorial/MagicLinkForm';

export const metadata = { robots: { index: false, follow: false } };

export default async function LoginPage({ params, searchParams }: {
  params: Promise<{ locale: string }>; searchParams: Promise<{ error?: string }>;
}) {
  const locale = normalizeLocale((await params).locale);
  if (await currentMember()) redirect(`/${locale}/picks`);
  const dict = getDictionary(locale);
  return <section className="bento-card mx-auto max-w-lg space-y-5 border-t-2 border-t-[var(--accent-terracotta)] p-6 sm:p-9">
    <div className="font-quant text-xs uppercase tracking-widest text-[var(--accent-terracotta)]">SALMO / FREE BETA</div>
    <h1 className="font-display text-3xl font-bold">{dict.member.title}</h1>
    <p className="text-[var(--text-secondary)]">{dict.member.subtitle}</p>
    <MagicLinkForm locale={locale} dict={dict} invalidLink={(await searchParams).error === 'link'} />
  </section>;
}
