'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(ROOT, 'assets/js/dashboard.js'), 'utf8');
const html = fs.readFileSync(path.join(ROOT, 'dashboard.html'), 'utf8');

function harness(startName, endName, helpers = {}) {
  const start = source.indexOf('    function ' + startName + '(');
  const end = source.indexOf('    function ' + endName + '(', start);
  assert.ok(start >= 0 && end > start, 'Expected functions are not found in dashboard.js');
  const elements = new Map();
  const byId = id => {
    if (!elements.has(id)) elements.set(id, { innerHTML: '', textContent: '' });
    return elements.get(id);
  };
  const valueOf = value => Number.isFinite(value?.value) ? value.value
    : Number.isFinite(value) ? value : null;
  const context = vm.createContext({
    byId,
    valueOf,
    isAvailable: value => Number.isFinite(valueOf(value)),
    formatMoney: value => {
      const n = valueOf(value);
      return n === null ? '-' : n.toLocaleString('pt-BR', {style:'currency', currency:'BRL'});
    },
    escapeHtml: value => String(value ?? '').replace(/[&<>"]/g, char => ({
      '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;'
    }[char])),
    chartSourceUrl: slug => 'report-viewer.html?report=data%2Freports%2F' + slug + '.json',
    unavailableChart: id => { byId(id).innerHTML = '<p class="chart-empty">Dados indisponíveis.</p>'; },
    setText: (id, value) => {byId(id).textContent = String(value);},
    ...helpers
  });
  vm.runInContext(source.slice(start, end), context);
  return { byId, context };
}

test('RAP panel shows exact basis: paid 10000, payable 2000, total 12000 and both rates', () => {
  const { byId, context } = harness('renderRapHistory', 'gruBreakdown');
  context.renderRapHistory('rapStackChart', {rapPaid:{value:10000},rapPayable:{value:2000}});
  const content = byId('rapStackChart').innerHTML;
  assert.match(content, /rap-composition-track/);
  assert.doesNotMatch(content, /rap-bars/);
  assert.match(content, /width:83\.333%/);
  assert.match(content, /width:16\.667%/);
  for(const amount of ['10.000','2.000','12.000','83,3','16,7']) {
    assert.ok(content.includes(amount), 'Missing value or rate: '+amount);
  }
  assert.match(content, /base dos percentuais/);
  assert.match(content, /Ver relatório ↗/);
});

test('RAP preserves valid zero percent, but does not divide by zero', () => {
  const {byId,context}=harness('renderRapHistory','gruBreakdown');
  context.renderRapHistory('rapStackChart',{rapPaid:0,rapPayable:2000});
  const validZero = byId('rapStackChart').innerHTML;
  assert.match(validZero,/width:0\.000%/);
  assert.match(validZero,/0,0%/);
  assert.match(validZero,/2\.000/);
  context.renderRapHistory('rapStackChart',{rapPaid:0,rapPayable:0});
  assert.match(byId('rapStackChart').innerHTML,/Não há total positivo/);
  assert.doesNotMatch(byId('rapStackChart').innerHTML,/width:NaN/);
});

test('RAP unavailable and negative inputs do not produce misleading composition',()=>{
  const {byId,context}=harness('renderRapHistory','gruBreakdown');
  context.renderRapHistory('rapStackChart',{rapPaid:null,rapPayable:10});
  assert.match(byId('rapStackChart').innerHTML,/Dados indisponíveis/);
  context.renderRapHistory('rapStackChart',{rapPaid:-100,rapPayable:300});
  assert.match(byId('rapStackChart').innerHTML,/Não é possível representar/);
  assert.doesNotMatch(byId('rapStackChart').innerHTML,/rap-composition-track/);
});

test('management alerts count changes without modifying original alert definitions',()=>{
  let statuses=[];
  const {byId,context}=harness('renderManagementAlerts','statusAlerts',{
    statusAlerts:()=>statuses,
    qualityAlerts:()=>[],
    expectedMetricAlerts:()=>[],
    financialAlerts:()=>[],
    alertHtml:alert=>'<article class="alert-item">'+alert.type+'</article>'
  });
  context.renderManagementAlerts({});
  assert.equal(byId('managementAlertCount').textContent,'0 avisos');
  assert.match(byId('managementAlerts').innerHTML,/Nenhum alerta gerencial identificado/);
  statuses=[{type:'Inconsistência A'}];
  context.renderManagementAlerts({});
  assert.equal(byId('managementAlertCount').textContent,'1 aviso');
  assert.match(byId('managementAlerts').innerHTML,/Inconsistência A/);
  statuses=[...statuses,{type:'Inconsistência B'}];
  context.renderManagementAlerts({});
  assert.equal(byId('managementAlertCount').textContent,'2 avisos');
  assert.equal((byId('managementAlerts').innerHTML.match(/alert-item/g)||[]).length,2);
});

test('management details are collapsed by default and RAP heading explains the percent denominator',()=>{
  assert.match(html,/<details id="managementAlertsPanel" class="management-alerts">/);
  assert.doesNotMatch(html,/<details id="managementAlertsPanel"[^>]+\sopen(?:\s|>)/);
  assert.match(html,/id="managementAlertCount"/);
  assert.match(html,/id="rapShareMeaning"/);
  assert.match(html,/RAP pago dividido pela soma de RAP pago e RAP a pagar/);
  assert.match(html,/não utiliza o total originalmente inscrito/);
});

test('cross-source threshold alerts are replaced by an indicative-scope notice when exercise is unconfirmed', () => {
  const financialCharts = require('../assets/js/financial-chart-provenance.js');
  const makeDoc = (metrics, confirmed) => ({
    date_iso:'2026-11-28',
    metadata:{exercicio:2026,exercise_reference:confirmed
      ? {status:'indicated',year:2026,source:'title',evidence_years:[2026]}
      : {status:'unconfirmed',year:null}},
    quality:{ok:true},metrics,
    metrics_meta:Object.fromEntries(Object.keys(metrics).map(key=>[key,{status:'ok',fallback:false}]))
  });
  const financialReports = {
    'despesas-empenhadas-liquidadas-e-pagas-mes-lancamento': makeDoc({empenhado:110,liquidado:70,pago:50},false),
    'provisionamentos':makeDoc({provisionado:100},false),
    'credito-disponivel-mes-lancamento':makeDoc({credito_disponivel:5},true)
  };
  const {context} = harness('comparableFinancialPositions','alertHtml',{
    window:{EmailBackupHubFinancialCharts:financialCharts},financialReports,
    reportBySlug:()=>null,rapMetricIssue:()=>null
  });
  const values={provisionGaugeModel:{ok:true,aboveScale:true,committed:110,provisioned:100},
    credit:{value:5},provisioned:{value:100},rapPaid:{value:1},rapPayable:{value:1},rapTotal:{value:2}};
  let types=Array.from(context.financialAlerts(values),a=>a.type);
  assert.ok(types.includes('Comparações entre relatórios ainda indicativas'));
  assert.ok(!types.includes('Empenhado maior que provisionado'));
  assert.ok(!types.includes('Credito disponivel baixo'));
  financialReports['despesas-empenhadas-liquidadas-e-pagas-mes-lancamento']=makeDoc({empenhado:110,liquidado:70,pago:50},true);
  financialReports['provisionamentos']=makeDoc({provisionado:100},true);
  types=Array.from(context.financialAlerts(values),a=>a.type);
  assert.ok(!types.includes('Comparações entre relatórios ainda indicativas'));
  assert.ok(types.includes('Empenhado maior que provisionado'));
  assert.ok(types.includes('Credito disponivel baixo'));
});

test('RAP current diagnosis ignores other dates and other hashes on the same date',()=>{
  const good = {status:'ok',source:'totals'};
  const bad = {status:'unavailable',reason:'historical-only'};
  const doc={date_iso:'2026-12-02',metadata:{hash_conteudo:'current'},
    metrics:{rap_pago:10,rap_a_pagar:0},metrics_meta:{rap_pago:good,rap_a_pagar:good},
    series_data:{series:[
      {date_iso:'2025-12-31',hash_conteudo:'old',metrics_meta:{rap_a_pagar:bad}},
      {date_iso:'2026-12-02',hash_conteudo:'other',metrics_meta:{rap_a_pagar:bad}},
      {date_iso:'2026-12-02',hash_conteudo:'current',metrics:{rap_pago:10,rap_a_pagar:0},metrics_meta:{rap_pago:good,rap_a_pagar:good}}
    ]}};
  const {context}=harness('rapPositionHasIdentity','metricFromReport',{
    financialReports:{'restos-a-pagar-rap':doc}
  });
  assert.equal(context.rapMetricIssue('rap_a_pagar'),null);
  assert.equal(context.rapHistoryQuality(doc).other_positions,2);
  assert.equal(context.rapHistoryQuality(doc).incomplete_positions,2);
  doc.series_data.series.at(-1).metrics_meta.rap_a_pagar={status:'unavailable',reason:'current-only'};
  assert.equal(context.rapMetricIssue('rap_a_pagar'),'current-only');
  doc.metrics_meta.rap_a_pagar={status:'invalid',reason:'current-report'};
  assert.equal(context.rapMetricIssue('rap_a_pagar'),'current-report');
});

test('RAP history keeps zero, distinguishes incomplete and unverified identity, and excludes current',()=>{
  const good={status:'ok',method:'audited'};
  const valid={metrics:{rap_pago:0,rap_a_pagar:0},metrics_meta:{rap_pago:good,rap_a_pagar:good}};
  const doc={date_iso:'2027-01-02',metadata:{hash_conteudo:'current'},series_data:{series:[
    {...valid,date_iso:'2026-12-31',hash_conteudo:'a'},
    {...valid,date_iso:'2026-12-31',hash_conteudo:'b',metrics_quality:{ok:false}},
    {...valid,date_iso:'2027-01-02',hash_conteudo:'current'},
    {...valid,date_iso:'2027-01-02'},
    {...valid,date_iso:'2026-12-30',hash_conteudo:'c',metrics_meta:{rap_pago:good,rap_a_pagar:{status:'ok'}}}
  ]}};
  const {context}=harness('rapPositionHasIdentity','metricFromReport',{financialReports:{}});
  assert.deepEqual({...context.rapHistoryQuality(doc)},{other_positions:3,incomplete_positions:2,unverified_identity_positions:1});
  delete doc.metadata.hash_conteudo;
  assert.deepEqual({...context.rapHistoryQuality(doc)},{other_positions:0,incomplete_positions:0,unverified_identity_positions:5});
});

test('RAP history warning is separate and missing-current alert only diagnoses missing metrics',()=>{
  const doc={};
  const requested=[];
  const {context}=harness('comparableFinancialPositions','alertHtml',{
    window:{},financialReports:{'restos-a-pagar-rap':doc},
    reportBySlug:()=>null,
    rapMetricIssue:metric=>{requested.push(metric);return metric+' atual';},
    rapHistoryQuality:()=>({other_positions:5,incomplete_positions:2,unverified_identity_positions:1})
  });
  const values={rapPaid:{value:100},rapPayable:{value:0},rapTotal:{value:100}};
  let alerts=Array.from(context.financialAlerts(values));
  assert.deepEqual(requested,[]);
  assert.ok(alerts.some(a=>a.type==='Qualidade histórica de RAP'&&a.level==='warning'));
  assert.ok(!alerts.some(a=>a.type==='RAP sem metrica confiavel'));
  values.rapPayable={value:null};
  alerts=Array.from(context.financialAlerts(values));
  assert.deepEqual(requested,['rap_a_pagar']);
  assert.match(alerts.find(a=>a.type==='RAP sem metrica confiavel').message,/rap_a_pagar atual/);
  assert.ok(alerts.some(a=>a.type==='Qualidade histórica de RAP'));
});
