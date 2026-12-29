const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const read = p => fs.readFileSync(p, 'utf8');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
function loadTs(file, imports) {
 const js = ts.transpileModule(read(file), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true } }).outputText;
 const m = { exports: {} };
 new Function('require', 'module', 'exports', js)(id => Object.hasOwn(imports, id) ? imports[id] : require(id), m, m.exports);
 return m.exports;
}
test('benchmark cohort includes VOID with and without CLV', async () => {
 const ledger = [{pick_id:'a',settlement_status:'WIN',clv_pct:2},{pick_id:'b',settlement_status:'VOID',clv_pct:null},{pick_id:'c',settlement_status:'VOID',clv_pct:-1},{pick_id:'d',settlement_status:'PENDING',clv_pct:100}];
 const evidence = [{pick_id:'b',benchmark_source:'betfair_exchange_close',clv_pct:4,devig_method:'shin_3way_gross_exchange'}];
 const client = { from(table) {
  let items = table === 'salmo_picks_ledger' ? ledger : evidence;
  const q = { select(){return q}, eq(field,value){ if (field !== 'is_published') items=items.filter(x=>x[field]===value); return q }, or(){return q}, neq(field,value){items=items.filter(x=>x[field]!==value);return q}, in(field,values){items=items.filter(x=>values.includes(x[field]));return Promise.resolve({data:items,error:null})}, order(){return q}, range(){return Promise.resolve({data:items,error:null})} };
  return q;
 }};
 const oldUrl=process.env.SUPABASE_URL, oldKey=process.env.SUPABASE_SERVICE_ROLE_KEY;
 process.env.SUPABASE_URL='https://example.invalid'; process.env.SUPABASE_SERVICE_ROLE_KEY='test';
 try {
  const mod=loadTs('src/lib/ledger/ledgerQueries.ts', {'@supabase/supabase-js':{createClient:()=>client},'next/cache':{unstable_cache:fn=>fn},'./matchSlug':{},'./finalScore':require('../src/lib/ledger/finalScore.ts'),'./statisticalConfidence':loadTs('src/lib/ledger/statisticalConfidence.ts',{})});
  const result=await mod.clvBenchmarks();
  for (const k of ['primary_pinnacle_clv','secondary_bfe_clv','sharp_clv_coverage']) assert.equal(result[k].settled_count,3);
  assert.equal(result.primary_pinnacle_clv.matched_count,2); assert.equal(result.primary_pinnacle_clv.mean_clv_pct,0.5);
  assert.equal(result.secondary_bfe_clv.matched_count,1); assert.equal(result.sharp_clv_coverage.covered_count,3); assert.equal(result.sharp_clv_coverage.blended,false);
 } finally { if(oldUrl === undefined) delete process.env.SUPABASE_URL; else process.env.SUPABASE_URL=oldUrl; if(oldKey === undefined) delete process.env.SUPABASE_SERVICE_ROLE_KEY; else process.env.SUPABASE_SERVICE_ROLE_KEY=oldKey; }
});
test('rendered ledger distinguishes PIN and BFE KPIs', () => {
 const noop=()=>null;
 const imports={'./ClvFirstSummary':{ClvFirstSummary:noop},'./MarketKpiBreakdown':{MarketKpiBreakdown:noop},'next/link':({children,...props})=>React.createElement('a',props,children), '@/lib/markets/marketLabels':{formatMarketLabel:()=>''},'@/i18n/pilotTrackRecord':{pilotTrackRecordLabel:()=>''},'@/lib/ledger/matchSlug':{buildMatchSlug:()=>''},'@/lib/odds/formatOdds':{formatOdds:()=> '2.00'},'@/lib/archive/edgePolicyConfig':{isPocketPilotWatchlist:()=>false},'./EditorialContext':{useEditorial:()=>({oddsFormat:'decimal',pricing:{}})},'./ForwardTrackRecord':{ForwardTrackRecord:noop},'./LeadCaptureCard':{LeadCaptureCard:noop},'../ledger/SettledLedgerRows':{SettledLedgerRows:noop},'./TermTooltip':{TermTooltip:({label})=>label},'./ThirdPartyMirrorsStrip':{ThirdPartyMirrorsStrip:noop},'@/config/entitlements':{MONETIZATION_ENABLED:false}};
 const {EditorialLedgerView}=loadTs('src/components/editorial/EditorialLedgerView.tsx',imports);
 const summary={primary_pinnacle_clv:{matched_count:2,settled_count:3,mean_clv_pct:0.5},secondary_bfe_clv:{matched_count:1,settled_count:3,mean_clv_pct:4,beat_close_pct:100},sharp_clv_coverage:{covered_count:3,settled_count:3,blended:false}};
 const overall={total_settled_bets:3,clv_matched_count:2,mean_clv_pct:0.5,avg_odds:2,net_profit_units:0,wins:0,half_wins:0,pushes:0,half_losses:0,losses:0,voids:2,total_staked_units:3};
 const markup=renderToStaticMarkup(React.createElement(EditorialLedgerView,{locale:'en',dict:JSON.parse(read('src/i18n/messages/en.json')),overall,byMarket:[],byLeague:[],curve:[],settledRows:[],auditPreview:null,clvBenchmarks:summary}));
 assert.match(markup, /<strong>PIN<\/strong>/); assert.match(markup, /<strong>BFE<\/strong>/); assert.match(markup,/\+0\.50%/); assert.match(markup,/\+4\.00%/); assert.equal(summary.sharp_clv_coverage.blended,false);
});
test('separate evidence and unblended coverage', () => {
  const q = read('src/lib/ledger/ledgerQueries.ts');
  assert.match(q, /primary_pinnacle_clv/); assert.match(q, /secondary_bfe_clv/);
  assert.match(q, /blended: false/); assert.match(q, /if \(q.error\) return \[\]/);
  assert.match(q, /SUPABASE_SERVICE_ROLE_KEY/);
});
test('proof and interface retain provenance and free path', () => {
  const proof = read('src/app/api/public/proof/route.ts');
  for (const key of ['mean_clv_pct','clv_matched_count','primary_pinnacle_clv','secondary_bfe_clv','sharp_clv_coverage']) assert.ok(proof.includes(key));
  const rows = read('src/components/ledger/SettledLedgerRows.tsx');
  assert.ok(rows.includes("'PIN'")); assert.ok(rows.includes("'BFE'"));
  const drawer = read('src/components/editorial/PickSealDrawer.tsx');
  for (const key of ['betfair_exchange_close','devig_method','raw_close_odds','grossNote']) assert.ok(drawer.includes(key));
  const ui = read('src/components/editorial/EditorialLedgerView.tsx');
  assert.ok(ui.includes("MONETIZATION_ENABLED ? 'pricing' : 'picks'")); assert.ok(ui.includes('dict.ledger.freeInspect'));
});

test('benchmark copy is native in all ten dictionaries', () => {
 const keys = ['bfeSecondary','beatClose','sharpCoverage','unblendedBenchmarks','pendingClose','pinTitle','bfeTitle','provenance','grossNote','freeInspect'];
 const en = JSON.parse(read('src/i18n/messages/en.json')).ledger;
 for (const locale of ['en','id','es','fr','de','it','pt-br','th','tr','vi']) {
  const d = JSON.parse(read(`src/i18n/messages/${locale}.json`)).ledger;
  for (const key of keys) { assert.ok(d[key], `${locale}:${key}`); if (locale !== 'en') assert.notEqual(d[key], en[key], `${locale}:${key}`); }
 }
});

test('dictionaries contain no replacement characters or corrupted benchmark copy', () => {
 const keys = ['bfeSecondary','beatClose','sharpCoverage','unblendedBenchmarks','pendingClose','pinTitle','bfeTitle','provenance','grossNote','freeInspect'];
 for (const locale of ['en','id','es','fr','de','it','pt-br','th','tr','vi']) {
  const text = read(`src/i18n/messages/${locale}.json`);
  assert.ok(!text.includes('\uFFFD'), `${locale}: replacement character`);
  const dict = JSON.parse(text).ledger;
  for (const key of keys) {
   const value = dict[key];
   assert.doesNotMatch(value, /\?\?|[A-Za-z\u00C0-\u024F\u0E00-\u0E7F]\?[A-Za-z\u00C0-\u024F\u0E00-\u0E7F]/, `${locale}:${key}`);
   assert.ok(!value.includes('?'), `${locale}:${key}: unexpected question mark`);
   if (locale === 'th') assert.match(value, /[\u0E00-\u0E7F]/, `${locale}:${key}`);
  }
 }
});
