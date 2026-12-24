'use client';

import { useState } from 'react';
import { Check, Copy, Lock, ShieldCheck } from 'lucide-react';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';

export function SealBadge({ pick, compact = false }: { pick: LedgerPick; compact?: boolean }) {
  const [status, setStatus] = useState<'idle' | 'verified' | 'failed' | 'copied'>('idle');
  const [message, setMessage] = useState('');

  async function verifyHash() {
    try {
      const digestBuf = await crypto.subtle.digest(
        'SHA-256',
        new TextEncoder().encode(pick.seal_payload)
      );
      const hex = Array.from(new Uint8Array(digestBuf), (b) => b.toString(16).padStart(2, '0')).join('');
      const sealedBeforeKo = Date.parse(pick.sealed_at) < Date.parse(pick.kickoff_utc);
      if (hex === pick.seal_hash && sealedBeforeKo) {
        setStatus('verified');
        setMessage('SHA-256 match verified · Sealed strictly prior to kickoff.');
      } else {
        setStatus('failed');
        setMessage('Hash or timestamp invariant mismatch.');
      }
    } catch {
      setStatus('failed');
      setMessage('WebCrypto unavailable in this browser context.');
    }
  }

  async function copyHash() {
    try {
      await navigator.clipboard.writeText(pick.seal_hash);
      setStatus('copied');
      setMessage('SHA-256 digest copied to clipboard.');
    } catch {
      setMessage('Clipboard write blocked.');
    }
  }

  return (
    <details className="group min-w-0 text-xs">
      <summary
        className={`inline-flex cursor-pointer list-none items-center gap-1.5 rounded border border-[#303339] bg-[#141517] px-2 py-1 text-[11px] text-sky-300 transition-colors hover:border-sky-400/50 hover:text-sky-200 ${
          compact ? '' : 'w-fit'
        }`}
        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
      >
        <Lock className="h-3 w-3 text-sky-400" />
        <span><span translate="no" className="notranslate">SHA-256</span> <span translate="no" className="notranslate">{pick.seal_hash.slice(0, 12)}</span></span>
      </summary>
      <div
        className="mt-2.5 max-w-md rounded-md border border-[#303339] bg-[#141517] p-3 text-[11px] text-[#94A3B8]"
        style={{ fontFamily: 'var(--font-salmo-mono), monospace' }}
      >
        <p className="text-[10px] uppercase tracking-widest text-[#64748B]">Immutable Digest</p>
        <p className="mt-1 break-all text-sky-200"><span translate="no" className="notranslate">{pick.seal_hash}</span></p>
        <p className="mt-2.5 text-[10px] uppercase tracking-widest text-[#64748B]">Canonical Payload</p>
        <p className="mt-1 break-all text-[#CBD5E1]"><span translate="no" className="notranslate">{pick.seal_payload}</span></p>
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={verifyHash}
            className="inline-flex items-center gap-1 rounded border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-1 text-[11px] text-emerald-300 transition-colors hover:bg-emerald-500/20"
          >
            <ShieldCheck className="h-3 w-3" />
            Verify SHA-256
          </button>
          <button
            type="button"
            onClick={copyHash}
            className="inline-flex items-center gap-1 rounded border border-[#303339] bg-[#1C1E21] px-2.5 py-1 text-[11px] text-[#CBD5E1] transition-colors hover:border-[#3B4C66] hover:text-white"
          >
            {status === 'copied' ? <Check className="h-3 w-3 text-emerald-400" /> : <Copy className="h-3 w-3" />}
            Copy Hash
          </button>
        </div>
        {message && (
          <p
            aria-live="polite"
            className={`mt-2 text-[11px] ${
              status === 'verified' || status === 'copied'
                ? 'text-emerald-400'
                : status === 'failed'
                ? 'text-rose-400'
                : 'text-[#94A3B8]'
            }`}
          >
            {message}
          </p>
        )}
      </div>
    </details>
  );
}
