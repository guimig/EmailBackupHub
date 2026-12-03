'use strict';
// Read-only comparison of the actual browser functions. Never print inputs,
// exception details, financial values, DOM or provenance strings.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const same = (a,b)=>JSON.stringify(a)===JSON.stringify(b);

function main(){
 const {full,core,index}=JSON.parse(fs.readFileSync(0,'utf8'));
 const root=path.resolve(process.argv[2]);
 const source=fs.readFileSync(path.join(root,'assets/js/dashboard.js'),'utf8');
 const cut=source.indexOf("    byId('search').addEventListener('input',");
 const loader=source.match(/async function loadFinancialReports\(\)\s*\{\s*const slugs = \[([\s\S]*?)\];/);
 if(cut<0||!loader)throw Error('harness_missing');
 const slugs=[...loader[1].matchAll(/'([^']+)'/g)].map(m=>m[1]);
 const expected=index.reports.filter(r=>slugs.includes(r.slug)).map(r=>r.slug).sort();
 if(!same(expected,Object.keys(core.reports).sort()))throw Error('coverage');
 const ctx=vm.createContext({window:{},EmailBackupHub:{reportDefinition:()=>({})}});
 vm.runInContext(source.slice(0,cut)+`
 globalThis.api={set:docs=>{financialReports=docs;},metricValue,latestSeriesMetric,rapMetricIssue,rapHistoryQuality,totalValue,gruBreakdown};
 `,ctx);
 const api=ctx.api;
 let checks=1;
 const compare=(fn)=>{
  api.set(full.reports);const a=fn();
  api.set(core.reports);const b=fn();
  if(!same(a,b))throw Error('different');
  checks++;
 };
 for(const slug of expected){
  const old=full.reports[slug], current=core.reports[slug];
  const withoutSeries=doc=>Object.fromEntries(Object.entries(doc).filter(([key])=>key!=='series_data'));
  if(!same(withoutSeries(old),withoutSeries(current)))throw Error('fields');
  checks++;
  const before=old.series_data.series;
  const selected=slug==='restos-a-pagar-rap'?before:before.filter(p=>p.date_iso===old.date_iso&&p.hash_conteudo===old.metadata.hash_conteudo);
  if(!same(selected,current.series_data.series))throw Error('positions');
  checks++;
  const metrics=new Set(['__unavailable__',...Object.keys(old.metrics||{}),...Object.keys(old.metrics_meta||{})]);
  for(const point of before)for(const key of [...Object.keys(point.metrics||{}),...Object.keys(point.metrics_meta||{})])metrics.add(key);
  for(const metric of metrics){
   compare(()=>api.metricValue(slug,metric));
   api.set(full.reports);const a=api.latestSeriesMetric(old,metric);
   api.set(core.reports);const b=api.latestSeriesMetric(current,metric);
   if(!same(a,b))throw Error('latest_series');
   checks++;
   if(slug==='restos-a-pagar-rap')compare(()=>api.rapMetricIssue(metric));
  }
  for(const column of ['last',...(old.columns||[])])compare(()=>api.totalValue(slug,column));
 }
 compare(()=>api.gruBreakdown());
 const fullRap=api.rapHistoryQuality(full.reports['restos-a-pagar-rap']);
 const coreRap=api.rapHistoryQuality(core.reports['restos-a-pagar-rap']);
 if(!same(fullRap,coreRap))throw Error('rap_history_quality');
 checks++;
 return {ok:true,checks};
}
try{console.log(JSON.stringify(main()));}catch{console.log(JSON.stringify({ok:false}));process.exitCode=1;}
