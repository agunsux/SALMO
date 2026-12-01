'use client';

import { useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { HelpCircle } from 'lucide-react';
import type { AppLocale } from '@/i18n/locales';
import {
  findGlossaryEntry,
  getGlossaryCopy,
  type GlossaryTermId,
} from '@/lib/content/glossary';

/**
 * Lightweight, accessible inline tooltip/popover (hover on desktop, tap on mobile)
 * that explains quantitative abbreviations in 1 plain-English sentence + link to full glossary.
 */
export function TermTooltip({
  termId,
  locale,
  label,
  glossaryLinkLabel = 'Full glossary →',
}: {
  termId: GlossaryTermId;
  locale: AppLocale;
  label?: string;
  glossaryLinkLabel?: string;
}) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLSpanElement | null>(null);
  const entry = findGlossaryEntry(termId);
  const copy = getGlossaryCopy(entry, locale);

  useEffect(() => {
    if (!open) return;
    function handleOutside(e: MouseEvent | TouchEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('touchstart', handleOutside);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('touchstart', handleOutside);
    };
  }, [open]);

  return (
    <span
      ref={rootRef}
      className="relative inline-flex items-center gap-1"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onClick={(e) => e.stopPropagation()}
    >
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        aria-expanded={open}
        aria-label={`Explain ${copy.term}`}
        className="inline-flex items-center gap-1 border-b border-dotted border-[var(--border-strong)] text-inherit transition-colors hover:border-[var(--accent-terracotta)] hover:text-[var(--accent-terracotta)]"
      >
        <span>{label ?? entry.abbr}</span>
        <HelpCircle className="h-3 w-3 opacity-65" />
      </button>

      {open && (
        <span
          role="tooltip"
          className="absolute bottom-full left-1/2 z-50 mb-2 w-64 -translate-x-1/2 rounded-xl border border-[var(--border-strong)] bg-[var(--bg-surface)] p-3.5 text-left font-sans normal-case tracking-normal shadow-xl"
        >
          <span className="block font-display text-xs font-bold text-[var(--text-primary)]">
            {copy.term}
          </span>
          <span className="mt-1 block text-[11px] font-normal leading-relaxed text-[var(--text-secondary)]">
            {copy.shortDefinition}
          </span>
          <Link
            href={`/${locale}/glossary#${entry.id}`}
            onClick={(e) => {
              e.stopPropagation();
              setOpen(false);
            }}
            className="mt-2 inline-block font-quant text-[10px] font-semibold text-[var(--accent-terracotta)] hover:underline"
          >
            {glossaryLinkLabel}
          </Link>
        </span>
      )}
    </span>
  );
}
