'use strict';
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const context = {window:{}};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../assets/js/common.js'),'utf8'),context);
const describe = context.window.EmailBackupHub.describeSource;
const source = 'emails/synthetic/synthetic_05-12-2026.html';
const valid = {
  source_html_available:false, source_path_representation:'unavailable_interstitial',
  passive_view_is_original:false, passive_view_path:'data/views/'+source.slice('emails/'.length),
  masked:true
};
test('legacy and ordinary source labels remain compatible',()=>{
  assert.equal(describe({html_path:source}).viewerLabel,'HTML original');
  assert.equal(describe({}).catalogLabel,'HTML');
  assert.equal(describe(null).notice,'');
  assert.equal(describe({publication_source:{masked:false}}).viewerLabel,'HTML original');
});
test('masked original and separate derived representation are distinguished',()=>{
  assert.equal(describe({publication_source:{masked:true}}).viewerLabel,'HTML com mascaramento');
  const doc={html_path:source,publication_source:valid};
  const before=JSON.stringify(doc);
  const result=describe(doc);
  assert.equal(result.catalogLabel,'Disponibilidade da fonte');
  assert.equal(result.viewerLabel,'Disponibilidade da fonte');
  assert.match(result.notice,/visualização derivada separada/);
  assert.match(result.exportPathLabel,/origem/);
  assert.equal(JSON.stringify(doc),before);
});
test('incomplete or misleading metadata never claims an original or a derivative',()=>{
  for(const marker of [
    {source_html_available:false},
    {...valid,passive_view_path:'https://example.invalid/source'},
    {...valid,passive_view_path:'data/views/../source.html'},
    {...valid,passive_view_is_original:true},
    {...valid,source_html_available:true},
    {...valid,source_path_representation:'unknown'}
  ]){
    const result=describe({html_path:source,publication_source:marker});
    assert.equal(result.viewerLabel,'Disponibilidade da fonte');
    assert.doesNotMatch(result.notice,/visualização derivada separada/);
  }
  assert.doesNotMatch(describe({html_path:'../'+source,publication_source:valid}).notice,/visualização derivada separada/);
});
