'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const ROOT = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(ROOT, 'assets/js/dashboard.js'), 'utf8');
const start = source.indexOf('    async function loadFinancialReports() {');
const end = source.indexOf('    function reportStatus(', start);
assert.ok(start > 0 && end > start, 'Financial loader must remain available');

const slug = 'restos-a-pagar-rap';
const report = {
  slug, json_path: 'data/reports/' + slug + '.json',
  series_path: 'data/series/' + slug + '.json'
};

function fixture(fetch, catalogEntry = report, schema = null) {
  const context = vm.createContext({ fetch, console: { warn() {} } });
  const code = [
    'let indexData = ' + JSON.stringify({generated_at:'2026-11-17T10:00:00-03:00',schema_version:schema}) + ';',
    'let reports = [' + JSON.stringify(catalogEntry) + '];',
    'let financialReports = {};',
    source.slice(start, end),
    'globalThis.api = { load: loadFinancialReports, get: () => financialReports };'
  ].join('\n');
  vm.runInContext(code, context);
  return context.api;
}

test('uses compact summary without fetching original reports', async () => {
  const calls = [];
  const api = fixture(async url => {
    calls.push(url);
    assert.equal(url, 'data/dashboard-summary.json');
    return { ok: true, json: async () => ({
      summary_version: '1', generated_at: '2026-11-17T10:00:00-03:00',
      reports: { [slug]: { slug, metrics: { rap_pago: 250000 }, metrics_meta: { rap_pago: { status: 'ok', source: 'totals' } } } }
    }) };
  });
  await api.load();
  assert.deepEqual(calls, ['data/dashboard-summary.json']);
  assert.equal(api.get()[slug].metrics.rap_pago, 250000);
});

test('outdated summary falls back to the original JSONs', async () => {
  const calls = [];
  const api = fixture(async url => {
    calls.push(url);
    if (url === 'data/dashboard-summary.json') return {
      ok: true, json: async () => ({ summary_version: '1', generated_at: 'outdated', reports: { [slug]: { slug } } })
    };
    if (url === report.json_path) return { ok: true, json: async () => ({ slug, metrics: { rap_pago: 123 } }) };
    if (url === report.series_path) return { ok: true, json: async () => ({ series: [] }) };
    throw new Error('Unexpected URL ' + url);
  });
  await api.load();
  assert.ok(calls.includes(report.json_path));
  assert.ok(calls.includes(report.series_path));
  assert.equal(api.get()[slug].metrics.rap_pago, 123);
});

test('missing summary does not break legacy deployment', async () => {
  const calls = [];
  const api = fixture(async url => {
    calls.push(url);
    if (url === 'data/dashboard-summary.json') return { ok: false, status: 404 };
    if (url === report.json_path) return { ok: true, json: async () => ({ slug, metrics: {} }) };
    if (url === report.series_path) return { ok: true, json: async () => ({ series: [] }) };
    throw new Error(url);
  });
  await api.load();
  assert.equal(api.get()[slug].slug, slug);
  assert.equal(calls[0], 'data/dashboard-summary.json');
});

test('same summary timestamp does not allow a report with another source hash', async () => {
  const calls=[];
  const current = {...report,date_iso:'2026-11-28',metadata:{hash_conteudo:'expected'}};
  const api=fixture(async url=>{
    calls.push(url);
    if(url==='data/dashboard-summary.json')return {ok:true,json:async()=>({summary_version:'1',generated_at:'2026-11-17T10:00:00-03:00',reports:{[slug]:{slug,date_iso:current.date_iso,metadata:{hash_conteudo:'other'}}}})};
    if(url===report.json_path)return {ok:true,json:async()=>({slug,date_iso:current.date_iso,metadata:{hash_conteudo:'expected'},metrics:{rap_pago:321}})};
    return {ok:true,json:async()=>({series:[]})};
  },current);
  await api.load();
  assert.ok(calls.includes(report.json_path));
  assert.equal(api.get()[slug].metrics.rap_pago,321);
});

test('failed HTTP or mismatched source version is not used as financial report', async () => {
  const current={...report,date_iso:'2026-11-28',metadata:{hash_conteudo:'current'}};
  for(const response of [
    {ok:false,status:404,json:async()=>({slug,date_iso:current.date_iso,metadata:{hash_conteudo:'current'}})},
    {ok:true,json:async()=>({slug,date_iso:'2026-11-27',metadata:{hash_conteudo:'old'}})}
  ]){
    const api=fixture(async url=>url===report.json_path?response:{ok:false,status:404},current);
    await api.load();
    assert.equal(api.get()[slug],undefined);
  }
});

const versioned = {...report, date_iso:'2026-11-28', metadata:{hash_conteudo:'expected'}};
const coreEntry = {...versioned, metrics:{rap_pago:12.34}, series_data:{series:[]}};
const validCore = {core_version:'1', summary_version:'1', schema_version:'1.6',
  generated_at:'2026-11-17T10:00:00-03:00', reports:{[slug]:coreEntry}};

test('versioned core is used alone without integral or detail requests', async () => {
  const calls=[];
  const api=fixture(async url=>{
    calls.push(url);
    return {ok:true,json:async()=>validCore};
  },versioned,'1.6');
  await api.load();
  assert.deepEqual(calls,['data/dashboard-core.json']);
  assert.equal(api.get()[slug].metrics.rap_pago,12.34);
});

test('invalid, missing or unavailable core falls back to integral summary', async () => {
  for(const bad of [
    null, {...validCore,core_version:'2'}, {...validCore,summary_version:'2'},
    {...validCore,generated_at:'old'}, {...validCore,schema_version:'old'},
    {...validCore,reports:{}},
    {...validCore,reports:{[slug]:{...coreEntry,metadata:{hash_conteudo:'other'}}}},
    {...validCore,reports:{[slug]:{...coreEntry,date_iso:'2026-11-27'}}},
    {...validCore,reports:{[slug]:{...coreEntry,series_data:{series:null}}}},
    {...validCore,reports:{[slug]:coreEntry,extra:{}}}
  ]){
    const calls=[];
    const api=fixture(async url=>{
      calls.push(url);
      if(url==='data/dashboard-core.json')return bad===null?{ok:false,status:404}:{ok:true,json:async()=>bad};
      return {ok:true,json:async()=>({summary_version:'1',generated_at:validCore.generated_at,
        reports:{[slug]:{...coreEntry,metrics:{rap_pago:432}}}})};
    },versioned,'1.6');
    await api.load();
    assert.deepEqual(calls,['data/dashboard-core.json','data/dashboard-summary.json']);
    assert.equal(api.get()[slug].metrics.rap_pago,432);
  }
});
