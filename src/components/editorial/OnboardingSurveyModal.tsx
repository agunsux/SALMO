'use client';

import { formatMarketLabel } from '@/lib/markets/marketLabels';
import { useEffect, useRef, useState } from 'react';
import { ArrowLeft, CheckCircle2, Sparkles } from 'lucide-react';
import type { AppLocale } from '@/i18n/locales';
import { getWtpOptionsForTier, type PppTier, type WtpOption } from '@/lib/pppTier';
import {
  DISCOVERY_SOURCE_OPTIONS,
  EXPERIENCE_LEVEL_OPTIONS,
  FAVORITE_MARKET_OPTIONS,
  getOnboardingCopy,
  PRIMARY_GOAL_OPTIONS,
  type SurveyOption,
} from '@/lib/onboarding/onboardingConfig';

interface OnboardingStatusPayload {
  ok: boolean;
  needsOnboarding?: boolean;
  pppTier?: PppTier;
  wtpOptions?: WtpOption[];
}

const TOTAL_STEPS = 5;

export function OnboardingSurveyModal({
  locale,
  member,
  isAdmin = false,
}: {
  locale: AppLocale;
  member: boolean;
  isAdmin?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [step, setStep] = useState(1);
  const [pppTier, setPppTier] = useState<PppTier>(4);
  const [wtpOptions, setWtpOptions] = useState<WtpOption[]>(() => getWtpOptionsForTier(4));
  const [answers, setAnswers] = useState({
    discovery_source: '',
    favorite_market: '',
    experience_level: '',
    primary_goal: '',
    willingness_to_pay: '',
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const checkedRef = useRef(false);

  const isId = locale === 'id';
  const copy = getOnboardingCopy(locale);

  useEffect(() => {
    if (!member || isAdmin) {
      checkedRef.current = false;
      setOpen(false);
      return;
    }
    if (checkedRef.current) return;
    checkedRef.current = true;

    let cancelled = false;
    fetch('/api/onboarding', {
      method: 'GET',
      cache: 'no-store',
      credentials: 'same-origin',
    })
      .then((res) => (res.ok ? res.json() : null))
      .then((json: OnboardingStatusPayload | null) => {
        if (cancelled || !json?.ok || !json.needsOnboarding) return;
        const tier: PppTier =
          json.pppTier === 1 || json.pppTier === 2 || json.pppTier === 3 || json.pppTier === 4
            ? json.pppTier
            : 4;
        setPppTier(tier);
        setWtpOptions(
          Array.isArray(json.wtpOptions) && json.wtpOptions.length > 0
            ? json.wtpOptions
            : getWtpOptionsForTier(tier)
        );
        setOpen(true);
      })
      .catch(() => {
        // Non-blocking: never interrupt member experience if onboarding probe fails
      });

    return () => {
      cancelled = true;
    };
  }, [member, isAdmin]);

  if (!member || isAdmin || !open) return null;

  async function handleSkip() {
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch('/api/onboarding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({ action: 'skip' }),
      });
      if (!res.ok) {
        setError(copy.errorGeneric);
        setSubmitting(false);
        return;
      }
      setOpen(false);
    } catch {
      setError(copy.errorGeneric);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmitAll(finalWtpValue: string) {
    if (submitting) return;
    const payload = {
      action: 'submit',
      discovery_source: answers.discovery_source,
      favorite_market: answers.favorite_market,
      experience_level: answers.experience_level,
      primary_goal: answers.primary_goal,
      willingness_to_pay: finalWtpValue,
    };
    setAnswers((prev) => ({ ...prev, willingness_to_pay: finalWtpValue }));
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch('/api/onboarding', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify(payload),
      });
      const json = await res.json().catch(() => null);
      if (!res.ok || !json?.ok) {
        setError(copy.errorGeneric);
        setSubmitting(false);
        return;
      }
      setOpen(false);
    } catch {
      setError(copy.errorGeneric);
    } finally {
      setSubmitting(false);
    }
  }

  function handleSelectStepOption(
    field: 'discovery_source' | 'favorite_market' | 'experience_level' | 'primary_goal',
    value: string
  ) {
    if (submitting) return;
    setError(null);
    setAnswers((prev) => ({ ...prev, [field]: value }));
    setStep((s) => Math.min(TOTAL_STEPS, s + 1));
  }

  function renderPillList(
    field: 'discovery_source' | 'favorite_market' | 'experience_level' | 'primary_goal',
    options: ReadonlyArray<SurveyOption>
  ) {
    const selected = answers[field];
    return (
      <div className="mt-5 flex flex-wrap gap-2.5">
        {options.map((opt) => {
          const isSelected = selected === opt.value;
          const fallback = isId ? opt.labelId : opt.labelEn;
          const label = field === 'favorite_market' && opt.value !== 'Stats & Ledger only'
            ? formatMarketLabel(opt.value, locale)
            : fallback;
          return (
            <button
              key={opt.value}
              type="button"
              disabled={submitting}
              onClick={() => handleSelectStepOption(field, opt.value)}
              className={`inline-flex min-h-[44px] max-w-full items-center gap-2 rounded-full border px-4 py-2 text-left text-xs font-semibold transition-all disabled:opacity-50 sm:text-sm ${
                isSelected
                  ? 'border-[var(--accent-terracotta)] bg-[var(--accent-terracotta)] text-white shadow-sm'
                  : 'border-[var(--border-strong)] bg-[var(--bg-canvas)] text-[var(--text-primary)] hover:border-[var(--accent-terracotta)] hover:bg-[var(--accent-terracotta-soft)] hover:text-[var(--accent-terracotta)]'
              }`}
            >
              <span>{label}</span>
              {isSelected && <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />}
            </button>
          );
        })}
      </div>
    );
  }

  const progressPct = Math.round((step / TOTAL_STEPS) * 100);
  const currentQuestion =
    step === 1
      ? copy.questions.discovery_source
      : step === 2
        ? copy.questions.favorite_market
        : step === 3
          ? copy.questions.experience_level
          : step === 4
            ? copy.questions.primary_goal
            : copy.questions.willingness_to_pay;

  return (
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center bg-black/65 px-4 py-6 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="salmo-onboarding-title"
      data-testid="salmo-onboarding-modal"
    >
      <div className="bento-card relative w-full max-w-lg border-t-2 border-t-[var(--accent-terracotta)] bg-[var(--bg-surface)] p-6 shadow-2xl sm:p-7">
        {/* Top Meta + Progress */}
        <div className="flex items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 font-quant text-[11px] font-semibold uppercase tracking-[0.16em] text-[var(--accent-terracotta)]">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            {copy.badge}
          </span>
          <span className="rounded-full border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-2.5 py-0.5 font-quant text-[10px] font-medium text-[var(--text-secondary)]">
            {copy.eta}
          </span>
        </div>

        <div className="mt-4">
          <div className="flex items-center justify-between font-quant text-[11px] text-[var(--text-tertiary)]">
            <span>{copy.stepOf(step, TOTAL_STEPS)}</span>
            <span>{progressPct}%</span>
          </div>
          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-[var(--bg-subtle)]">
            <div
              className="h-full rounded-full bg-[var(--accent-terracotta)] transition-all duration-300"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>

        {/* Question Title */}
        <h2
          id="salmo-onboarding-title"
          className="font-display mt-5 text-xl font-bold leading-snug text-[var(--text-primary)] sm:text-2xl"
        >
          {currentQuestion}
        </h2>

        {/* Step Body */}
        {step === 1 && renderPillList('discovery_source', DISCOVERY_SOURCE_OPTIONS)}
        {step === 2 && renderPillList('favorite_market', FAVORITE_MARKET_OPTIONS)}
        {step === 3 && renderPillList('experience_level', EXPERIENCE_LEVEL_OPTIONS)}
        {step === 4 && renderPillList('primary_goal', PRIMARY_GOAL_OPTIONS)}
        {step === 5 && (
          <div className="mt-3">
            <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
              {copy.researchNote}
            </p>
            <p className="mt-2 font-quant text-[11px] text-[var(--text-tertiary)]">
              {copy.clickToFinish} · PPP Tier {pppTier}
            </p>
            <div className="mt-4 flex flex-wrap gap-2.5">
              {wtpOptions.map((opt) => {
                const isSelected = answers.willingness_to_pay === opt.value;
                return (
                  <button
                    key={opt.value}
                    type="button"
                    disabled={submitting}
                    onClick={() => handleSubmitAll(opt.value)}
                    className={`inline-flex min-h-[44px] max-w-full items-center gap-2 rounded-full border px-4 py-2 text-left text-xs font-semibold transition-all disabled:opacity-50 sm:text-sm ${
                      isSelected
                        ? 'border-[var(--accent-terracotta)] bg-[var(--accent-terracotta)] text-white shadow-sm'
                        : 'border-[var(--border-strong)] bg-[var(--bg-canvas)] text-[var(--text-primary)] hover:border-[var(--accent-terracotta)] hover:bg-[var(--accent-terracotta-soft)] hover:text-[var(--accent-terracotta)]'
                    }`}
                  >
                    <span>{isId ? opt.labelId : opt.label}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {error && (
          <p className="mt-4 rounded-xl border border-[var(--quant-negative-border)] bg-[var(--quant-negative-soft)] px-3.5 py-2.5 text-xs text-[var(--quant-negative)]">
            {error}
          </p>
        )}

        {/* Footer Actions */}
        <div className="mt-6 flex items-center justify-between border-t border-[var(--border-hairline)] pt-4">
          <div>
            {step > 1 && (
              <button
                type="button"
                disabled={submitting}
                onClick={() => {
                  setError(null);
                  setStep((s) => Math.max(1, s - 1));
                }}
                className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-subtle)] hover:text-[var(--text-primary)] disabled:opacity-50"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                {copy.back}
              </button>
            )}
          </div>

          <button
            type="button"
            disabled={submitting}
            onClick={handleSkip}
            className="rounded-full px-3 py-1.5 text-xs font-medium text-[var(--text-tertiary)] underline-offset-4 transition-colors hover:text-[var(--text-primary)] hover:underline disabled:opacity-50"
          >
            {submitting ? copy.saving : copy.skip}
          </button>
        </div>
      </div>
    </div>
  );
}
