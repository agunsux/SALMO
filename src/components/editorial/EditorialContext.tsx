'use client';

import React, { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { defaultOddsFormatForLocale, type OddsFormat } from '@/lib/odds/formatOdds';
import { getPppPricing, type CountryPricingProfile } from '@/lib/pricing/pppEngine';
import type { AppLocale } from '@/i18n/locales';

type EditorialTheme = 'light' | 'dark';

interface EditorialContextValue {
  locale: AppLocale;
  theme: EditorialTheme;
  toggleTheme: () => void;
  oddsFormat: OddsFormat;
  setOddsFormat: (fmt: OddsFormat) => void;
  countryCode: string;
  setCountryCode: (cc: string) => void;
  pricing: CountryPricingProfile;
}

const EditorialContext = createContext<EditorialContextValue | null>(null);

export function EditorialProvider({
  locale,
  initialCountryCode,
  children,
}: {
  locale: AppLocale;
  initialCountryCode: string;
  children: React.ReactNode;
}) {
  const [theme, setTheme] = useState<EditorialTheme>('dark');
  const [oddsFormat, setOddsFormatState] = useState<OddsFormat>(() => defaultOddsFormatForLocale(locale));
  const [countryCode, setCountryCodeState] = useState<string>(initialCountryCode);

  const applyDocumentTheme = (mode: EditorialTheme) => {
    const root = document.documentElement;
    root.setAttribute('data-salmo-theme', mode);
    root.setAttribute('data-theme', mode);
    root.classList.toggle('light', mode === 'light');
    root.classList.toggle('dark', mode === 'dark');
  };

  useEffect(() => {
    try {
      const savedTheme = localStorage.getItem('salmo_editorial_theme');
      const resolved: EditorialTheme = savedTheme === 'light' ? 'light' : 'dark';
      setTheme(resolved);
      applyDocumentTheme(resolved);

      const savedOdds = localStorage.getItem('salmo_odds_format') as OddsFormat | null;
      if (savedOdds && ['decimal', 'hk', 'indo', 'malay', 'american'].includes(savedOdds)) {
        setOddsFormatState(savedOdds);
      }

      const savedCountry = localStorage.getItem('salmo_ppp_country');
      if (savedCountry && /^[A-Z]{2}$/.test(savedCountry)) {
        setCountryCodeState(savedCountry);
      }
      document.cookie = `salmo_locale=${locale}; path=/; max-age=31536000; SameSite=Lax`;
    } catch {
      // Ignore storage failures in private browsers
    }
  }, [locale]);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next: EditorialTheme = prev === 'light' ? 'dark' : 'light';
      applyDocumentTheme(next);
      try {
        localStorage.setItem('salmo_editorial_theme', next);
        localStorage.setItem('salmo_theme', next);
      } catch {
        // Ignore
      }
      return next;
    });
  };

  const setOddsFormat = (fmt: OddsFormat) => {
    setOddsFormatState(fmt);
    try {
      localStorage.setItem('salmo_odds_format', fmt);
    } catch {
      // Ignore
    }
  };

  const setCountryCode = (cc: string) => {
    const clean = cc.trim().toUpperCase();
    setCountryCodeState(clean);
    try {
      localStorage.setItem('salmo_ppp_country', clean);
    } catch {
      // Ignore
    }
  };

  const pricing = useMemo(() => getPppPricing(countryCode), [countryCode]);

  const value = useMemo(
    () => ({
      locale,
      theme,
      toggleTheme,
      oddsFormat,
      setOddsFormat,
      countryCode,
      setCountryCode,
      pricing,
    }),
    [locale, theme, oddsFormat, countryCode, pricing]
  );

  return <EditorialContext.Provider value={value}>{children}</EditorialContext.Provider>;
}

export function useEditorial(): EditorialContextValue {
  const ctx = useContext(EditorialContext);
  if (!ctx) throw new Error('useEditorial must be used within EditorialProvider');
  return ctx;
}
