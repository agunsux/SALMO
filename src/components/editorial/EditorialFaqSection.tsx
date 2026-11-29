'use client';

import { useState } from 'react';
import { ChevronDown } from 'lucide-react';
import type { EditorialDictionary } from '@/i18n/locales';

export function EditorialFaqSection({ dict }: { dict: EditorialDictionary }) {
  const items = [
    { q: dict.faq.q1, a: dict.faq.a1 },
    { q: dict.faq.q2, a: dict.faq.a2 },
    { q: dict.faq.q3, a: dict.faq.a3 },
    { q: dict.faq.q4, a: dict.faq.a4 },
  ];
  const [openIdx, setOpenIdx] = useState<number | null>(0);

  return (
    <section className="space-y-6">
      <div>
        <p className="font-quant text-[11px] font-semibold uppercase tracking-[0.22em] text-[var(--accent-terracotta)]">
          {dict.faq.eyebrow}
        </p>
        <h2 className="font-display mt-2 text-2xl font-extrabold text-[var(--text-primary)] sm:text-3xl">
          {dict.faq.title}
        </h2>
      </div>

      <div className="divide-y divide-[var(--border-hairline)] overflow-hidden rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)]">
        {items.map((item, idx) => {
          const isOpen = openIdx === idx;
          return (
            <div key={item.q}>
              <button
                type="button"
                aria-expanded={isOpen}
                onClick={() => setOpenIdx(isOpen ? null : idx)}
                className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left transition-colors hover:bg-[var(--bg-subtle)]/55 sm:px-6 sm:py-5"
              >
                <span className="font-display text-base font-bold text-[var(--text-primary)]">
                  {item.q}
                </span>
                <ChevronDown
                  className={`h-4 w-4 shrink-0 text-[var(--accent-terracotta)] transition-transform duration-200 ${
                    isOpen ? 'rotate-180' : ''
                  }`}
                />
              </button>
              {isOpen && (
                <div className="px-5 pb-5 text-sm leading-relaxed text-[var(--text-secondary)] sm:px-6">
                  {item.a}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
