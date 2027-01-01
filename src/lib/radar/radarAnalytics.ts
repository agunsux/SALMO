const valid = (v: number | null): v is number => v !== null && Number.isFinite(v) && v > 1;
export const MODEL_LEAN_MIN_PP = 3;
export function computeSharpSteam(current: number, previous: number | null, prevTime: string | null, currentTime: string) {
  if (!valid(current) || !valid(previous) || !(Date.parse(currentTime)-Date.parse(prevTime ?? '') >= 1800000)) return {label:'NEW',deltaPct:null,deltaProbPp:null} as const;
  const deltaPct=(current-previous)/previous*100, deltaProbPp=(1/current-1/previous)*100;
  const label = deltaPct <= -3+1e-10 || deltaProbPp >= 1.5-1e-10 ? 'STEAMING_DOWN' : deltaPct >= 3-1e-10 || deltaProbPp <= -1.5+1e-10 ? 'DRIFTING_UP' : 'STABLE';
  return {label,deltaPct,deltaProbPp} as const;
}
export function classifyRadarOutcome(sealed:boolean, playable:number, ev:number|null): 'SEALED' | 'NEAR_TARGET' | 'BELOW_FAIR' | 'OUT_OF_RANGE' {
  if (sealed) return 'SEALED';
  if (!(playable >= 1.45 && playable <= 4.50)) return 'OUT_OF_RANGE';
  return ev!==null && ev>=0 && ev<2 ? 'NEAR_TARGET' : 'BELOW_FAIR';
}
export function actionRank(tier:string,steam:string) { return tier==='SEALED'?0:tier==='NEAR_TARGET'||steam==='STEAMING_DOWN'?1:2; }
export function getSnapshotAgeStatus(iso:string,now:number) {
  const age=(now-Date.parse(iso))/3600000;
  return age>=0 && age<=6?'FRESH':age>6 && age<=18?'AGING':'STALE';
}
export function nextRefresh(now:number) {
  const d=new Date(now);
  for(let i=0;i<8;i++){const w=d.getUTCDay();d.setUTCHours(w===5?14:9,17,0,0);if([0,2,4,5,6].includes(w)&&+d>now)return d.toISOString();d.setUTCDate(d.getUTCDate()+1);}
  return null;
}
export function computeModelLean(source:string|null,prob:number|null,fair:number,side='') {
  if(source!=='archive_dc_elo'||prob===null||!(prob>0&&prob<1)||!valid(fair))return null;
  const leanPp=(prob-1/fair)*100;
  return leanPp>=MODEL_LEAN_MIN_PP-1e-10?{side,leanPp,label:'MODEL_LEAN' as const}:null;
}
export function deriveEquivalentMarkets(home:number,draw:number,away:number) {
  if(![home,draw,away].every(valid))return [];
  const sum=1/home+1/draw+1/away,[h,d,a]=[home,draw,away].map(x=>1/x/sum);
  const market=(side:string,p:number,push=0)=>({side,fair:1/p,playable:1.02/p,strong:1.05/p,push});
  return [market('DNB 1',h/(h+a),d),market('DNB 2',a/(h+a),d),market('1X',h+d),market('X2',a+d),market('12',h+a)];
}
