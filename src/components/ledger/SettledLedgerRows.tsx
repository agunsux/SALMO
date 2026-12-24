'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Lock } from 'lucide-react';
import type { AppLocale, EditorialDictionary } from '@/i18n/locales';
import { pilotTrackRecordLabel } from '@/i18n/pilotTrackRecord';
import { isPocketPilotWatchlist } from '@/lib/archive/edgePolicyConfig';
import { formatSettledMatchDate } from '@/lib/ledger/formatKickoffWib';
import type { LedgerPick } from '@/lib/ledger/ledgerQueries';
import { buildMatchSlug } from '@/lib/ledger/matchSlug';
import { getLeagueName } from '@/lib/leagues/leagueCatalog';
import { formatMarketSelection } from '@/lib/markets/marketLabels';
import { formatOdds, type OddsFormat } from '@/lib/odds/formatOdds';
import { PickSealDrawerContent } from '../editorial/PickSealDrawer';
import { TermTooltip } from '../editorial/TermTooltip';
import { signedNumber } from './ForwardLayout';

const muted = 'text-[var(--text-secondary)]';
const ink = 'text-[var(--text-primary)]';

function MatchMeta({ pick, mobile = false, children }: { pick: LedgerPick; mobile?: boolean; children?: React.ReactNode }) {
  const league = getLeagueName(pick.league_code);
  const date = formatSettledMatchDate(pick.kickoff_utc, pick.match_date);
  return (
    <p translate="no" className={`notranslate min-w-0 text-xs leading-relaxed [overflow-wrap:anywhere] ${muted}`}>
      <span className="rounded border border-[var(--border-hairline)] px-1 font-quant font-semibold text-[var(--accent-terracotta)]">
        {pick.league_code}
      </span>
      {league !== pick.league_code && <>{' · '}{league}</>}
      {date && <>{mobile ? <br /> : ' · '}<time dateTime={date.dateTime} title={date.title} className="whitespace-nowrap">{date.label}</time></>}
      {children}
    </p>
  );
}

function Outcome({ status }: { status: string }) {
  const color = status === 'WIN' || status === 'HALF_WIN' ? 'text-[var(--quant-positive)]'
    : status === 'LOSS' || status === 'HALF_LOSS' ? 'text-[var(--quant-negative)]' : muted;
  return <span className={`inline-block rounded border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-1.5 py-0.5 font-quant text-[10px] font-semibold [overflow-wrap:anywhere] ${color}`}>{status}</span>;
}

export function SettledLedgerRows({ rows, locale, dict, oddsFormat = 'decimal' }: {
  rows: LedgerPick[];
  locale: AppLocale;
  dict: EditorialDictionary;
  oddsFormat?: OddsFormat;
}) {
  const [activePick, setActivePick] = useState<LedgerPick | null>(null);
  const match = (p: LedgerPick) => (
    <Link translate="no" href={`/${locale}/match/${buildMatchSlug(p)}`} className={`notranslate font-bold [overflow-wrap:anywhere] hover:underline ${ink}`}>
      {p.home_team} vs {p.away_team}
    </Link>
  );
  const score = (p: LedgerPick, compact = false) => {
    if (!p.final_score) return null;
    const label = `${dict.ledger.finalScore}: ${p.home_team} ${p.final_score} ${p.away_team}`;
    return <span translate="no" title={label} aria-label={label} className="notranslate ml-1 inline-block shrink-0 whitespace-nowrap rounded border border-[var(--border-hairline)] px-2 py-0.5 font-mono text-xs font-semibold tabular-nums text-[var(--text-secondary)]">{compact ? '' : 'FT '}{p.final_score}</span>;
  };
  const market = (p: LedgerPick) => formatMarketSelection(p.market, locale, p.selection, p.line);
  const odds = (p: LedgerPick) => `${formatOdds(p.best_odds, oddsFormat)} (${p.best_bookmaker})`;
  const pilot = (p: LedgerPick) => isPocketPilotWatchlist(p.league_code, p.market) && (
    <span className="mt-1 inline-block rounded-full border border-[var(--accent-terracotta-border)] px-1.5 text-[9px] font-semibold text-[var(--accent-terracotta)]">
      {pilotTrackRecordLabel(locale)}
    </span>
  );
  const clv = (p: LedgerPick) => {
    const primary = p.clv_pct != null;
    const evidence = p.clv_evidence?.benchmark_source === 'betfair_exchange_close' ? p.clv_evidence : null;
    const value = primary ? p.clv_pct : evidence?.clv_pct;
    if (value == null) return '\u2014';
    return <span translate="no" className="notranslate" title={primary ? dict.ledger.pinTitle : dict.ledger.bfeTitle}>{signedNumber(value, 2, '%')} <strong>{primary ? 'PIN' : 'BFE'}</strong></span>;
  };
  const seal = (p: LedgerPick) => (
    <button type="button" onClick={() => setActivePick(p)} aria-haspopup="dialog"
      aria-label={`SHA-256 Seal: ${p.home_team} vs ${p.away_team}`}
      className={`inline-flex min-h-9 max-w-full items-center gap-1 rounded border border-[var(--border-hairline)] px-1.5 font-quant text-[10px] hover:border-[var(--accent-terracotta)] ${ink}`}>
      <Lock aria-hidden="true" className="h-3 w-3 shrink-0 text-[var(--accent-terracotta)]" />
      <span translate="no" className="notranslate break-all">{p.seal_hash.slice(0, 10)}</span>
    </button>
  );

  if (!rows.length) return <p className={`mt-4 text-xs ${muted}`}>—</p>;

  return (
    <div className="mt-4 min-w-0" data-settled-ledger>
      <div className="hidden md:block">
        <table className="w-full table-fixed text-left text-xs" aria-label="Verified settled ledger">
          <thead className={`border-b border-[var(--border-hairline)] font-quant text-[10px] uppercase ${muted}`}>
            <tr>
              <th scope="col" className="w-[29%] py-2.5 pr-2">Match</th>
              <th scope="col" className="w-[19%] py-2.5 pr-2">Market</th>
              <th scope="col" className="w-[18%] py-2.5 pr-2">Sealed Odds Status</th>
              <th scope="col" className="w-[12%] py-2.5 text-right"><TermTooltip termId="unit-staking" locale={locale} label="PnL (1U)" glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink} /></th>
              <th scope="col" className="w-[9%] py-2.5 text-right"><TermTooltip termId="clv" locale={locale} label="CLV %" glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink} /></th>
              <th scope="col" className="w-[13%] py-2.5 text-right"><TermTooltip termId="sha256-seal" locale={locale} label="SHA-256 Seal" glossaryLinkLabel={dict.glossaryPage.fullGlossaryLink} /></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-hairline)]">
            {rows.map((p) => (
              <tr key={p.pick_id} className="align-top">
                <td className="py-3 pr-2"><p className="mb-0.5">{match(p)}</p><MatchMeta pick={p}>{score(p)}</MatchMeta></td>
                <td className={`py-3 pr-2 font-quant [overflow-wrap:anywhere] ${muted}`}>{market(p)}{pilot(p)}</td>
                <td className={`py-3 pr-2 font-quant [overflow-wrap:anywhere] ${ink}`}><p translate="no" className="notranslate mb-1 font-semibold">{odds(p)}</p><Outcome status={p.settlement_status} /></td>
                <td translate="no" className={`notranslate py-3 text-right font-quant font-semibold [overflow-wrap:anywhere] ${ink}`}>{signedNumber(p.pnl_units, 2, ' U')}</td>
                <td title={p.clv_pct == null && !p.clv_evidence ? dict.ledger.pendingClose : undefined} className={`py-3 text-right font-quant [overflow-wrap:anywhere] ${muted}`}>{clv(p)}</td>
                <td className="py-2 text-right">{seal(p)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ul className="space-y-2.5 pb-24 md:hidden" aria-label="Verified settled ledger">
        {rows.map((p) => (
          <li key={p.pick_id} className="min-w-0 rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-3">
            <header className="grid grid-cols-[minmax(0,1fr)_minmax(0,6rem)] items-start gap-2">
              <MatchMeta pick={p} mobile />
              <div className="min-w-0 text-right">
                <Outcome status={p.settlement_status} />
                <p translate="no" className={`notranslate mt-1 font-quant text-[11px] [overflow-wrap:anywhere] ${ink}`}><span className={muted}>PnL (1U) </span>{signedNumber(p.pnl_units, 2, ' U')}</p>
              </div>
            </header>
            <h4 className="mt-2 flex items-start justify-between gap-2 text-sm">{match(p)}{score(p, true)}</h4>
            <p translate="no" className={`notranslate mt-1 font-quant text-xs [overflow-wrap:anywhere] ${muted}`}>{market(p)} · {odds(p)}</p>
            {pilot(p)}
            <footer className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] pt-2">
              <p title={p.clv_pct == null && !p.clv_evidence ? dict.ledger.pendingClose : undefined} className={`font-quant text-[11px] ${muted}`}>CLV % {clv(p)}</p>
              {seal(p)}
            </footer>
          </li>
        ))}
      </ul>
      {activePick && <PickSealDrawerContent key={activePick.pick_id} pick={activePick} dict={dict} locale={locale} oddsFormat={oddsFormat} onClose={() => setActivePick(null)} />}
    </div>
  );
}