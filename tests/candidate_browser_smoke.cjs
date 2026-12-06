'use strict';

// Test real staged data on a loopback-only server. Never persist screenshots,
// DOM dumps, CSV files, console content, identifiers or financial values.
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const os = require('node:os');
const {spawn,spawnSync} = require('node:child_process');

const site = path.resolve(process.argv[2] || '');
const index = JSON.parse(fs.readFileSync(path.join(site,'data/index.json'),'utf8'));
const summary = JSON.parse(fs.readFileSync(path.join(site,'data/dashboard-summary.json'),'utf8'));
const viewerEntry = index.reports.find(r=>r.slug==='suprimento-de-fundos-liquidacoes-e-pagamentos');
if(!viewerEntry) throw new Error('Required pilot viewer report unavailable');
const viewerDoc = JSON.parse(fs.readFileSync(path.join(site,viewerEntry.json_path),'utf8'));
const accessSlug=process.argv[3]==='--access-page'?process.argv[4]:null;
const accessEntry=accessSlug?index.reports.find(r=>r.slug===accessSlug):null;
if(accessSlug&&(!accessEntry||!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(accessSlug)))throw new Error('Invalid access page sample');
const historyPath=process.argv[3]==='--history-snapshot'?process.argv[4]:null;
if(historyPath&&(!/^data\/snapshots\/[a-z0-9]+(?:-[a-z0-9]+)*\/\d{4}-\d{2}-\d{2}-[a-f0-9]{12}\.json$/.test(historyPath)
  ||index.publication?.profile!=='historical_candidate'))throw new Error('Invalid history sample');
const historyDoc=historyPath?JSON.parse(fs.readFileSync(path.join(site,historyPath),'utf8')):null;
const unavailable=doc=>doc?.publication_source?.source_html_available===false;
const historyExpected=historyDoc?{jsonPath:historyPath,htmlPath:historyDoc.html_path,
  unavailable:unavailable(historyDoc),rows:historyDoc.rows.length,date:historyDoc.date_iso.split('-').reverse().join('/'),
  selected:index.history_count,retained:index.archive_history_count}:null;
const expectations = {
  reportCount:index.reports.length,
  unavailablePaths:index.reports.filter(unavailable).map(r=>r.html_path),
  history:historyExpected,
  corePresent:fs.existsSync(path.join(site,'data/dashboard-core.json')),
  searchTerm:viewerEntry.slug,
  kpis:{
    budgetBase:summary.reports.provisionamentos?.metrics?.provisionado,
    creditAvailable:summary.reports['credito-disponivel-mes-lancamento']?.metrics?.credito_disponivel,
    rapTotal:summary.reports['restos-a-pagar-rap']?.metrics?.rap_a_pagar,
    gruCollected:summary.reports['recolhimento-proprio-gru']?.metrics?.gru_arrecadada
  },
  viewer:{jsonPath:viewerEntry.json_path,htmlPath:viewerEntry.html_path,unavailable:unavailable(viewerDoc),rows:viewerDoc.rows.length}
};

function browserCheck(expect, mode) {
  async function verify(){
    const qa={};
    const el=id=>document.getElementById(id);
    const wait=async(predicate,label)=>{
      for(let n=0;n<120;n++){
        if(predicate())return true;
        await new Promise(resolve=>setTimeout(resolve,40));
      }
      qa['timeout_'+label]=false;
      throw new Error('check did not settle');
    };
    const countLinks=()=>document.querySelectorAll('#rows a[href^="report-viewer.html?report="]').length;
    const requestCount=filename=>(window.__pilotRequests||[]).filter(url=>{
      try{return new URL(url,location.href).pathname.endsWith(filename);}catch{return false;}
    }).length;
    const money=value=>Number.isFinite(value)?value.toLocaleString('pt-BR',{style:'currency',currency:'BRL'}):'-';
    const normalizeSpace=s=>String(s||'').replace(/\s+/g,' ').trim();
    const validCpf=raw=>{
      const d=raw.replace(/\D/g,'');
      if(d.length!==11||/^(\d)\1{10}$/.test(d))return false;
      for(const size of [9,10]){
        let sum=0;
        for(let i=0;i<size;i++)sum+=Number(d[i])*(size+1-i);
        let c=sum*10%11;if(c===10)c=0;
        if(c!==Number(d[size]))return false;
      }
      return true;
    };
    try{
      if(mode==='dashboard'){
        await wait(()=>countLinks()===expect.reportCount && Object.keys(expect.kpis).every(id=>normalizeSpace(el(id)?.textContent)===normalizeSpace(money(expect.kpis[id]))),'dashboard');
        qa.catalogComplete=countLinks()===expect.reportCount;
        if(expect.unavailablePaths.length){
          const links=[...document.querySelectorAll('#rows a')];
          qa.dashboardSourceRepresentation=expect.unavailablePaths.every(path=>links.some(a=>
            a.getAttribute('href')===path&&a.textContent==='Disponibilidade da fonte'&&a.title.includes('indisponível')))
            &&!links.some(a=>a.getAttribute('href')?.startsWith('data/views/'));
        }
        qa.currentKpisMatch=Object.keys(expect.kpis).every(id=>Number.isFinite(expect.kpis[id]) && normalizeSpace(el(id)?.textContent)===normalizeSpace(money(expect.kpis[id])));
        qa.initialSearchDoesNotFetchText=requestCount('/data/search-index.json')===0;
        qa.expectedInitialFinancialPayload=expect.corePresent
          ? requestCount('/data/dashboard-core.json')===1&&requestCount('/data/dashboard-summary.json')===0
          : requestCount('/data/dashboard-summary.json')===1;
        qa.overviewStartsWithoutDetails=['provisionamentos','recolhimento-proprio-gru','saldos-de-empenhos-do-exercicio-conta-contabil'].every(s=>requestCount('/data/reports/'+s+'.json')===0);
        for(const [tab,selector,slug] of [
          ['Provision','#provisionCompositionChart .provision-donut','provisionamentos'],
          ['Execution','#ndCommitmentsChart .nd-treemap','saldos-de-empenhos-do-exercicio-conta-contabil'],
          ['Revenue','#gruCodesChart .gru-treemap','recolhimento-proprio-gru']
        ]){
          el('dashboardTab'+tab).click();
          await wait(()=>!!document.querySelector(selector),'chart_'+tab);
          qa['rendered_'+tab]=!!document.querySelector(selector);
          qa['single_fetch_'+tab]=requestCount('/data/reports/'+slug+'.json')===1;
        }
        el('dashboardTabOverview').click();
        const search=el('search');
        search.value=expect.searchTerm;
        search.dispatchEvent(new Event('input',{bubbles:true}));
        const mode=el('searchMode');
        await wait(()=>countLinks()>0&&countLinks()<expect.reportCount,'metadata_search');
        qa.metadataSearchWithoutText=mode.value==='metadata'&&requestCount('/data/search-index.json')===0;
        mode.value='content';
        mode.dispatchEvent(new Event('change',{bubbles:true}));
        await wait(()=>requestCount('/data/search-index.json')===1&&!el('exportCsv').disabled
          &&countLinks()>0&&countLinks()<expect.reportCount,'content_search');
        qa.searchLoadedOnce=requestCount('/data/search-index.json')===1;
        mode.value='metadata';
        mode.dispatchEvent(new Event('change',{bubbles:true}));
        mode.value='content';
        mode.dispatchEvent(new Event('change',{bubbles:true}));
        qa.contentSearchReusesCache=requestCount('/data/search-index.json')===1&&!el('exportCsv').disabled;
        search.value='';
        search.dispatchEvent(new Event('input',{bubbles:true}));
        await wait(()=>countLinks()===expect.reportCount,'clear_search');
        qa.searchClears=countLinks()===expect.reportCount;
        qa.overviewRestored=el('dashboardTabOverview').getAttribute('aria-selected')==='true';
        qa.noHorizontalOverflow=document.documentElement.scrollWidth<=innerWidth+5;
      }else if(mode==='catalog'){
        qa.catalogMarker=document.documentElement.dataset.pilotHistoricalCatalog==='1';
        qa.catalogCurrentCoverage=document.querySelectorAll('[data-current-row]').length===expect.reportCount;
        qa.catalogSelectedCoverage=document.querySelectorAll('[data-history-row]').length===expect.history.selected;
        qa.catalogCounts=el('catalogSelected').textContent===String(expect.history.selected)
          &&el('catalogRetained').textContent===String(expect.history.retained)
          &&el('catalogOmitted').textContent===String(expect.history.retained-expect.history.selected);
        const href='report-viewer.html?report='+encodeURIComponent(expect.history.jsonPath);
        const anchor=[...document.querySelectorAll('[data-history-row] a')].find(a=>a.getAttribute('href')===href);
        const group=anchor?.closest('details');
        qa.catalogSampleLink=Boolean(anchor&&group);
        if(group&&!group.open)group.querySelector('summary').click();
        qa.catalogExpandable=Boolean(group?.open);
        anchor?.focus();
        qa.catalogKeyboardFocus=document.activeElement===anchor;
        qa.catalogNoEmbeddedSource=!document.querySelector('iframe,object,embed,form');
        qa.catalogNoAutomaticHistoryLoad=(window.__pilotRequests||[]).every(url=>!String(url).includes('/emails/')&&!String(url).includes('/data/snapshots/'));
        qa.catalogNoHorizontalOverflow=document.documentElement.scrollWidth<=innerWidth+5;
      }else if(mode==='history-viewer'){
        await wait(()=>el('meta')?.textContent.includes('Linhas: '+expect.history.rows)
          &&!!document.querySelector('#table tbody tr:not(.empty-row)')
          &&!el('pageInfo')?.textContent.includes('Carregando'),'history_viewer');
        qa.historyRowsVerified=expect.history.rows>0&&el('meta').textContent.includes('Linhas: '+expect.history.rows);
        qa.historyDateVerified=el('meta').textContent.includes('Data informada: '+expect.history.date);
        qa.historyExactSnapshot=requestCount('/'+expect.history.jsonPath)===1
          &&requestCount('/data/reports/'+expect.history.jsonPath.split('/')[2]+'.json')===0;
        qa.historyLocalLinks=new URL(el('htmlLink').href).pathname==='/'+expect.history.htmlPath
          &&new URL(el('jsonLink').href).pathname==='/'+expect.history.jsonPath;
        if(expect.history.unavailable)qa.historySourceRepresentation=el('htmlLink').textContent==='Disponibilidade da fonte'&&el('meta').textContent.includes('visualização derivada separada');
        qa.historyBackToCatalog=!!document.querySelector('a[href="relatorios.html"]');
        qa.historyNoAutomaticSourceLoad=(window.__pilotRequests||[]).every(url=>!String(url).includes('/emails/'));
      }else if(mode==='access'){
        const link=id=>el(id)?.getAttribute('href');
        qa.accessPageMarker=document.documentElement.dataset.pilotAccessPage==='1';
        qa.accessTitleVisible=Boolean(document.querySelector('main h1')?.textContent.trim());
        qa.accessDateExact=document.querySelector('time')?.dateTime===expect.access.date;
        qa.accessSourceLink=link('access-source')===expect.access.htmlPath;
        qa.accessViewerLink=link('access-viewer')==='report-viewer.html?report='+encodeURIComponent(expect.access.jsonPath);
        qa.accessNavigation=link('access-catalog')==='relatorios.html'&&link('access-dashboard')==='dashboard.html';
        qa.accessNoEmbeddedSource=!document.querySelector('iframe,object,embed,form');
        qa.accessNoAutomaticSourceLoad=!(window.__pilotRequests||[]).some(url=>String(url).includes('/emails/'));
        el('access-viewer').focus();
        qa.accessKeyboardFocus=document.activeElement===el('access-viewer');
        qa.accessNoHorizontalOverflow=document.documentElement.scrollWidth<=innerWidth+5;
      }else{
        await wait(()=>el('meta')?.textContent.includes('Linhas: '+expect.viewer.rows) && !!document.querySelector('#table tbody tr') && !el('pageInfo')?.textContent.includes('Carregando'),'viewer');
        qa.viewerRowsVerified=expect.viewer.rows>0 && el('meta').textContent.includes('Linhas: '+expect.viewer.rows);
        qa.viewerLocalLinks=new URL(el('htmlLink').href).pathname==='/'+expect.viewer.htmlPath && new URL(el('jsonLink').href).pathname==='/'+expect.viewer.jsonPath;
        if(expect.viewer.unavailable)qa.viewerSourceRepresentation=el('htmlLink').textContent==='Disponibilidade da fonte'&&el('meta').textContent.includes('visualização derivada separada');
        qa.viewerTableRendered=!!document.querySelector('#table tbody tr:not(.empty-row)');
        if(!el('nextPage').disabled){
          const first=el('pageNumber').textContent;
          el('nextPage').click();
          await wait(()=>el('pageNumber').textContent!==first&&!el('pageInfo').textContent.includes('Carregando'),'next_page');
          el('previousPage').click();
          await wait(()=>el('pageNumber').textContent===first,'previous_page');
          qa.viewerPagination=true;
        }else qa.viewerPagination=expect.viewer.rows<=50;
        let csvBlob=null;
        const original=URL.createObjectURL.bind(URL);
        URL.createObjectURL=blob=>{csvBlob=blob;return original(blob);};
        const originalClick=HTMLAnchorElement.prototype.click;
        HTMLAnchorElement.prototype.click=function(){if(!this.href.startsWith('blob:'))return originalClick.call(this);};
        el('exportCsv').click();
        await wait(()=>csvBlob instanceof Blob,'csv');
        const csv=await csvBlob.text();
        qa.csvNonempty=csv.length>100&&csv.includes('\n');
        qa.csvNoRecognizedCpf=!(csv.match(/(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)/g)||[]).some(validCpf);
        HTMLAnchorElement.prototype.click=originalClick;
        URL.createObjectURL=original;
      }
      qa.noUncaughtErrors=(window.__pilotErrors||0)===0;
    }catch{
      qa.completedWithoutException=false;
    }
    document.documentElement.dataset.pilotQa=encodeURIComponent(JSON.stringify(qa));
  }
  setTimeout(verify,50);
}

const boot='<script>(function(){window.__pilotRequests=[];window.__pilotErrors=0;const original=window.fetch.bind(window);window.fetch=(url,...args)=>{window.__pilotRequests.push(typeof url==="string"?url:url.url);return original(url,...args);};window.addEventListener("error",()=>window.__pilotErrors++);window.addEventListener("unhandledrejection",()=>window.__pilotErrors++);}());</script>';
const server=http.createServer((req,res)=>{
  let requested;
  try{requested=decodeURIComponent(new URL(req.url,'http://127.0.0.1').pathname);}catch{res.writeHead(400).end();return;}
  // Never execute or serve an imported HTML source to this browser harness.
  if(requested.startsWith('/emails/')||requested.startsWith('/data/views/')){res.writeHead(403).end();return;}
  const local=path.resolve(site,'.'+requested);
  if(!local.startsWith(site+path.sep)||!fs.existsSync(local)||!fs.statSync(local).isFile()){
    res.writeHead(404).end();return;
  }
  let body=fs.readFileSync(local);
  const url=new URL(req.url,'http://127.0.0.1');
  const mode=requested==='/dashboard.html'?'dashboard':requested==='/report-viewer.html'?
    (historyPath&&url.searchParams.get('report')===historyPath?'history-viewer':'viewer'):
    historyPath&&requested==='/relatorios.html'?'catalog':
    accessEntry&&requested==='/'+accessEntry.slug+'.html'?'access':null;
  if(mode==='access'||mode==='catalog'){
    // Only this loopback test response permits one nonce-bearing QA script.
    // The staged file retains script-src 'none' and contains no scripts.
    const raw=body.toString('utf8');
    const marker=mode==='catalog'?'data-pilot-historical-catalog="1"':'data-pilot-access-page="1"';
    if(!raw.includes(marker)||!raw.includes("script-src 'none'")){
      res.writeHead(500).end();return;
    }
    const expected=mode==='catalog'?expectations:{access:{date:accessEntry.date_iso,htmlPath:accessEntry.html_path,jsonPath:accessEntry.json_path}};
    const script='<script nonce="pilotqa">('+browserCheck.toString()+')('+JSON.stringify(expected)+','+JSON.stringify(mode)+');</script>';
    const testBoot=boot.replace('<script>','<script nonce="pilotqa">');
    // Inject after the CSP meta element, not before it.
    body=Buffer.from(raw.replace("script-src 'none'","script-src 'nonce-pilotqa'")
      .replace('</head>',testBoot+'</head>').replace('</body>',script+'</body>'));
  }else if(mode){
    const script='<script>('+browserCheck.toString()+')('+JSON.stringify(expectations)+','+JSON.stringify(mode)+');</script>';
    body=Buffer.from(body.toString('utf8').replace('<head>','<head>'+boot).replace('</body>',script+'</body>'));
  }
  const ext=path.extname(local);
  const mime={'.js':'text/javascript','.css':'text/css','.json':'application/json','.html':'text/html'}[ext]||'application/octet-stream';
  res.writeHead(200,{'Content-Type':mime+'; charset=utf-8','Cache-Control':'no-store'}).end(body);
});

function chromeBinary(){
  for(const candidate of [process.env.CHROME_BIN,'google-chrome','google-chrome-stable','chromium'].filter(Boolean)){
    if(spawnSync(candidate,['--version'],{encoding:'utf8',timeout:4000}).status===0)return candidate;
  }
  throw Error('browser unavailable');
}
async function launch(chrome,url,name,size){
  const profile=fs.mkdtempSync(path.join(os.tmpdir(),'ebh-candidate-browser-'));
  try{
    const result=await new Promise((resolve,reject)=>{
      const args=['--headless=new','--no-sandbox','--disable-gpu','--disable-dev-shm-usage',
        '--disable-background-networking','--disable-extensions','--disable-sync','--no-first-run',
        '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
        '--user-data-dir='+profile,'--window-size='+size,'--virtual-time-budget=22000','--dump-dom',url];
      const child=spawn(chrome,args,{stdio:['ignore','pipe','ignore']});
      let stdout='';
      const timeout=setTimeout(()=>child.kill('SIGKILL'),45000);
      child.stdout.on('data',data=>{stdout+=data.toString('utf8');});
      child.on('error',reject);
      child.on('close',code=>{clearTimeout(timeout);resolve({code,stdout});});
    });
    const match=result.stdout.match(/data-pilot-qa="([^"]+)"/);
    if(result.code!==0||!match)return {name,passed:false,checks:0,failed:['browser_result_missing']};
    const qa=JSON.parse(decodeURIComponent(match[1]));
    const failed=Object.keys(qa).filter(key=>qa[key]!==true);
    return {name,passed:failed.length===0&&Object.keys(qa).length>0,checks:Object.keys(qa).length,failed};
  }finally{fs.rmSync(profile,{recursive:true,force:true});}
}
async function main(){
  const chrome=chromeBinary();
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const origin='http://127.0.0.1:'+server.address().port;
  const runs=[];
  try{
    for(const [name,size] of [['desktop','1440,1100'],['mobile','440,1800']]){
      runs.push(await launch(chrome,origin+'/dashboard.html','dashboard-'+name,size));
      runs.push(await launch(chrome,origin+'/report-viewer.html?report='+encodeURIComponent(viewerEntry.json_path),'viewer-'+name,size));
      if(accessEntry)runs.push(await launch(chrome,origin+'/'+accessEntry.slug+'.html','access-'+name,size));
      if(historyPath){
        runs.push(await launch(chrome,origin+'/relatorios.html','catalog-'+name,size));
        runs.push(await launch(chrome,origin+'/report-viewer.html?report='+encodeURIComponent(historyPath),'history-viewer-'+name,size));
      }
    }
  }finally{await new Promise(resolve=>server.close(resolve));}
  const passed=runs.every(run=>run.passed);
  console.log(JSON.stringify({passed,checks:runs.reduce((n,r)=>n+r.checks,0),runs}));
  return passed?0:1;
}
main().then(code=>{process.exitCode=code;}).catch(()=>{console.log(JSON.stringify({passed:false,checks:0,runs:[],error:'browser_harness_error'}));process.exitCode=1;});
