'use client';

import { useState } from 'react';
import { Check, Copy, Lock, ShieldCheck, ShieldAlert } from 'lucide-react';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';

export function SealBadge({ pick }: { pick: LedgerPick }) {
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<'idle' | 'ok' | 'fail'>('idle');
  const [message, setMessage] = useState('');
  const [copied, setCopied] = useState(false);

  async function verifyInBrowser() {
    try {
      const encoded = new TextEncoder().encode(pick.seal_payload);
      const digestBuf = await crypto.subtle.digest('SHA-256', encoded);
      const hex = Array.from(new Uint8Array(digestBuf), (b) => b.toString(16).padStart(2, '0')).join('');
      const sealedBeforeKickoff = Date.parse(pick.sealed_at) < Date.parse(pick.kickoff_utc);
      if (hex === pick.seal_hash && sealedBeforeKickoff) {
        setStatus('ok');
        setMessage('SHA-256 matches canonical payload & sealed strictly before kickoff.');
      } else {
        setStatus('fail');
        setMessage('Cryptographic mismatch or invalid seal timestamp.');
      }
    } catch {
      setStatus('fail');
      setMessage('WebCrypto verification requires a secure browser context (HTTPS/localhost).');
    }
  }

  async function copyHash() {
    try {
      await navigator.clipboard.writeText(pick.seal_hash);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setMessage('Clipboard permission denied.');
    }
  }

  return (
    <div className="relative inline-block text-left">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center gap-1.5 rounded-md border border-sky-500/25 bg-sky-500/10 px-2.5 py-1 text-[11px] text-sky-300 transition-colors hover:border-sky-400/50 hover:bg-sky-500/15"
        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
      >
        <Lock className="h-3 w-3 shrink-0" />
        <span>sha256:{pick.seal_hash.slice(0, 10)}</span>
      </button>

      {open && (
        <div
          className="mt-2 w-full max-w-md rounded-lg border border-[#243244] bg-[#090D13] p-3.5 text-xs text-[#CBD5E1] shadow-2xl"
          style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
        >
          <div className="mb-2 flex items-center justify-between border-b border-[#1A2330] pb-2">
            <span className="text-[10px] uppercase tracking-widest text-sky-400">
              Immutable Pre-Kickoff Seal
            </span>
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="text-[11px] text-[#64748B] hover:text-white"
            >
              Close
            </button>
          </div>

          <p className="text-[10px] uppercase text-[#64748B]">SHA-256 Digest</p>
          <p className="mt-0.5 break-all rounded bg-[#0E1520] p-2 text-[11px] text-sky-200">{pick.seal_hash}</p>

          <p className="mt-2.5 text-[10px] uppercase text-[#64748B]">Canonical Sealed Payload</p>
          <p className="mt-0.5 break-all rounded bg-[#0E1520] p-2 text-[10px] leading-relaxed text-[#94A3B8]">
            {pick.seal_payload}
          </p>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={verifyInBrowser}
              className="inline-flex items-center gap-1.5 rounded-md border border-emerald-500/35 bg-emerald-500/15 px-2.5 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/25"
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Verify SHA-256
            </button>
            <button
              type="button"
              onClick={copyHash}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#243244] bg-[#111824] px-2.5 py-1 text-[11px] text-[#CBD5E1] hover:border-[#3A4D66]"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy Hash'}
            </button>
          </div>

          {message && (
            <div
              className={`mt-2.5 flex items-start gap-1.5 rounded-md p-2 text-[11px] ${
                status === 'ok'
                  ? 'border border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
                  : 'border border-rose-500/30 bg-rose-500/10 text-rose-300'
              }`}
              aria-live="polite"
            >
              {status === 'ok' ? (
                <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              ) : (
                <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              )}
              <span>{message}</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
