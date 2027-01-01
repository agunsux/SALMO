import 'server-only';
import {createClient} from '@supabase/supabase-js';
import {unstable_cache} from 'next/cache';
import {getUpcomingFairPriceFixtures} from '@/lib/ledger/fairPriceQueries';
import {PUBLIC_FAIR_PRICE_LEAGUES} from '@/lib/markets/fairPrice';
import {actionRank,classifyRadarOutcome,computeModelLean,computeSharpSteam} from './radarAnalytics';
import {getPendingRadarSeals} from './pendingRadarSeals';
import {matchesSealedOutcome,resolveSealedMatchForOutcome} from './sealMatching';

type Obs={fixture_key:string;selection:string;line_key:string;observed_at:string;sharp_fair_odds:number;ev_vs_sharp_pct:number|null};
const history=unstable_cache(async ():Promise<Obs[]>=>{
  const url=process.env.SUPABASE_URL || process.env.NEXT_PUBLIC_SUPABASE_URL,key=process.env.SUPABASE_SERVICE_ROLE_KEY;
  if(!url||!key)return [];
  const db=createClient(url,key,{auth:{persistSession:false,autoRefreshToken:false}}), rows:Obs[]=[];
  const now=new Date().toISOString();
  for(let offset=0;;offset+=1000){
    const {data,error}=await db.from('salmo_shadow_ev_candidates').select('fixture_key,selection,line_key,observed_at,sharp_fair_odds,ev_vs_sharp_pct')
      .eq('provider','the-odds-api').eq('market','ML').in('league_code',[...PUBLIC_FAIR_PRICE_LEAGUES]).gt('kickoff_utc',now)
      .order('observed_at',{ascending:false}).order('candidate_id').range(offset,offset+999);
    if(error||!data)return [];rows.push(...data);if(data.length<1000)return rows;
  }
},['radar-public-ml-history-v1'],{revalidate:120});
export async function getRadarFeed(){
  const [fixtures,obs,seals]=await Promise.all([getUpcomingFairPriceFixtures(),history().catch(()=>[] as Obs[]),getPendingRadarSeals().catch(()=>[])]);
  const now=Date.now();
  const groups=new Map<string,Obs[]>(),id=(x:Pick<Obs,'fixture_key'|'selection'|'line_key'>)=>JSON.stringify([x.fixture_key,x.selection,x.line_key]);
  for(const o of obs){const k=id(o);if(!groups.has(k))groups.set(k,[]);groups.get(k)!.push(o);}
  return fixtures.map(f=>{
    const markets=f.markets.map(r=>{
      const series=r.market==='ML'?groups.get(id(r))??[]:[],stamp=Date.parse(r.updated_at);
      const ev=series.find(o=>Date.parse(o.observed_at)===stamp)?.ev_vs_sharp_pct??null;
      const prev=series.find(o=>stamp-Date.parse(o.observed_at)>=1800000);
      const steam=computeSharpSteam(r.sharp_fair_odds,prev?.sharp_fair_odds??null,prev?.observed_at??null,r.updated_at);
      const seal=resolveSealedMatchForOutcome(seals.filter(s=>matchesSealedOutcome(r,s)),r.sharp_fair_odds,now);
      const tier=classifyRadarOutcome(seal!==null,r.min_playable_odds,ev);
      return {market:r.market,side:r.selection,line:r.line,fair:r.sharp_fair_odds,playable:r.min_playable_odds,strong:r.strong_value_odds,updated:r.updated_at,previous:prev?.sharp_fair_odds??null,steam,tier,rank:actionRank(tier,steam.label),lean:computeModelLean(r.model_prob_source,r.model_prob,r.sharp_fair_odds,r.selection),seal};
    });
    return {slug:f.slug,league_code:f.league_code,home:f.home_team,away:f.away_team,kickoff:f.kickoff_utc,updated:f.updated_at,rank:Math.min(...markets.map(r=>r.rank)),markets};
  }).sort((a,b)=>a.rank-b.rank||Date.parse(a.kickoff)-Date.parse(b.kickoff));
}
export type RadarCard=Awaited<ReturnType<typeof getRadarFeed>>[number];
