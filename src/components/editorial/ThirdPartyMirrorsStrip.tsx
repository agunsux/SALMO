import Link from 'next/link';
import { ArrowUpRight } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { FOOTBALL_THIRD_PARTY_MIRRORS } from '@/lib/ledger/thirdPartyMirrors';

type Props = {
  copy: EditorialDictionary['thirdPartyMirrors'];
} & ({ variant: 'ledger' } | { variant: 'b2b'; locale: AppLocale });

const linkClass = 'rounded-sm font-semibold text-[#245B45] underline decoration-[#2C9A70] underline-offset-4 hover:decoration-[#D9653D] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#245B45]';

export function ThirdPartyMirrorsStrip(props: Props) {
  const { copy, variant } = props;
  const headingId = `football-mirrors-${variant}`;

  return (
    <section aria-labelledby={headingId} className="bento-card min-w-0 border-l-2 border-l-[#2C9A70] p-4 sm:p-5">
      <h2 id={headingId} className="font-display text-lg font-bold text-[var(--text-primary)]">
        {variant === 'ledger' ? copy.ledgerTitle : copy.b2bTitle}
      </h2>
      <p className="mt-1 text-sm leading-relaxed text-[var(--text-secondary)]">{copy.subtitle}</p>

      <ul className="mt-3 grid grid-cols-1 gap-2 md:grid-cols-2">
        {FOOTBALL_THIRD_PARTY_MIRRORS.map((mirror) => (
          <li key={mirror.id} className="flex min-w-0 flex-col items-start gap-1 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-2.5">
            <h3 className="font-display text-sm font-bold text-[var(--text-primary)]">{mirror.name}</h3>
            <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{copy.roles[mirror.executionRole]}</p>
            <a
              href={mirror.url}
              target="_blank"
              rel="noopener noreferrer"
              className={`mt-auto inline-flex min-h-8 items-center gap-1 text-xs ${linkClass}`}
            >
              {copy.viewProfile}<span className="sr-only"> — {mirror.name}</span>
              <ArrowUpRight aria-hidden="true" className="h-3.5 w-3.5 shrink-0" />
            </a>
          </li>
        ))}
      </ul>

      <p className="mt-3 text-xs leading-relaxed text-[var(--text-secondary)]">{copy.scope}</p>
      {props.variant === 'b2b' && (
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 border-t border-[var(--border-hairline)] pt-3 text-xs">
          <Link href={`/${props.locale}/ledger`} className={linkClass}><span translate="no" className="notranslate">{copy.sha256Ledger}</span></Link>
          <Link href="/api/public/proof" prefetch={false} className={`font-quant ${linkClass}`}>/api/public/proof</Link>
        </div>
      )}
    </section>
  );
}