'use client';
import Link from 'next/link';
import {useState} from 'react';
import {getDictionary,type AppLocale} from '@/i18n/locales';
import {formatMarketSelection} from '@/lib/markets/marketLabels';
import {checkBookieOdds,PUBLIC_FAIR_PRICE_LEAGUES} from '@/lib/markets/fairPrice';
import type {RadarCard} from '@/lib/radar/radarFeed';
import {deriveEquivalentMarkets,getSnapshotAgeStatus,nextRefresh,rankFixtureOutcomesByCurrentEv} from '@/lib/radar/radarAnalytics';

const box='min-w-0 space-y-3 rounded-2xl border border-[var(--border-hairline)] bg-[var(--bg-surface)] p-4';
const field='max-w-full rounded-lg border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-2 py-1.5';
const time=(iso:string,locale:string)=>new Intl.DateTimeFormat(locale,{dateStyle:'short',timeStyle:'short',timeZone:'UTC'}).format(new Date(iso))+' UTC';
const age=(iso:string,now:number,locale:string)=>new Intl.RelativeTimeFormat(locale).format(-Math.floor((now-Date.parse(iso))/3600000),'hour');
function Card({f:fixture,locale,now,highlight}:{f:RadarCard;locale:AppLocale;now:number;highlight:boolean}){
  const f=fixture;
  const {phase11:t,radarHunter:h,radarSeal}=getDictionary(locale);
  const [index,setIndex]=useState<number|null>(null),[input,setInput]=useState('');
  const ml=f.markets.filter(r=>r.market==='ML');
  const sides=['HOME','DRAW','AWAY'].map(s=>ml.find(r=>r.side===s));
  const derived=sides.every(r=>r && r.updated===sides[0]?.updated)?deriveEquivalentMarkets(sides[0]!.fair,sides[1]!.fair,sides[2]!.fair):[];
  const choices=[...ml.map(r=>({side:formatMarketSelection(r.market,locale,r.side),fair:r.fair,push:0,updated:r.updated})),...derived.map(d=>({...d,updated:sides[0]!.updated}))];
  const preferred=rankFixtureOutcomesByCurrentEv(ml.map((r,i)=>({tier:r.tier,currentRadarFair:r.fair,i})))[0]?.i??0;
  const selected=index??preferred;
  const choice=choices[selected]??choices[0],result=checkBookieOdds(Number(input.replace(',','.')),choice?.fair??0);
  function row(r:RadarCard['markets'][number]){return <div key={`${r.market}:${r.side}:${r.line}`} className="border-t border-[var(--border-hairline)] py-2 text-xs">
    <div className="flex flex-wrap items-baseline justify-between gap-1"><b>{formatMarketSelection(r.market,locale,r.side,r.line)}</b><div className="flex min-w-0 flex-wrap items-baseline gap-x-2 gap-y-1"><span className={r.rank===0?'text-emerald-500':r.rank===1?'text-amber-500':'text-[var(--text-tertiary)]'}>{r.tier==='SEALED'?t.sealed:h[r.tier]}</span>
    {r.seal&&(r.seal.sealEdgeStatus==='COMPRESSED'||r.seal.sealEdgeStatus==='BELOW_FAIR')&&<span className="max-w-full break-words rounded-md border border-[var(--border-hairline)] px-1.5 py-0.5 text-[var(--text-secondary)]">{radarSeal[r.seal.sealEdgeStatus]}</span>}</div></div>
    {r.seal&&<p className="text-[var(--text-secondary)]"><time dateTime={r.seal.sealedAt}>{radarSeal.age.replace('{hours}',new Intl.NumberFormat(locale).format(Math.floor(r.seal.sealedAgeHours)))}</time>{r.seal.priorSealCount>0&&` (${radarSeal.prior.replace('{count}',new Intl.NumberFormat(locale).format(r.seal.priorSealCount))})`}</p>}
    <p className="my-1 font-quant">{t.fairOdds} {r.fair.toFixed(2)} · {t.playable} {r.playable.toFixed(2)} · +5% {r.strong.toFixed(2)}</p>
    {r.tier==='NEAR_TARGET'&&<p>{t.watch} {r.playable.toFixed(2)}</p>}
    {r.market==='ML'&&<p title={t.derivedOnly} className={r.steam.label==='STEAMING_DOWN'?'text-emerald-500':r.steam.label==='DRIFTING_UP'?'text-amber-500':'text-[var(--text-secondary)]'}>{h[r.steam.label]} {r.previous!==null&&r.steam.deltaPct!==null&&`${r.previous.toFixed(2)} → ${r.fair.toFixed(2)} (${r.steam.deltaPct.toFixed(1)}%)`}</p>}
    {r.lean&&<p>{h.lean}: +{r.lean.leanPp.toFixed(1)} pp</p>}</div>;}
  return <article className={`${box} ${highlight&&result.verdict==='PLAYABLE'?'ring-2 ring-emerald-500':''}`}>
    <div className="flex flex-wrap justify-between gap-2 font-quant text-xs"><span translate="no" className="notranslate">{fixture.league_code}</span><time>{time(f.kickoff,locale)}</time></div>
    <h2 className="break-words font-display text-xl"><Link href={`/${locale}/fixtures/${f.slug}`}><span translate="no" className="notranslate">{f.home} · {f.away}</span> ↗</Link></h2>
    {f.markets.filter(r=>r.rank<2).sort((a,b)=>a.rank-b.rank).map(row)}
    {(['BELOW_FAIR','OUT_OF_RANGE'] as const).map(tier=>{const rows=f.markets.filter(r=>r.rank===2&&r.tier===tier);return rows.length>0&&<details key={tier} className={tier==='OUT_OF_RANGE'?'text-[var(--text-secondary)]':''}><summary>{h[tier]} ({rows.length})</summary>{rows.map(row)}</details>;})}
    {derived.length>0&&<details><summary>DNB · 1X / X2 / 12</summary><p className="my-2 text-xs">{h.derived}</p>{derived.map(d=><p key={d.side} className="text-xs">{d.side} · {t.fairOdds} {d.fair.toFixed(2)} · +2% {d.playable.toFixed(2)} · +5% {d.strong.toFixed(2)}</p>)}</details>}
    {choice&&<details><summary>{t.checkerTitle}</summary><div className="mt-2 grid gap-2 text-sm"><label>{t.outcome} <select className={field} value={selected} onChange={e=>setIndex(Number(e.target.value))}>{choices.map((c,i)=><option key={c.side} value={i}>{c.side}</option>)}</select></label>
    <label>{t.yourOdds} <input className={field} inputMode="decimal" value={input} placeholder="2.45" onChange={e=>setInput(e.target.value)}/></label>
    {input&&<output aria-live="polite" className={result.verdict==='PLAYABLE'?'text-emerald-500':result.verdict==='MARGINAL'?'text-amber-500':'text-[var(--text-secondary)]'}>{t[result.verdict]} {result.evPct!==null&&`${result.evPct>=0?'+':''}${result.evPct.toFixed(2)}%`} {choice.push>0&&result.evPct!==null&&`${h.conditional} ${(result.evPct*(1-choice.push)).toFixed(2)}%`}</output>}
    {result.verdict==='PLAYABLE'&&getSnapshotAgeStatus(choice.updated,now)!=='FRESH'&&<p>{age(choice.updated,now,locale)} · {h.verify}</p>}</div></details>}
  </article>;
}
export function FairPriceRadar({fixtures,locale,now}:{fixtures:RadarCard[];locale:AppLocale;now:number}){
  const {phase11:t,radarHunter:h}=getDictionary(locale);const [league,setLeague]=useState('ALL'),[search,setSearch]=useState(''),[highlight,setHighlight]=useState(false);
  const visible=fixtures.filter(f=>(league==='ALL'||league===f.league_code)&&`${f.home} ${f.away}`.toLowerCase().includes(search.trim().toLowerCase()));
  const latest=fixtures.map(f=>f.updated).sort().at(-1), status=getSnapshotAgeStatus(latest??'',now),next=nextRefresh(now);
  const card=(f:RadarCard)=><Card key={f.slug} f={f} now={now} locale={locale} highlight={highlight}/>;
  return <section className="space-y-4"><header className={box}><span translate="no" className="notranslate font-quant text-xs">SALMO / 1X2</span><h1 className="font-display text-4xl font-bold">{t.radarTitle}</h1><p>{h.purpose}</p></header>
    {latest&&<aside className={`${box} ${status==='STALE'?'border-amber-500':status==='AGING'?'text-amber-600':'text-[var(--text-secondary)]'}`}>{t.updated}: {age(latest,now,locale)}. {status==='AGING'?h.verify:status==='STALE'?h.stale:''} {status==='STALE'&&next&&`${h.next}: ${time(next,locale)}`}</aside>}
    <div className="flex flex-wrap gap-2">{['ALL',...PUBLIC_FAIR_PRICE_LEAGUES].map(code=><button className={field} key={code} aria-pressed={league===code} onClick={()=>setLeague(code)}>{code==='ALL'?t.allLeagues:code}</button>)}</div>
    <div className="flex flex-wrap items-center gap-3"><input className={field} aria-label={t.search} placeholder={t.search} value={search} onChange={e=>setSearch(e.target.value)}/><label><input type="checkbox" checked={highlight} onChange={e=>setHighlight(e.target.checked)}/> {h.highlight}</label><span>{visible.length} {t.fixturesMonitored}</span></div>
    {!visible.length&&<p>{fixtures.length?t.noMatches:t.empty}</p>}{visible.filter(f=>f.rank<2).map(card)}
    {visible.some(f=>f.rank===2)&&<details key={search.trim()?'search':'browse'} open={search.trim()?true:undefined}><summary>{h.all} ({visible.filter(f=>f.rank===2).length})</summary><div className="mt-3 grid gap-3">{visible.filter(f=>f.rank===2).map(card)}</div></details>}
    <footer className="text-xs">{t.derivedOnly} {t.disclaimer}</footer></section>;
}
