import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft, Clock3, ShieldCheck } from 'lucide-react';
import { BookieOddsChecker } from '@/components/editorial/BookieOddsChecker';
import { JsonLd } from '@/components/seo/JsonLd';
import { getDictionary, normalizeLocale } from '@/i18n/locales';
import { getFairPriceFixtureBySlug } from '@/lib/ledger/fairPriceQueries';
import { marketSpreadTier } from '@/lib/markets/fairPrice';
import { formatMarketSelection } from '@/lib/markets/marketLabels';
import { buildLocalizedMetadata } from '@/lib/seo/metadata';

const LEAGUES: Record<string, string> = { E0: 'Premier League', E1: 'Championship', E2: 'League One', E3: 'League Two', I1: 'Serie A', I2: 'Serie B', D1: 'Bundesliga', T1: 'Süper Lig' };

export async function generateMetadata({ params }: { params: Promise<{ locale: string; slug: string }> }): Promise<Metadata> {
  const { locale: raw, slug } = await params;
  const locale = normalizeLocale(raw);
  const fixture = await getFairPriceFixtureBySlug(slug);
  if (!fixture) return { title: `Match unavailable — SALMO`, robots: { index: false, follow: false } };
  return buildLocalizedMetadata({ locale, pathSuffix: `/fixtures/${fixture.slug}`, title: `${fixture.home_team} vs ${fixture.away_team} | ${getDictionary(locale).phase11.fairOdds}`, description: getDictionary(locale).phase11.radarDescription });
}

export default async function FairPriceFixturePage({ params }: { params: Promise<{ locale: string; slug: string }> }) {
  const { locale: raw, slug } = await params;
  const locale = normalizeLocale(raw);
  const fixture = await getFairPriceFixtureBySlug(slug);
  if (!fixture) notFound();
  const t = getDictionary(locale).phase11;
  const date = new Date(fixture.kickoff_utc);
  const archivedModel = fixture.markets.some(row => row.model_prob_source === 'archive_dc_elo' && row.model_prob != null);
  const activePick = fixture.markets.find(row => row.status === 'SIGNAL_ACTIVE' && row.linked_pick_id)?.linked_pick_id;
  const eventJson = { '@context': 'https://schema.org', '@type': 'SportsEvent', name: `${fixture.home_team} vs ${fixture.away_team}`, description: `SALMO-derived fair-price analysis for ${fixture.home_team} vs ${fixture.away_team} (${LEAGUES[fixture.league_code] ?? fixture.league_code}).`, startDate: fixture.kickoff_utc, eventStatus: 'https://schema.org/EventScheduled', sport: 'Soccer', url: `https://salmo.dev/${locale}/fixtures/${fixture.slug}`, homeTeam: { '@type': 'SportsTeam', name: fixture.home_team }, awayTeam: { '@type': 'SportsTeam', name: fixture.away_team }, organizer: { '@type': 'SportsOrganization', name: LEAGUES[fixture.league_code] ?? fixture.league_code } };
  return <article className="mx-auto max-w-4xl space-y-6">
    <JsonLd data={eventJson}/>
    <Link href={`/${locale}/radar`} className="inline-flex items-center gap-2 font-quant text-xs text-[var(--text-secondary)] hover:text-[var(--accent-terracotta)]"><ArrowLeft className="h-3.5 w-3.5"/>{t.radarTitle}</Link>
    <header className="rounded-[2rem] border border-[var(--border-hairline)] bg-[radial-gradient(ellipse_at_92%_12%,rgba(191,102,72,.14),transparent_43%),var(--bg-surface)] p-5 sm:p-9"><p className="font-quant text-[10px] font-semibold uppercase tracking-[.18em] text-[var(--accent-terracotta)]"><span translate="no" className="notranslate">{LEAGUES[fixture.league_code] ?? fixture.league_code}</span> · {t.priceSheet}</p><h1 className="font-display mt-3 break-words text-3xl font-extrabold tracking-tight sm:text-4xl"><span translate="no" className="notranslate">{fixture.home_team}</span> <span className="text-[var(--text-tertiary)]">vs</span> <span translate="no" className="notranslate">{fixture.away_team}</span></h1><p className="mt-3 flex flex-wrap items-center gap-2 font-quant text-xs text-[var(--text-secondary)]"><Clock3 className="h-3.5 w-3.5"/>WIB {new Intl.DateTimeFormat(locale, { timeZone: 'Asia/Jakarta', dateStyle: 'medium', timeStyle: 'short', hour12: false }).format(date)} · UTC {new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', dateStyle: 'medium', timeStyle: 'short', hour12: false }).format(date)}</p></header>
    <section className="min-w-0 rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-4 sm:p-6"><div className="flex items-center gap-2"><ShieldCheck className="h-4 w-4 text-[var(--quant-positive)]"/><h2 className="font-display text-lg font-bold">{t.priceSheet}</h2></div><p className="mt-1 text-xs text-[var(--text-secondary)]">{t.derivedOnly}</p><div className="mt-4 space-y-3">{fixture.markets.map(row => <div key={`${row.market}:${row.selection}:${row.line_key}`} className="min-w-0 rounded-xl border border-[var(--border-hairline)] p-3 sm:p-4"><p className="break-words text-sm font-semibold">{formatMarketSelection(row.market, locale, row.selection, row.line)}</p><dl className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-3">{[[t.fairOdds, row.sharp_fair_odds.toFixed(2)], ['Min. playable · +2%', row.min_playable_odds.toFixed(2)], ['Strong value · +5%', row.strong_value_odds.toFixed(2)], [t.probability, `${(row.fair_prob * 100).toFixed(2)}%`], [t.spread, marketSpreadTier(row.soft_median_spread_pct) === 'UNAVAILABLE' ? t.unavailable : marketSpreadTier(row.soft_median_spread_pct) === 'SOFT_LAGGING' ? t.lagging : t.aligned], [t.updated, `${new Intl.DateTimeFormat('en-GB', { timeZone: 'UTC', dateStyle: 'short', timeStyle: 'short' }).format(new Date(row.updated_at))} UTC`]].map(([label, value]) => <div key={label} className="min-w-0 rounded-lg bg-[var(--bg-subtle)] p-2.5"><dt className="break-words font-quant text-[9px] uppercase leading-snug text-[var(--text-tertiary)]">{label}</dt><dd className="mt-1 break-words font-quant text-sm font-bold tabular-nums">{value}</dd></div>)}</dl></div>)}</div></section>
    {archivedModel ? <section className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-4"><h2 className="font-display font-bold">{t.modelTitle}</h2><div className="mt-3 space-y-2 text-xs">{fixture.markets.filter(row => row.model_prob_source === 'archive_dc_elo' && row.model_prob != null).map(row => <p key={`${row.market}:${row.selection}:${row.line_key}`}>{formatMarketSelection(row.market, locale, row.selection, row.line)} · Sharp <span translate="no" className="notranslate">{(row.fair_prob * 100).toFixed(2)}</span>% · Dixon–Coles + Elo <span translate="no" className="notranslate">{(Number(row.model_prob) * 100).toFixed(2)}</span>%</p>)}</div></section> : <p className="rounded-xl border border-[var(--border-hairline)] bg-[var(--bg-subtle)] p-4 text-xs leading-relaxed text-[var(--text-secondary)]">The archived independent Dixon–Coles + Elo calibration is not available for this fixture. Prices shown are sharp fair-price benchmarks only; no independent-model comparison is implied.</p>}
    <BookieOddsChecker markets={fixture.markets} locale={locale}/>
    {activePick && <Link href={`/${locale}/match/${activePick}`} className="inline-flex items-center gap-2 rounded-full bg-[var(--accent-terracotta)] px-4 py-2.5 text-xs font-semibold text-white"><ShieldCheck className="h-4 w-4"/>{t.proof} <span className="font-quant">{activePick.slice(0, 8)}</span></Link>}
    <p className="text-[11px] leading-relaxed text-[var(--text-tertiary)]">{t.disclaimer}</p>
  </article>;
}
