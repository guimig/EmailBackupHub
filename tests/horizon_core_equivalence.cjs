'use strict';
// Compare actual current-value functions before and after expanding the horizon.
// No financial amounts, source strings or exception details leave this process.
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);

function main(){
 const {before,after}=JSON.parse(fs.readFileSync(0,'utf8'));
 const root=path.resolve(process.argv[2]);
 const source=fs.readFileSync(path.join(root,'assets/js/dashboard.js'),'utf8');
 const cut=source.indexOf("    byId('search').addEventListener('input',");
 if(cut<0)throw Error('harness_missing');
 const ctx=vm.createContext({window:{},EmailBackupHub:{reportDefinition:()=>({})}});
 vm.runInContext(source.slice(0,cut)+`
 globalThis.api={set:docs=>{financialReports=docs;},metricValue,latestSeriesMetric,rapMetricIssue,totalValue,gruBreakdown};
 `,ctx);
 const api=ctx.api;
 let checks=0,diagnostics=0;
 const both=fn=>{api.set(before.reports);const a=fn(before.reports);
   api.set(after.reports);const b=fn(after.reports);return [a,b];};
 const strict=fn=>{const [a,b]=both(fn);if(!same(a,b))throw Error('current_value_changed');checks++;};
 for(const [slug,old] of Object.entries(before.reports)){
  const next=after.reports[slug];
  if(!next)throw Error('coverage');
  const metrics=new Set(['__unavailable__',...Object.keys(old.metrics||{}),...Object.keys(old.metrics_meta||{})]);
  for(const doc of [old,next])for(const p of doc.series_data.series)
   for(const key of [...Object.keys(p.metrics||{}),...Object.keys(p.metrics_meta||{})])metrics.add(key);
  for(const metric of metrics){
   strict(docs=>api.latestSeriesMetric(docs[slug],metric));
   const [a,b]=both(()=>api.metricValue(slug,metric));
   if(a.value!==b.value || (a.value!==null && !same(a,b)))throw Error('metric_changed');
   if(!same(a,b)){
    if(slug!=='restos-a-pagar-rap'||a.value!==null||b.value!==null)throw Error('unexpected_diagnostic_change');
    diagnostics++;
   }
   checks++;
   if(slug==='restos-a-pagar-rap'){
    const [oldIssue,newIssue]=both(()=>api.rapMetricIssue(metric));
    if(!same(oldIssue,newIssue))diagnostics++;
    checks++;
   }
  }
  for(const column of ['last',...(old.columns||[])])strict(()=>api.totalValue(slug,column));
 }
 strict(()=>api.gruBreakdown());
 return {ok:true,checks,rap_diagnostic_changes:diagnostics};
}
try{console.log(JSON.stringify(main()));}catch{console.log(JSON.stringify({ok:false}));process.exitCode=1;}
