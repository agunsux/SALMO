'use client';

import { useState } from 'react';
import { CheckCircle2, Mail, ShieldCheck, Sparkles, X } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import type { SubscriberChannel, SubscriberIntent } from '@/lib/gtm/subscribeValidation';
import { useEditorial } from './EditorialContext';

interface LeadCaptureFormProps {
  locale: AppLocale;
  dict: EditorialDictionary;
  intent?: SubscriberIntent;
  sourcePath: string;
  compact?: boolean;
  ctaLabel?: string;
}

function LeadCaptureForm({
  locale,
  dict,
  intent = 'weekly_digest',
  sourcePath,
  compact = false,
  ctaLabel,
}: LeadCaptureFormProps) {
  const { countryCode } = useEditorial();
  const [email, setEmail] = useState('');
  const [website, setWebsite] = useState(''); // honeypot
  const [channel, setChannel] = useState<SubscriberChannel>('email');
  const [status, setStatus] = useState<'idle' | 'loading' | 'success' | 'error'>('idle');
  const [feedback, setFeedback] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!email.trim() || status === 'loading') return;
    setStatus('loading');
    setFeedback(null);
    try {
      const res = await fetch('/api/subscribe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim(),
          website,
          locale,
          country_code: countryCode,
          channel_preference: channel,
          intent,
          source_path: sourcePath,
        }),
      });
      const data = await res.json();
      if (!res.ok || !data?.ok) {
        setStatus('error');
        setFeedback(data?.error || 'Unable to process subscription.');
        return;
      }
      setStatus('success');
      setFeedback(data.message);
      setEmail('');
    } catch {
      setStatus('error');
      setFeedback('Network error. Please try again.');
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3" noValidate>
      {/* Hidden honeypot anti-bot field */}
      <div className="sr-only" aria-hidden="true">
        <label htmlFor={`website-${intent}-${sourcePath}`}>Website</label>
        <input
          id={`website-${intent}-${sourcePath}`}
          type="text"
          name="website"
          tabIndex={-1}
          autoComplete="off"
          value={website}
          onChange={(e) => setWebsite(e.target.value)}
        />
      </div>

      <div className={`flex flex-col gap-2.5 ${compact ? 'sm:flex-row' : 'sm:flex-row sm:items-center'}`}>
        <div className="relative flex-1">
          <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-tertiary)]" />
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder={dict.leadCapture.emailPlaceholder}
            aria-label={dict.leadCapture.emailPlaceholder}
            className="w-full rounded-full border border-[var(--border-strong)] bg-[var(--bg-canvas)] py-2.5 pl-10 pr-4 font-quant text-xs text-[var(--text-primary)] placeholder:text-[var(--text-tertiary)] focus:border-[var(--accent-terracotta)] focus:outline-none"
          />
        </div>

        <button
          type="submit"
          disabled={status === 'loading'}
          className="inline-flex shrink-0 items-center justify-center rounded-full bg-[var(--accent-terracotta)] px-5 py-2.5 text-xs font-semibold text-white transition-colors hover:bg-[var(--accent-terracotta-hover)] disabled:opacity-60"
        >
          {status === 'loading'
            ? dict.leadCapture.submitting
            : ctaLabel ??
              (intent === 'weekly_digest' ? dict.leadCapture.ctaDigest : dict.leadCapture.ctaEarlyAccess)}
        </button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--text-secondary)]">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-tertiary)]">
            {dict.leadCapture.channelLabel}:
          </span>
          {(
            [
              ['email', dict.leadCapture.channelEmail],
              ['telegram', dict.leadCapture.channelTelegram],
              ['whatsapp', dict.leadCapture.channelWhatsapp],
            ] as Array<[SubscriberChannel, string]>
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              onClick={() => setChannel(id)}
              className={`rounded-full px-2.5 py-0.5 font-quant text-[10px] font-medium transition-colors ${
                channel === id
                  ? 'bg-[var(--accent-terracotta-soft)] text-[var(--accent-terracotta)] ring-1 ring-[var(--accent-terracotta-border)]'
                  : 'bg-[var(--bg-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <span className="font-quant text-[10px] text-[var(--text-tertiary)]">
          {dict.leadCapture.privacyNote}
        </span>
      </div>

      {feedback && (
        <div
          role={status === 'error' ? 'alert' : 'status'}
          className={`flex items-start gap-2 rounded-xl border px-3.5 py-2.5 text-xs ${
            status === 'success'
              ? 'border-[var(--quant-positive-border)] bg-[var(--semantic-edge-soft)] text-[var(--text-primary)]'
              : 'border-[var(--quant-negative-border)] bg-[var(--quant-negative-soft)] text-[var(--quant-negative)]'
          }`}
        >
          {status === 'success' ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--semantic-edge)]" />
          ) : (
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--quant-negative)]" />
          )}
          <span>{feedback}</span>
        </div>
      )}
    </form>
  );
}

export function LeadCaptureCard({
  locale,
  dict,
  sourcePath,
  intent = 'weekly_digest',
  compact = false,
}: {
  locale: AppLocale;
  dict: EditorialDictionary;
  sourcePath: string;
  intent?: SubscriberIntent;
  compact?: boolean;
}) {
  return (
    <section className="bento-card border border-[var(--accent-terracotta-border)] bg-[var(--bg-surface)] p-5 sm:p-6">
      <div className="grid gap-5 lg:grid-cols-12 lg:items-center">
        <div className="space-y-1.5 lg:col-span-6">
          <p className="inline-flex items-center gap-1.5 font-quant text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
            <ShieldCheck className="h-3.5 w-3.5" />
            {dict.leadCapture.eyebrow}
          </p>
          <h3 className="font-display text-lg font-extrabold text-[var(--text-primary)] sm:text-xl">
            {dict.leadCapture.title}
          </h3>
          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
            {dict.leadCapture.subtitle}
          </p>
        </div>

        <div className="lg:col-span-6">
          <LeadCaptureForm
            locale={locale}
            dict={dict}
            intent={intent}
            sourcePath={sourcePath}
            compact={compact}
          />
        </div>
      </div>
    </section>
  );
}

export function PppEarlyAccessModal({
  open,
  onClose,
  locale,
  dict,
  planLabel,
  lockedPriceDisplay,
  countryName,
  pppTier,
  intent = 'pro_early_access',
  sourcePath = '/pricing',
}: {
  open: boolean;
  onClose: () => void;
  locale: AppLocale;
  dict: EditorialDictionary;
  planLabel: string;
  lockedPriceDisplay: string;
  countryName: string;
  pppTier: number;
  intent?: SubscriberIntent;
  sourcePath?: string;
}) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={dict.leadCapture.modalTitle}
    >
      <div
        className="w-full max-w-lg rounded-2xl border border-[var(--border-strong)] bg-[var(--bg-surface)] p-6 shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[var(--border-hairline)] pb-4">
          <div>
            <p className="inline-flex items-center gap-1.5 font-quant text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--accent-terracotta)]">
              <Sparkles className="h-3.5 w-3.5" />
              PPP Tier {pppTier} · {countryName}
            </p>
            <h3 className="font-display mt-1 text-xl font-extrabold text-[var(--text-primary)]">
              {dict.leadCapture.modalTitle}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={dict.leadCapture.modalClose}
            className="rounded-lg border border-[var(--border-hairline)] p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <p className="mt-4 text-xs leading-relaxed text-[var(--text-secondary)]">
          {dict.leadCapture.modalSubtitle}
        </p>

        <div className="mt-4 flex items-center justify-between rounded-xl border border-[var(--accent-terracotta-border)] bg-[var(--accent-terracotta-soft)] px-4 py-3">
          <div>
            <p className="font-quant text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
              {dict.leadCapture.modalPriceLock}
            </p>
            <p className="font-display text-sm font-bold text-[var(--text-primary)]">{planLabel}</p>
          </div>
          <span className="font-quant text-xl font-bold text-[var(--accent-terracotta)]">
            {lockedPriceDisplay}
          </span>
        </div>

        <div className="mt-5">
          <LeadCaptureForm
            locale={locale}
            dict={dict}
            intent={intent}
            sourcePath={sourcePath}
            ctaLabel={dict.leadCapture.ctaEarlyAccess}
          />
        </div>
      </div>
    </div>
  );
}
