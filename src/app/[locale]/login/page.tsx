import { redirect } from 'next/navigation';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { currentMember } from '@/lib/auth/supabaseServer';
import { sanitizeNextPath } from '@/lib/auth/magicLink';
import { MagicLinkForm } from '@/components/editorial/MagicLinkForm';
import { SalmoBrandLogo } from '@/components/brand/SalmoBrandLogo';

export const metadata = { robots: { index: false, follow: false } };

export default async function LoginPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ error?: string; next?: string }>;
}) {
  const locale = normalizeLocale((await params).locale);
  const query = await searchParams;
  const safeNext = sanitizeNextPath(query.next, locale);
  if (await currentMember()) redirect(safeNext);

  const dict = getDictionary(locale);
  const invalidLink = query.error === 'link_expired' || query.error === 'link';

  return (
    <section className="bento-card mx-auto max-w-lg space-y-5 border-t-2 border-t-[var(--accent-terracotta)] p-6 sm:p-9">
      <div className="flex flex-col items-center gap-3 text-[var(--text-primary)]">
        <SalmoBrandLogo variant="stacked" align="center" />
        <span className="font-quant text-xs font-semibold uppercase tracking-widest text-[var(--accent-terracotta)]">Free Beta</span>
      </div>
      <h1 className="font-display text-3xl font-bold text-[var(--text-primary)]">
        {dict.member.title}
      </h1>
      <p className="text-sm leading-relaxed text-[var(--text-secondary)]">
        {dict.member.subtitle}
      </p>
      <MagicLinkForm
        locale={locale}
        dict={dict}
        invalidLink={invalidLink}
        nextPath={safeNext}
      />
    </section>
  );
}
