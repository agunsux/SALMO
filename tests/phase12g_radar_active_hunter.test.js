const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const read = p => fs.readFileSync(p, 'utf8');
function load(file, mocks = {}) {
  const js = ts.transpileModule(read(file), { fileName: file, compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true,
  } }).outputText;
  const m = { exports: {} };
  const resolve = id => {
    if (Object.hasOwn(mocks, id)) return mocks[id];
    const local = id.startsWith('@/') ? `src/${id.slice(2)}` : id.startsWith('.') ? path.join(path.dirname(file), id) : null;
    if (local) {
      if (local.endsWith('.json')) return JSON.parse(read(local));
      if (fs.existsSync(local + '.ts')) return load(local + '.ts', mocks);
      if (fs.existsSync(local + '.tsx')) return load(local + '.tsx', mocks);
      if (fs.existsSync(local + '.json')) return JSON.parse(read(local + '.json'));
    }
    return require(id);
  };
  new Function('require', 'module', 'exports', js)(resolve, m, m.exports);
  return m.exports;
}
const fair = load('src/lib/markets/fairPrice.ts');
const a=load('src/lib/radar/radarAnalytics.ts');
const then='2027-01-01T00:00:00Z',now='2027-01-01T00:30:00Z';
test('only distinct, separated observations produce movement',()=>{
 for(const [n,label] of [[1.94,'STEAMING_DOWN'],[2.06,'DRIFTING_UP'],[2,'STABLE']])assert.equal(a.computeSharpSteam(n,2,then,now).label,label);
 assert.equal(a.computeSharpSteam(2,null,null,now).label,'NEW');assert.equal(a.computeSharpSteam(2,3,now,now).label,'NEW');
});
test('seal precedence, bounded EV, freshness and priority',()=>{
 for(const [seal,p,ev,t] of [[true,5,null,'SEALED'],[false,1.45,0,'NEAR_TARGET'],[false,4.5,1.99,'NEAR_TARGET'],[false,2,2,'BELOW_FAIR'],[false,1.44,1,'OUT_OF_RANGE'],[false,4.51,1,'OUT_OF_RANGE']])assert.equal(a.classifyRadarOutcome(seal,p,ev),t);
 assert.deepEqual(['SEALED','NEAR_TARGET','BELOW_FAIR','OUT_OF_RANGE'].map(t=>a.actionRank(t,'NEW')),[0,1,2,2]);assert.equal(a.actionRank('BELOW_FAIR','STEAMING_DOWN'),1);
 for(const [hours,state] of [[6,'FRESH'],[6.01,'AGING'],[18,'AGING'],[18.01,'STALE']])assert.equal(a.getSnapshotAgeStatus(then,Date.parse(then)+hours*3600000),state);
});
test('independent archive only; normalize markets and use shared checker',()=>{
 for(const src of [null,'sharp_odds_fallback','sharp_grid_fallback','unknown'])assert.equal(a.computeModelLean(src,.6,2),null);
 assert.equal(a.computeModelLean('archive_dc_elo',.52,2),null);assert.equal(a.computeModelLean('archive_dc_elo',.53,2).label,'MODEL_LEAN');
 const [h,v,x,y]=a.deriveEquivalentMarkets(2,4,4);assert.ok(Math.abs(1/h.fair+1/v.fair-1)<1e-6);assert.equal(1/x.fair,.75);assert.equal(1/y.fair,.5);
 for(const m of [h,v,x,y]){assert.ok(Math.abs(m.playable-m.fair*1.02)<1e-10);for(const [mult,exp] of [[1.02001,'PLAYABLE'],[1,'MARGINAL'],[.99,'NEGATIVE']])assert.equal(fair.checkBookieOdds(m.fair*mult,m.fair).verdict,exp);}
 assert.equal(fair.checkBookieOdds(NaN,2).verdict,'INVALID');assert.equal(fair.checkBookieOdds(2.04,2).verdict,'PLAYABLE');
});
test('restricted projections and translated labels',()=>{
 const feed=read('src/lib/radar/radarFeed.ts');assert.match(feed,/eq\('provider','the-odds-api'\)/);assert.doesNotMatch(feed,/best_bookmaker|best_odds|sharp_open_odds|sharp_close_odds|bookmaker_offers|select\('\*'\)/);
 assert.match(read('pipelines/scanner/fair_price_telemetry.py'),/RADAR_ALLOW_ODDSPAPI = False/);
 const dict=l=>JSON.parse(read(`src/i18n/messages/${l}.json`)).radarHunter,en=dict('en');for(const l of ['id','es','fr','de','it','pt-br','th','tr','vi']){const d=dict(l);assert.deepEqual(Object.keys(d),Object.keys(en));assert.notEqual(d.purpose,en.purpose);}
});
