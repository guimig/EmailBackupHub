'use strict';

// Read-only regression tests: never access IMAP, Git, or generated HTML reports.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ROOT = path.resolve(__dirname, '..');

function fakeReport(slug, title, periodicidade = 'diaria') {
  return {
    slug, title, date: '17/11/2026', date_iso: '2026-11-17',
    html_path: slug + '.html', json_path: 'data/reports/' + slug + '.json',
    series_path: 'data/series/' + slug + '.json',
    metadata: { periodicidade, idade_dias: 0, status: 'atualizado', limite_dias: 1 },
    quality: { ok: true, issues: [], warnings: [] }
  };
}

function searchEntry(report, text) {
  return {slug:report.slug,date_iso:report.date_iso,json_path:report.json_path,html_path:report.html_path,
    hash_conteudo:report.metadata?.hash_conteudo,text};
}

function fixture() {
  const source = fs.readFileSync(path.join(ROOT, 'assets/js/dashboard.js'), 'utf8');
  const cut = source.indexOf("    byId('search').addEventListener('input',");
  assert.ok(cut > 0, 'Ponto de inicializacao alterado; atualizar o teste');
  const elements = new Map();
  const requests = [];
  const getElementById = id => {
    if (!elements.has(id)) {
      elements.set(id, {
        value: '', textContent: '', innerHTML: '',
        insertAdjacentHTML(_p, html) { this.innerHTML += html; }
      });
    }
    return elements.get(id);
  };
  const context = vm.createContext({
    document: { getElementById, documentElement: { dataset: {} } },
    window: { EmailBackupHubExercise: require('../assets/js/exercise-reference.js') },
    localStorage: { getItem: () => null, setItem: () => {} },
    console: { error() {}, warn() {} },
    EmailBackupHub: {
      reportDefinition: () => ({}),
      loadReportDefinitions: async () => ({})
    },
    fetch: async url => {
      requests.push(url);
      if (url === 'data/index.json') return { ok: true, json: async () => ({ reports: [fakeReport('novo-relatorio', 'Novo relatorio', 'semestral')] }) };
      if (url === 'data/search-index.json') return { ok: true, json: async () => ({ documents: [searchEntry(fakeReport('novo-relatorio','Novo relatorio'), 'palavra-exclusiva')] }) };
      throw new Error('Fetch inesperado: ' + url);
    }
  });
  // Use the real shared presentation helper; retain network-isolated definition stubs.
  vm.runInContext(fs.readFileSync(path.join(ROOT, 'assets/js/common.js'), 'utf8'), context);
  context.EmailBackupHub = {...context.window.EmailBackupHub, ...context.EmailBackupHub};
  vm.runInContext(source.slice(0, cut) + `
    globalThis.expose = {
      loadData, renderReportCatalog, handleSearchInput, handleSearchMode, latestFinancialDate, applyTheme,
      csvCell, reportFreshness, summarizeFreshness, sortValue, describeWorkflowRun, describeOperationalWorkflow, checkWorkflowHealth, renderFreshnessNotice, cachedReportSearchText, filteredReports,
      setDefinitions: definitions => { reportDefinitions = definitions; },
      setFinance: docs => { financialReports = docs; },
      setFinanceFunctions: (load, render) => { loadFinancialReports = load; renderFinancialSummary = render; },
      getSearchStatus: () => searchIndexState,
      getSearchPromise: () => searchIndexPromise,
      getReports: () => reports
    };
  `, context, { filename: 'dashboard.js' });
  return { api: context.expose, el: getElementById, requests, context };
}

function viewerCsv() {
  const source = fs.readFileSync(path.join(ROOT, 'assets/js/report-viewer.js'), 'utf8');
  const cut = source.indexOf("    byId('globalSearch').addEventListener('input',");
  assert.ok(cut > 0, 'Ponto de inicializacao do viewer alterado');
  // The viewer now injects its optional typed-filter helper into the browser global.
  // This stage-1 CSV harness does not exercise the helper itself.
  const context = vm.createContext({ window: { EmailBackupHubFilters: {} } });
  vm.runInContext(source.slice(0, cut) + ';globalThis.csv = csvCell;', context);
  return context.csv;
}

test('novo tipo de relatorio surge no catalogo sem codigo especifico e antes do financeiro', async () => {
  const { api, el, requests } = fixture();
  let resolveFinance;
  let painted = 0;
  api.setFinanceFunctions(
    () => new Promise(resolve => { resolveFinance = resolve; }),
    () => { painted++; }
  );
  await api.loadData();
  assert.match(el('rows').innerHTML, /Novo relatorio/);
  assert.match(el('periodicity').innerHTML, /semestral/);
  assert.deepEqual(requests, ['data/index.json']);
  assert.equal(painted, 0);
  resolveFinance();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(painted, 1);
});

test('catálogo preserva identidade, distingue fonte derivada e tolera common.js legado', () => {
  const { api, el, context } = fixture();
  const doc = {...fakeReport('sintetico', 'Sintetico'), displayTitle:'Sintetico', searchText:''};
  api.getReports().push(doc);
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML, /href="sintetico.html">HTML<\/a>/);
  doc.html_path = 'emails/sintetico/sintetico_17-11-2026.html';
  doc.publication_source = {
    source_html_available:false, source_path_representation:'unavailable_interstitial',
    passive_view_is_original:false, passive_view_path:'data/views/sintetico/sintetico_17-11-2026.html'
  };
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML, /Disponibilidade da fonte/);
  assert.match(el('rows').innerHTML, /href="emails\/sintetico\/sintetico_17-11-2026.html"/);
  assert.doesNotMatch(el('rows').innerHTML, /href="data\/views\//);
  delete context.EmailBackupHub.describeSource;
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML, />Fonte HTML<\/a>/);
});

test('filtragem nao recalcula financeiro e tema continua repintando os graficos', () => {
  const { api, el } = fixture();
  let painted = 0;
  api.setFinanceFunctions(async () => {}, () => { painted++; });
  api.getReports().push({ ...fakeReport('a', 'A'), displayTitle: 'A', searchText: '' });
  api.renderReportCatalog();
  el('periodicity').value = 'diaria';
  api.renderReportCatalog();
  assert.equal(painted, 0);
  api.setFinance({ a: { date_iso: '2026-11-17' } });
  api.applyTheme('dark');
  assert.equal(painted, 1);
});

test('busca detalhada carrega uma unica vez somente apos digitacao', async () => {
  const { api, el, requests } = fixture();
  api.getReports().push({ ...fakeReport('novo-relatorio', 'Novo relatorio'), displayTitle: 'Novo relatorio', searchText: '' });
  assert.equal(api.getSearchStatus(), 'idle');
  el('search').value = 'palavra-exclusiva';
  api.handleSearchInput();
  assert.equal(requests.length, 0);
  assert.doesNotMatch(el('rows').innerHTML, /Novo relatorio/);
  el('searchMode').value = 'content';
  api.handleSearchMode();
  api.handleSearchInput();
  assert.equal(el('exportCsv').disabled, true);
  assert.equal(requests.filter(x => x === 'data/search-index.json').length, 1);
  await api.getSearchPromise();
  assert.equal(api.getSearchStatus(), 'ready');
  assert.equal(el('exportCsv').disabled, false);
  assert.match(el('rows').innerHTML, /Novo relatorio/);
  assert.match(el('catalogSearchStatus').textContent, /legado/);
  el('searchMode').value = 'metadata';
  api.handleSearchMode();
  assert.doesNotMatch(el('rows').innerHTML, /Novo relatorio/);
  assert.equal(requests.length, 1);
});

test('erro de rede na busca mantem resultados por metadados', async () => {
  const { api, el, context } = fixture();
  api.getReports().push({ ...fakeReport('novo-relatorio', 'Novo relatorio'), displayTitle: 'Novo relatorio', searchText: '' });
  context.fetch = async () => { throw new Error('offline'); };
  el('search').value = 'novo';
  el('searchMode').value = 'content';
  api.handleSearchMode();
  await api.getSearchPromise();
  assert.equal(api.getSearchStatus(), 'error');
  assert.match(el('catalogSearchStatus').textContent, /indisponível/);
  assert.match(el('rows').innerHTML, /Novo relatorio/);
  assert.equal(el('exportCsv').disabled,true);
  el('searchMode').value='metadata';
  api.handleSearchMode();
  assert.equal(el('exportCsv').disabled,false);
});

test('data de relatorio mais recente respeita cronologia ISO', () => {
  const { api } = fixture();
  api.setFinance({ a: { date_iso: '2026-10-31' }, b: { date_iso: '2026-11-02' } });
  assert.equal(api.latestFinancialDate(), 'Último relatório: 02/11/2026');
});

test('exportacoes CSV conservam zero, numeros negativos e neutralizam formulas', () => {
  const { api } = fixture();
  for (const csvCell of [api.csvCell, viewerCsv()]) {
    assert.equal(csvCell(0), '"0"');
    assert.equal(csvCell('=1+1'), '"\'=1+1"');
    assert.equal(csvCell('@exec'), '"\'@exec"');
    assert.equal(csvCell(-25), '"-25"');
    assert.equal(csvCell('texto "com aspas"'), '"texto ""com aspas"""');
  }
});

test('a pagina legada e pipeline nao sao alterados por esta suite', () => {
  for (const file of ['relatorios.html', 'main.py', 'email_processor.py', 'html_generator.py', 'data_generator.py']) {
    assert.ok(fs.existsSync(path.join(ROOT, file)), file);
  }
});

test('atualidade utiliza a data civil de Brasília e ignora status e idade congelados', () => {
  const { api } = fixture();
  const report = {...fakeReport('a', 'A'), date_iso:'2026-11-28'};
  const at = new Date('2026-12-02T02:59:59Z'); // 01/12 in Brasília
  const before = api.reportFreshness(report, at);
  assert.equal(before.age, 3);
  assert.equal(before.status, 'desatualizado');
  const after = api.reportFreshness(report, new Date('2026-12-02T03:00:00Z'));
  assert.equal(after.age, 4);
  assert.equal(after.limit, 1);
});

test('tolerância de segunda-feira não permanece congelada nos dias seguintes', () => {
  const {api} = fixture();
  const report = {...fakeReport('a', 'A'), date_iso:'2026-11-28',
    metadata:{periodicidade:'diaria',status:'atualizado',idade_dias:2,limite_dias:2}};
  const monday = api.reportFreshness(report, new Date('2026-11-30T12:00:00Z'));
  assert.equal(monday.limit, 2);
  assert.equal(monday.status, 'atualizado');
  const tuesday = api.reportFreshness(report, new Date('2026-12-01T12:00:00Z'));
  assert.equal(tuesday.limit, 1);
  assert.equal(tuesday.status, 'desatualizado');
});

test('relatórios mensais, históricos, limites configurados e datas inválidas são distintos', () => {
  const {api} = fixture();
  const now = new Date('2026-12-02T12:00:00Z');
  const monthly = {...fakeReport('m','M','mensal'),date_iso:'2026-11-01'};
  assert.equal(api.reportFreshness(monthly, now).status, 'atualizado');
  assert.equal(api.reportFreshness({...monthly,date_iso:'2026-10-01'},now).status,'desatualizado');
  const historical = {...fakeReport('h','H','historico'), date_iso:'2024-01-01'};
  assert.equal(api.reportFreshness(historical,now).status,'historico');
  assert.equal(api.reportFreshness(historical,now).limit,null);
  for (const date_iso of ['2026-02-30','2026-12-03','invalid','']) {
    const result = api.reportFreshness({...monthly,date_iso},now);
    assert.equal(result.status,'indisponivel');
    assert.equal(result.age,null);
  }
  assert.equal(api.reportFreshness({...monthly,date_iso:undefined,date:'01/11/2026'},now).age,31);
  api.setDefinitions({m:{periodicidade:'mensal',limite_dias:20}});
  assert.equal(api.reportFreshness(monthly,now).status,'desatualizado');
});

test('catálogo, filtro e ordenação não utilizam a classificação congelada', () => {
  const {api,el} = fixture();
  const old = {...fakeReport('old','Antigo'), date_iso:'2020-01-01', displayTitle:'Antigo', searchText:''};
  api.getReports().push(old);
  api.renderReportCatalog();
  assert.equal(el('staleReports').textContent,1);
  assert.equal(el('updatedReports').textContent,0);
  assert.equal(api.sortValue(old,'status'),'desatualizado');
  assert.ok(api.sortValue(old,'idade_dias') > 0);
  assert.match(el('financeFreshnessNotice').textContent,/fora da periodicidade/);
  el('status').value='atualizado';
  api.renderReportCatalog();
  assert.doesNotMatch(el('rows').innerHTML,/Antigo/);
  el('status').value='desatualizado';
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML,/Antigo/);
});

test('consulta de saúde é voluntária, independente dos dados e não mascara falha de rede', async () => {
  const {api,el,requests,context} = fixture();
  assert.equal(requests.length,0);
  const urls=[];
  context.fetch=async url=>{
    urls.push(url);
    if (url.includes('email_processor.yml')) return {ok:true,json:async()=>({workflow_runs:[{head_branch:'main',event:'schedule',status:'completed',conclusion:'failure',created_at:'2026-12-02T11:00:00Z',updated_at:'2026-12-02T12:00:00Z'}]})};
    return {ok:false,status:403};
  };
  await api.checkWorkflowHealth();
  assert.equal(urls.length,2);
  assert.ok(urls.every(url=>url.includes('branch=main&per_page=10')));
  assert.match(el('workflowCheckResult').textContent,/Coleta de e-mails: Falha/);
  assert.match(el('workflowCheckResult').textContent,/Retenção: estado não verificável/);
  assert.equal(el('workflowCheckButton').disabled,false);
  assert.match(api.describeWorkflowRun({status:'queued'}),/aguardando/);
  assert.equal(api.describeWorkflowRun(null),'Sem execução verificável');
});

test('search normalizes once per report version and releases the original detail text', async () => {
  const {api,el,context} = fixture();
  const report = {...fakeReport('a','Ação'),displayTitle:'Ação',searchText:''};
  api.getReports().push(report);
  el('search').value = 'acao';
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML,/Ação/);
  context.fetch = async () => ({ok:true,json:async()=>({documents:[searchEntry(report,'Emissão ÚNICA')]})});
  el('search').value = 'emissao unica';
  el('searchMode').value = 'content';
  api.handleSearchMode();
  await api.getSearchPromise();
  assert.match(el('rows').innerHTML,/Ação/);
  assert.equal(report.searchText,'');
  const cached = report.normalizedSearchText;
  assert.match(cached,/emissao unica/);
  el('search').value = 'unica';
  api.handleSearchInput();
  assert.equal(report.normalizedSearchText,cached);
  assert.match(el('rows').innerHTML,/Ação/);
});

test('catalog exercise scope filters list without fetching historical data or recalculating finance', () => {
  const {api,el,requests} = fixture();
  let painted = 0;
  api.setFinanceFunctions(async () => {}, () => { painted++; });
  const indicated = {...fakeReport('closing','Fechamento 2026'),displayTitle:'Fechamento 2026',searchText:'',date_iso:'2027-01-03'};
  indicated.metadata = {...indicated.metadata,exercicio:2026,
    exercise_reference:{status:'indicated',year:2026,source:'column_periods',evidence_years:[2026]}};
  const uncertain = {...fakeReport('uncertain','Fonte sem referência'),displayTitle:'Fonte sem referência',searchText:''};
  uncertain.metadata = {...uncertain.metadata,exercicio:2026};
  api.getReports().push(indicated,uncertain);
  el('exerciseScope').value='year:2026';
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML,/Fechamento 2026/);
  assert.doesNotMatch(el('rows').innerHTML,/Fonte sem referência/);
  el('exerciseScope').value='unconfirmed';
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML,/Fonte sem referência/);
  assert.doesNotMatch(el('rows').innerHTML,/Fechamento 2026/);
  assert.equal(painted,0);
  assert.deepEqual(requests,[]);
});

test('B2: atualidade recorrente exclui históricos e explicita ausência de evidência', () => {
  const {api} = fixture();
  const now = new Date('2026-12-02T12:00:00Z');
  const current = {...fakeReport('a','A'),date_iso:'2026-12-02'};
  const stale = {...fakeReport('b','B'),date_iso:'2026-10-31'};
  const history = {...fakeReport('h','H','historico'),date_iso:'2024-01-01'};
  const undatedHistory = {...history,slug:'h2',date_iso:'invalid'};
  const unknown = {...current,slug:'u',date_iso:'invalid'};
  const noSchedule = {...current,slug:'n',metadata:{limite_dias:null}};
  const custom = {...current,slug:'c',metadata:{periodicidade:'semestral',limite_dias:180}};
  const result = api.summarizeFreshness([current,stale,history,undatedHistory,unknown,noSchedule,custom],now);
  assert.deepEqual({...result},{total:7,historical:2,historicalUnknown:1,recurring:4,updated:2,stale:1,unknown:1,unclassified:1});
  assert.equal(api.reportFreshness(noSchedule,now).status,'indisponivel');
  assert.equal(api.reportFreshness(undatedHistory,now).status,'indisponivel');
  api.setDefinitions({a:{periodicidade:'historico'}});
  assert.equal(api.reportFreshness(current,now).status,'historico');
  assert.equal(api.summarizeFreshness([current],now).recurring,0);
  assert.equal(api.summarizeFreshness([],now).total,0);
});

test('B2: catálogo mostra históricos em estado próprio e não no contador de atualizados', () => {
  const {api,el} = fixture();
  const h = {...fakeReport('hist','Historico','historico'),date_iso:'2024-01-01',displayTitle:'Historico',searchText:''};
  const old = {...fakeReport('old','Antigo'),date_iso:'2020-01-01',displayTitle:'Antigo',searchText:''};
  api.getReports().push(h,old);
  api.renderReportCatalog();
  assert.equal(el('totalReports').textContent,2);
  assert.equal(el('updatedReports').textContent,0);
  assert.equal(el('staleReports').textContent,1);
  assert.equal(el('historicalReports').textContent,'Históricos: 1');
  assert.equal(el('recurringReports').textContent,'atualizados de 1 recorrente');
  assert.match(el('rows').innerHTML,/histórico \(sem prazo\)/);
  el('status').value='atualizado';
  api.renderReportCatalog();
  assert.doesNotMatch(el('rows').innerHTML,/Historico/);
  el('status').value='historico';
  api.renderReportCatalog();
  assert.match(el('rows').innerHTML,/Historico/);
  assert.doesNotMatch(el('rows').innerHTML,/Antigo/);
});

test('metadata searches match title, ISO date and slug without downloading content', () => {
  const {api,el,requests}=fixture();
  api.getReports().push({...fakeReport('teste-rap','Posição de RAP'),displayTitle:'Posição de RAP'});
  for(const term of ['posicao','2026-11-17','teste-rap']){
    el('search').value=term;
    api.handleSearchInput();
    assert.match(el('rows').innerHTML,/Posição de RAP/);
  }
  assert.deepEqual(requests,[]);
});

test('content search rejects duplicate, missing, stale or incompatible source identities', async () => {
  for(const kind of ['duplicate','missing','date','path','hash','version','type']){
    const {api,el,context}=fixture();
    const report={...fakeReport('test','Relatório'),displayTitle:'Relatório',
      metadata:{hash_conteudo:'expected',periodicidade:'diaria'}};
    api.getReports().push(report);
    let entry=searchEntry(report,'conteudo exclusivo');
    let data={search_version:'1',documents:[entry]};
    if(kind==='duplicate')data.documents.push({...entry});
    if(kind==='missing')data.documents=[];
    if(kind==='date')entry.date_iso='2026-11-16';
    if(kind==='path')entry.json_path='data/reports/other.json';
    if(kind==='hash')entry.hash_conteudo='other';
    if(kind==='version')data.search_version='2';
    if(kind==='type')entry.text=null;
    context.fetch=async()=>({ok:true,json:async()=>data});
    el('search').value='conteudo exclusivo';
    el('searchMode').value='content';
    api.handleSearchMode();
    await api.getSearchPromise();
    assert.equal(api.getSearchStatus(),'error',kind);
    assert.equal(report.normalizedSearchText,undefined,kind);
    assert.equal(el('exportCsv').disabled,true,kind);
  }
});

test('switching to metadata while a content request is pending keeps metadata results', async () => {
  const {api,el,context}=fixture();
  const report={...fakeReport('a','Relatório'),displayTitle:'Relatório',metadata:{hash_conteudo:'current'}};
  api.getReports().push(report);
  let resolve;
  context.fetch=()=>new Promise(r=>{resolve=r;});
  el('search').value='exclusivo';
  el('searchMode').value='content';
  api.handleSearchMode();
  el('searchMode').value='metadata';
  api.handleSearchMode();
  resolve({ok:true,json:async()=>({search_version:'1',documents:[searchEntry(report,'exclusivo')]})});
  await api.getSearchPromise();
  assert.equal(api.getSearchStatus(),'ready');
  assert.equal(api.filteredReports().length,0);
  assert.equal(el('exportCsv').disabled,false);
  el('searchMode').value='content';
  api.handleSearchMode();
  assert.equal(api.filteredReports().length,1);
  assert.equal(el('catalogSearchStatus').hidden,true);
});

test('operational health distinguishes run outcome, delay and previous success',()=>{
  const {api}=fixture();
  const now=new Date('2026-12-03T14:30:00Z');
  const policy={intervalHours:1,warningHours:3,events:['schedule','workflow_dispatch','push']};
  const run=(created,updated,conclusion='success',event='schedule',branch='main')=>({
    head_branch:branch,event,status:'completed',conclusion,created_at:created,updated_at:updated
  });
  const lastSuccess=run('2026-12-03T05:50:00Z','2026-12-03T06:00:00Z');
  const pr=run('2026-12-03T14:20:00Z','2026-12-03T14:25:00Z','success','pull_request');
  const otherBranch=run('2026-12-03T14:00:00Z','2026-12-03T14:10:00Z','success','schedule','feature');
  let result=api.describeOperationalWorkflow([pr,lastSuccess,otherBranch],policy,now);
  assert.match(result,/Sucesso/);
  assert.match(result,/8h 40min/);
  assert.match(result,/ATENÇÃO: intervalo acima de 3h/);
  assert.match(result,/último sucesso verificável há 8h 30min/);
  const failure=run('2026-12-03T14:00:00Z','2026-12-03T14:10:00Z','failure','workflow_dispatch');
  result=api.describeOperationalWorkflow([lastSuccess,failure],policy,now);
  assert.match(result,/^Falha/);
  assert.match(result,/último registro há 30min/);
  assert.doesNotMatch(result,/ATENÇÃO: intervalo acima/);
  assert.match(result,/último sucesso verificável há 8h 30min \(acima/);
  const success=run('2026-12-03T14:00:00Z','2026-12-03T14:15:00Z');
  result=api.describeOperationalWorkflow([success],policy,now);
  assert.match(result,/último sucesso verificável há 15min/);
  assert.doesNotMatch(result,/acima/);
});

test('operational health rejects unverifiable dates and does not infer success or schedule compliance',()=>{
  const {api}=fixture();
  const now=new Date('2026-12-03T14:30:00Z');
  const policy={intervalHours:24,warningHours:48,events:['schedule','workflow_dispatch']};
  const run={head_branch:'main',event:'schedule',status:'completed',conclusion:'success',
    created_at:'2026-12-03T14:00:00Z',updated_at:'2026-12-03T14:10:00Z'};
  assert.match(api.describeOperationalWorkflow(null,policy,now),/não verificável/);
  assert.match(api.describeOperationalWorkflow([{...run,event:'pull_request'}],policy,now),/Sem execução operacional/);
  assert.match(api.describeOperationalWorkflow([{...run,created_at:'2026-12-03T15:00:00Z'}],policy,now),/Sem execução operacional/);
  assert.match(api.describeOperationalWorkflow([{...run,updated_at:'invalid'}],policy,now),/sem sucesso verificável/);
  assert.match(api.describeOperationalWorkflow([{...run,created_at:'invalid'},run],policy,now),/sem horário verificável/);
  const queued={...run,status:'queued',conclusion:null};
  assert.match(api.describeOperationalWorkflow([queued],policy,now),/aguardando/);
  assert.match(api.describeOperationalWorkflow([queued],policy,now),/sem sucesso verificável/);
});
