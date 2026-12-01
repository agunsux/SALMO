'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import { BookOpen, Calculator, Search } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import {
  getGlossaryCopy,
  GLOSSARY_CATEGORIES,
  GLOSSARY_ENTRIES,
  type GlossaryCategory,
} from '@/lib/content/glossary';

export function GlossaryClient({
  locale,
  dict,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
}) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState<'ALL' | GlossaryCategory>('ALL');

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return GLOSSARY_ENTRIES.filter((entry) => {
      if (category !== 'ALL' && entry.category !== category) return false;
      if (!q) return true;
      const copy = getGlossaryCopy(entry, locale);
      return (
        entry.abbr.toLowerCase().includes(q) ||
        copy.term.toLowerCase().includes(q) ||
        copy.shortDefinition.toLowerCase().includes(q) ||
        copy.plainExample.toLowerCase().includes(q)
      );
    });
  }, [query, category, locale]);

  return (
    <div className="space-y-6">
      {/* Search + Category Filter Bar */}
      <div className="bento-card flex flex-col gap-4 p-4 sm:p-5">
        <div className="relative">
          <Search className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-tertiary)]" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={dict.glossaryPage.searchPlaceholder}
            aria-label={dict.glossaryPage.searchPlaceholder}
            className="w-full rounded-full border border-[var(--border-strong)] bg-[var(--bg-canvas)] py-2.5 pl-11 pr-4 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:border-[var(--accent-terracotta)] focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setCategory('ALL')}
            className={`min-h-[36px] rounded-full px-3.5 py-1.5 font-quant text-xs font-medium transition-colors ${
              category === 'ALL'
                ? 'bg-[var(--accent-terracotta)] text-white'
                : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
            }`}
          >
            {dict.glossaryPage.allCategories} ({GLOSSARY_ENTRIES.length})
          </button>
          {GLOSSARY_CATEGORIES.map((cat) => (
            <button
              key={cat.id}
              type="button"
              onClick={() => setCategory(cat.id)}
              className={`min-h-[36px] rounded-full px-3.5 py-1.5 font-quant text-xs font-medium transition-colors ${
                category === cat.id
                  ? 'bg-[var(--text-primary)] text-[var(--bg-surface)]'
                  : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              {locale === 'id' ? cat.labelId : cat.labelEn}
            </button>
          ))}
        </div>
      </div>

      {/* Glossary Cards Grid */}
      {filtered.length === 0 ? (
        <div className="bento-card p-10 text-center text-sm text-[var(--text-secondary)]">
          {dict.glossaryPage.emptySearch}
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {filtered.map((entry) => {
            const copy = getGlossaryCopy(entry, locale);
            return (
              <article
                key={entry.id}
                id={entry.id}
                className="bento-card scroll-mt-24 flex flex-col justify-between p-6"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-md bg-[var(--accent-terracotta-soft)] px-2.5 py-0.5 font-quant text-xs font-bold text-[var(--accent-terracotta)]">
                      {entry.abbr}
                    </span>
                    <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
                      {entry.category}
                    </span>
                  </div>
                  <h2 className="font-display mt-3 text-lg font-bold text-[var(--text-primary)]">
                    {copy.term}
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                    {copy.shortDefinition}
                  </p>
                </div>

                <div className="mt-4 rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)]/70 p-3.5">
                  <p className="font-quant text-[10px] font-semibold uppercase tracking-wider text-[var(--text-tertiary)]">
                    {dict.glossaryPage.exampleLabel}
                  </p>
                  <p className="mt-1 text-xs leading-relaxed text-[var(--text-primary)]">
                    {copy.plainExample}
                  </p>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Calm Next Steps */}
      <div className="bento-subtle flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex flex-wrap items-center gap-3">
          <Link
            href={`/${locale}/blog/understanding-the-4-football-markets`}
            className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[var(--accent-terracotta-hover)]"
          >
            <BookOpen className="h-3.5 w-3.5" />
            {dict.homeAiry.readBlogCta}
          </Link>
          <Link
            href={`/${locale}/tools`}
            className="inline-flex items-center gap-2 rounded-full border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-5 py-2.5 text-xs font-semibold text-[var(--text-primary)] hover:border-[var(--accent-terracotta)]"
          >
            <Calculator className="h-3.5 w-3.5 text-[var(--accent-terracotta)]" />
            {dict.guides.tryToolsCta}
          </Link>
        </div>
        <span className="font-quant text-[10px] text-[var(--text-tertiary)]">
          18+ · Independent Analytics Only
        </span>
      </div>
    </div>
  );
}
