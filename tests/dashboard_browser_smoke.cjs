'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const http=require('node:http');
const os=require('node:os');
const path=require('node:path');
const {spawn,spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
const out=path.join(root,'artifacts','dashboard-ui');
fs.mkdirSync(out,{recursive:true});

const slugs=[
 'saldo-de-empenhos-a-liquidar-mes-a-mes',
 'saldos-de-empenhos-do-exercicio-conta-contabil',
 'despesas-empenhadas-liquidadas-e-pagas-mes-lancamento',
 'restos-a-pagar-rap',
 'recolhimento-proprio-gru',
 'credito-disponivel-mes-lancamento',
 'provisionamentos'
];
const generated='2026-11-17T15:00:00-03:00';
const meta=(value)=>Object.fromEntries(Object.keys(value).map(key=>[key,{status:'ok',source:'totals'}]));
const values={
 'saldos-de-empenhos-do-exercicio-conta-contabil':{empenhado:50000,pago:20000,liquidado_a_pagar:10000},
 'despesas-empenhadas-liquidadas-e-pagas-mes-lancamento':{empenhado:50000,liquidado:30000,pago:20000},
 'restos-a-pagar-rap':{rap_pago:10000,rap_a_pagar:2000},
 'recolhimento-proprio-gru':{gru_arrecadada:2500},
 'credito-disponivel-mes-lancamento':{credito_disponivel:40000},
 'provisionamentos':{provisionado:100000}
};
const dates=['2026-01-01','2026-01-02','2026-07-02','2026-11-16','2026-11-17'];
const summaryDocs=Object.fromEntries(slugs.map(slug=>{
 const metrics=values[slug] || {};
 return [slug,{
  slug, title:slug, date:'17/11/2026',date_iso:'2026-11-17',
  metrics, metrics_meta:meta(metrics),
  metadata:{hash_conteudo:'test-hash',exercicio:2026},
  quality:{ok:true,issues:[],warnings:[]},totals:[],row_types:[],columns:[],
  series_data:{series:dates.map((date,index)=>{
   const seriesMetrics=Object.fromEntries(Object.entries(metrics).map(([metric,value])=>[
    metric,Number((value*(.6 + index*.1)).toFixed(2))
   ]));
   return {date:date.slice(8,10)+'/'+date.slice(5,7)+'/'+date.slice(0,4),
    date_iso:date,hash_conteudo:'test-hash',metrics:seriesMetrics,
    metrics_meta:meta(seriesMetrics),metrics_quality:{ok:true}};
  })}
 }];
}));
const index={schema_version:'1.6',search_version:'1',generated_at:generated,reports:slugs.map(slug=>({
 slug,title:slug,date:'17/11/2026',date_iso:'2026-11-17',
 html_path:slug+'.html',json_path:'data/reports/'+slug+'.json',
 series_path:'data/series/'+slug+'.json',
 metadata:{periodicidade:'diaria',status:'atualizado',idade_dias:0,limite_dias:3,hash_conteudo:'test-hash'},
 quality:{ok:true,issues:[],warnings:[]}
}))};
const summary={schema_version:'1.6',generated_at:generated,summary_version:'1',reports:summaryDocs};
const core={...summary,core_version:'1',reports:Object.fromEntries(slugs.map(slug=>{
 const doc=summaryDocs[slug];
 const points=slug==='restos-a-pagar-rap'?doc.series_data.series:doc.series_data.series.filter(p=>p.date_iso===doc.date_iso&&p.hash_conteudo===doc.metadata.hash_conteudo);
 return [slug,{...doc,series_data:{series:points}}];
}))};
const GRU_MONTHS=['JAN','FEV','MAR','ABR','MAI','JUN','JUL','AGO','SET','OUT','NOV'];
const GRU_AMOUNTS=[100,150,175,200,225,250,275,300,325,350,150]; // 2500; reconciliation independent of snapshots.
const GRU_NET_COLUMN='724210100 / = ARRECADACAO LIQUIDA POR COD DE RECOLHIMENTO / Movim. Líquido - R$ (Item Informação)';
const gruDocument={
 slug:'recolhimento-proprio-gru', date:'17/11/2026',date_iso:'2026-11-17',
 metadata:{exercicio:2026,hash_conteudo:'test-hash'},
 quality:{ok:true,issues:[],warnings:[]},
 metrics:{gru_arrecadada:2500},
 metrics_meta:{gru_arrecadada:{status:'ok',source:'totals'}},
 columns:['Cód. Recolhimento GRU','Cód. Recolhimento GRU (2)','Emissão - Mês','Emissão - Dia','Conta Contábil / Doc - Valor',GRU_NET_COLUMN],
 rows:GRU_MONTHS.map((month,index)=>({
  'Cód. Recolhimento GRU':index<4?'28832':index<8?'28812':'28808',
  'Cód. Recolhimento GRU (2)':index<4?'SERVICOS EDUCACIONAIS':index<8?'RECEITA DA PRODUCAO ANIMAL E DERIVADOS':'REC DE CONCES DIREITO REAL USO AREA PUBLICA',
  'Emissão - Mês':month+'/2026',
  'Emissão - Dia':'05/'+String(index+1).padStart(2,'0')+'/2026',
  'Conta Contábil / Doc - Valor':String(GRU_AMOUNTS[index]).replace('.',','),
  [GRU_NET_COLUMN]:GRU_AMOUNTS[index].toFixed(2).replace('.',',')
 }))
};


const ND_S1='622920101 / = EMPENHOS A LIQUIDAR / Saldo - R$ (Conta Contábil)';
const ND_S2='622920103 / = EMPENHOS LIQUIDADOS A PAGAR / Saldo - R$ (Conta Contábil)';
const ND_S3='622920104 / = EMPENHOS PAGOS / Saldo - R$ (Conta Contábil)';
const ndDocument={
 slug:'saldos-de-empenhos-do-exercicio-conta-contabil',
 date:'16/11/2026',date_iso:'2026-11-16',
 metadata:{exercicio:2026,hash_conteudo:'test-hash'},
 quality:{ok:true,issues:[],warnings:[]},
 metrics:{saldo_a_liquidar:1050.50,liquidado_a_pagar:50,pago:1600},
 metrics_meta:{
  saldo_a_liquidar:{status:'ok',source:'totals',fallback:false},
  liquidado_a_pagar:{status:'ok',source:'totals',fallback:false},
  pago:{status:'ok',source:'totals',fallback:false}
 },
 columns:['Natureza Despesa Detalhada (2)','NE CCor','Conta Contábil / NE CCor - Valor',ND_S1,ND_S2,ND_S3],
 rows:[
  { 'Natureza Despesa Detalhada (2)':'BOLSAS DE ESTUDO NO PAIS','NE CCor':'NE0001',
    'Conta Contábil / NE CCor - Valor':'1.200,00',
    [ND_S1]:'600,00',[ND_S2]:'0,00',[ND_S3]:'600,00' },
  { 'Natureza Despesa Detalhada (2)':'BOLSAS DE ESTUDO NO PAIS','NE CCor':'NE0002',
    'Conta Contábil / NE CCor - Valor':'300,50',
    [ND_S1]:'150,50',[ND_S2]:'50,00',[ND_S3]:'100,00' },
  { 'Natureza Despesa Detalhada (2)':'DIARIAS NO PAIS','NE CCor':'NE0003',
    'Conta Contábil / NE CCor - Valor':'800,00',
    [ND_S1]:'300,00',[ND_S2]:'0,00',[ND_S3]:'500,00' },
  { 'Natureza Despesa Detalhada (2)':'SERVICOS DE LIMPEZA','NE CCor':'NE0004',
    'Conta Contábil / NE CCor - Valor':'400,00',
    [ND_S1]:'0,00',[ND_S2]:'0,00',[ND_S3]:'400,00' }
 ]
};

// The mock includes two detailed codes under a single general nature.
ndDocument.columns.unshift('Natureza Despesa','Natureza Despesa Detalhada');
ndDocument.rows.forEach((row,index)=>{
 const isGrant=index<2;
 row['Natureza Despesa']=isGrant ? 'AUXILIO FINANCEIRO A ESTUDANTES'
   : index===2 ? 'DIARIAS - PESSOAL CIVIL' : 'OUTROS SERVICOS DE TERCEIROS - PESSOA JURIDICA';
 row['Natureza Despesa Detalhada']=['33901801','33901899','33901414','33903978'][index];
});

const provisionValueCol='Saldo - Moeda Origem (Item Informação)';
const provisionDocument={
  slug:'provisionamentos', date:'17/11/2026',date_iso:'2026-11-17',
  metadata:{exercicio:2026,hash_conteudo:'test-hash'},
  quality:{ok:true,issues:[],warnings:[]},
  metrics:{provisionado:100000},
  metrics_meta:{provisionado:{status:'ok',source:'totals',fallback:false}},
  columns:['Ação Governo','Grupo Despesa / 3','Grupo Despesa / OUTRAS DESPESAS CORRENTES',provisionValueCol],
  rows:[
    {'Ação Governo':'FUNCIONAMENTO','Grupo Despesa / 3':'3',
     'Grupo Despesa / OUTRAS DESPESAS CORRENTES':'OUTRAS DESPESAS CORRENTES',
     [provisionValueCol]:'90.000,00'},
    {'Ação Governo':'INVESTIMENTOS','Grupo Despesa / 3':'4',
     'Grupo Despesa / OUTRAS DESPESAS CORRENTES':'INVESTIMENTOS',
     [provisionValueCol]:'10.000,00'}
  ],
  totals:[
    {label:'FUNCIONAMENTO', values:{[provisionValueCol]:90000}},
    {label:'INVESTIMENTOS', values:{[provisionValueCol]:10000}},
    {label:'Total', values:{[provisionValueCol]:100000}}
  ]
};

const server=http.createServer((req,res)=>{
 let pathname;
 try{pathname=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname);}
 catch{res.writeHead(400).end();return;}
 const json={
  '/data/index.json':index,
  '/data/dashboard-summary.json':summary,
  '/data/dashboard-core.json':core,
  '/data/report-definitions.json':{reports:{}},
  '/data/search-index.json':{schema_version:'1.6',search_version:'1',documents:index.reports.map((report,i)=>({
    slug:report.slug,date_iso:report.date_iso,html_path:report.html_path,json_path:report.json_path,
    hash_conteudo:report.metadata.hash_conteudo,text:i===0?'palavra exclusiva do conteúdo':'outro texto'
  }))},
  '/data/reports/recolhimento-proprio-gru.json':gruDocument,
  '/data/reports/provisionamentos.json':provisionDocument,
  '/data/reports/saldos-de-empenhos-do-exercicio-conta-contabil.json':ndDocument
 };
 if(Object.hasOwn(json,pathname)){
  res.writeHead(200,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'});
  res.end(JSON.stringify(json[pathname]));return;
 }
 const file=path.resolve(root,'.'+pathname);
 if(!file.startsWith(root+path.sep)||!fs.existsSync(file)||!fs.statSync(file).isFile()){
  res.writeHead(404).end('Not found');return;
 }
 let contents=fs.readFileSync(file);
 if(pathname==='/dashboard.html') contents=Buffer.from(contents.toString('utf8')
  .replace('<head>', '<head><script>(function(){window.__dashboardFetchCalls=[];const original=window.fetch.bind(window);window.fetch=(url,...args)=>{window.__dashboardFetchCalls.push(typeof url==="string"?url:url.url);return original(url,...args);};}());</script>')
  .replace('</body>','<script src="/tests/dashboard_smoke_browser.js"></script></body>'));
 const mime=file.endsWith('.js')?'text/javascript':file.endsWith('.css')?'text/css':'text/html';
 res.writeHead(200,{'Content-Type':mime+'; charset=utf-8'}).end(contents);
});
function chromeBinary(){
 for(const candidate of [process.env.CHROME_BIN,'google-chrome','google-chrome-stable','chromium'].filter(Boolean)){
  if(spawnSync(candidate,['--version'],{encoding:'utf8',timeout:4000}).status===0)return candidate;
 }
 throw Error('Chrome/Chromium nao encontrado');
}
async function launch(chrome,url,label,size){
 const profile=fs.mkdtempSync(path.join(os.tmpdir(),'ebh-dashboard-'));
 const screenshot=path.join(out,label+'.png');
 const args=['--headless=new','--no-sandbox','--disable-gpu','--disable-dev-shm-usage',
  '--disable-background-networking','--disable-extensions','--hide-scrollbars',
  '--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=12000',
  '--screenshot='+screenshot,'--dump-dom',url];
 const result=await new Promise((resolve,reject)=>{
  const child=spawn(chrome,args,{stdio:['ignore','pipe','pipe']});
  let stdout='',stderr='';
  const timer=setTimeout(()=>child.kill('SIGKILL'),30000);
  child.stdout.on('data',data=>{stdout+=data.toString('utf8')});
  child.stderr.on('data',data=>{stderr+=data.toString('utf8')});
  child.on('error',reject);
  child.on('close',code=>{clearTimeout(timer);resolve({code,stdout,stderr})});
 });
 fs.rmSync(profile,{recursive:true,force:true});
 assert.equal(result.code,0,label+': navegador '+result.stderr.slice(-500));
 const match=result.stdout.match(/data-dashboard-qa="([^"]+)"/);
 assert.ok(match,label+': medicao de dashboard ausente');
 const checks=JSON.parse(decodeURIComponent(match[1]));
 console.log(label+': '+JSON.stringify(checks));
 assert.deepEqual(Object.entries(checks).filter(([,good])=>good!==true).map(([name])=>name),[],label+': falhas');
 assert.ok(fs.statSync(screenshot).size>5000,label+': captura nao criada');
 console.log(label+': '+Object.keys(checks).length+' verificacoes aprovadas');
}
async function main(){
 const chrome=chromeBinary();
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const url='http://127.0.0.1:'+server.address().port+'/dashboard.html';
 try{
  await launch(chrome,url,'desktop','1440,1500');
  await launch(chrome,url,'mobile','440,2300');
 }finally{await new Promise(resolve=>server.close(resolve));}
}
main().catch(e=>{console.error(e);process.exitCode=1});
