'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const Catalog = require('../assets/js/report-catalog.js');

function localStorageFixture() {
  const values = new Map();
  return {
    getItem(key) { return values.get(key) ?? null; },
    setItem(key, value) { values.set(key, value); },
    values
  };
}

test('first catalog visit establishes baseline without labeling all reports as new', () => {
  const storage = localStorageFixture();
  const result = Catalog.read(storage, ['relatorio-a', 'relatorio-b']);
  assert.equal(result.available, true);
  assert.deepEqual(result.state.seen, ['relatorio-a', 'relatorio-b']);
  assert.deepEqual(result.state.unread, []);
  assert.ok(storage.getItem(Catalog.KEY));
});

test('future reports are detected automatically from the index and persist until acknowledged', () => {
  const storage = localStorageFixture();
  Catalog.read(storage, ['relatorio-a']);
  const next = Catalog.read(storage, ['relatorio-a', 'relatorio-b', 'relatorio-c']);
  assert.deepEqual(next.state.unread, ['relatorio-b', 'relatorio-c']);
  assert.deepEqual(Catalog.read(storage, ['relatorio-a', 'relatorio-b', 'relatorio-c']).state.unread,
    ['relatorio-b', 'relatorio-c']);
  assert.ok(Catalog.persist(storage, Catalog.acknowledge(next.state)));
  assert.deepEqual(Catalog.read(storage, ['relatorio-a', 'relatorio-b', 'relatorio-c']).state.unread, []);
  assert.deepEqual(Catalog.read(storage, ['relatorio-a', 'relatorio-b', 'relatorio-c', 'novo-gerado-por-email']).state.unread,
    ['novo-gerado-por-email']);
});

test('favorites apply generically to any slug, do not affect report order', () => {
  const storage = localStorageFixture();
  const state = Catalog.read(storage, ['rap', 'novo-relatorio', 'gru']).state;
  const next = Catalog.toggleFavorite(state, 'novo-relatorio');
  assert.deepEqual(next.favorites, ['novo-relatorio']);
  assert.ok(Catalog.persist(storage, next));
  assert.deepEqual(Catalog.read(storage, ['rap', 'novo-relatorio', 'gru']).state.favorites, ['novo-relatorio']);
  const reports = [{ slug: 'rap' }, { slug: 'novo-relatorio' }, { slug: 'gru' }];
  assert.deepEqual(Catalog.filterByScope(reports, 'favorites', next), [reports[1]]);
  assert.deepEqual(Catalog.filterByScope(reports, 'all', next), reports);
  assert.deepEqual(Catalog.filterByScope(reports, 'new', next), []);
  assert.deepEqual(Catalog.toggleFavorite(next, 'novo-relatorio').favorites, []);
});

test('invalid slugs are skipped without code changes or unsafe local paths', () => {
  const storage = localStorageFixture();
  const state = Catalog.read(storage, ['relatorio-a', '../invalido', 'javascript:alert']).state;
  assert.deepEqual(state.seen, ['relatorio-a']);
  assert.equal(Catalog.validSlug('relatorio-futuro-2027'), true);
  assert.equal(Catalog.validSlug('../invalido'), false);
  assert.equal(Catalog.toggleFavorite(state, 'javascript:alert').favorites.length, 0);
});

test('corrupted storage is preserved and private browsing produces usable in-memory state', () => {
  const storage = localStorageFixture();
  storage.setItem(Catalog.KEY, '{bad json');
  const result = Catalog.read(storage, ['novo-relatorio']);
  assert.equal(result.available, false);
  assert.equal(storage.getItem(Catalog.KEY), '{bad json');
  const blocked = { getItem() { throw Error('SecurityError'); }, setItem() { throw Error('QuotaError'); } };
  assert.equal(Catalog.read(blocked, ['novo-relatorio']).available, false);
  assert.equal(Catalog.persist(blocked, result.state), false);
  const temporary = Catalog.read(null, ['novo-relatorio']);
  assert.equal(temporary.available, false);
  assert.deepEqual(temporary.state.seen, ['novo-relatorio']);
});

test('absence in current index is flagged without deleting favorites or claiming source deletion', () => {
  const storage=localStorageFixture();
  Catalog.read(storage,['relatorio-a','relatorio-b']);
  const before=Catalog.read(storage,['relatorio-a','relatorio-b']).state;
  Catalog.persist(storage,Catalog.toggleFavorite(before,'relatorio-b'));
  const missing=Catalog.read(storage,['relatorio-a']);
  assert.deepEqual(missing.missing,['relatorio-b']);
  assert.ok(missing.state.favorites.includes('relatorio-b'));
  assert.equal(missing.state.unread.length,0);
  const recovered=Catalog.read(storage,['relatorio-a','relatorio-b']);
  assert.deepEqual(recovered.missing,[]);
  assert.ok(recovered.state.favorites.includes('relatorio-b'));
});

const Exercise = require('../assets/js/exercise-reference.js');

function exerciseFixture(year, status='indicated', source='title', evidence=[year]) {
  return {metadata:{exercicio:year,exercise_reference:{year,status,source,evidence_years:evidence}}};
}

test('exercise catalog selects only explicitly indicated years, not extraction or legacy fallback', () => {
  const oldExercise = {...exerciseFixture(2026),date_iso:'2027-01-03'};
  const nextExercise = exerciseFixture(2027,'indicated','column_periods');
  const historical = exerciseFixture(2024);
  const missing = {metadata:{exercicio:2026},date_iso:'2026-12-02'};
  const ambiguous = exerciseFixture(null,'ambiguous','multiple_or_conflicting_years',[2025,2026]);
  const inconsistent = exerciseFixture(2026,'indicated','column_periods',[2025]);
  assert.deepEqual(Exercise.options([oldExercise,nextExercise,historical,missing,ambiguous,inconsistent])
    .map(x=>[x.key,x.count]),[['year:2027',1],['year:2026',1],['year:2024',1],
      ['unconfirmed',1],['ambiguous',1],['inconsistent',1]]);
  assert.equal(Exercise.matches(oldExercise,'year:2026'),true);
  assert.equal(Exercise.matches(oldExercise,'year:2027'),false);
  assert.equal(Exercise.matches(missing,'year:2026'),false);
  assert.equal(Exercise.matches(missing,'unconfirmed'),true);
  assert.equal(Exercise.matches(ambiguous,'ambiguous'),true);
  assert.equal(Exercise.matches(inconsistent,'inconsistent'),true);
  assert.equal(Exercise.matches(inconsistent,''),true);
});

test('conflicting, nonnumeric or unsupported evidence never becomes a confirmed year', () => {
  for (const report of [
    exerciseFixture('2026'),
    exerciseFixture(2026,'indicated','report_date_only'),
    exerciseFixture(2026,'indicated','title',[2025,2026]),
    {...exerciseFixture(2026),metadata:{...exerciseFixture(2026).metadata,exercicio:2025}},
    {metadata:{exercise_reference:{status:'indicated',year:2026}}}
  ]) {
    assert.equal(Exercise.reference(report).status,'inconsistent');
    assert.equal(Exercise.matches(report,'year:2026'),false);
  }
  assert.equal(Exercise.reference(null).status,'unconfirmed');
});


test('date evidence identifies filename fallback without confirming generation', () => {
  const report = {date:'02/12/2026',date_iso:'2026-12-02',
    html_path:'emails/novo/novo_02-12-2026.html',quality:{warnings:['date_from_filename']}};
  const result = Exercise.dateEvidence(report);
  assert.equal(result.status,'filename');
  assert.match(result.label,/não comprova geração/);
  assert.equal(Exercise.dateEvidence({...report,html_path:'novo.html'}).status,'filename_unverified');
  assert.equal(Exercise.dateEvidence({...report,html_path:'emails/novo/novo_01-12-2026.html'}).status,'inconsistent');
});

test('date evidence does not manufacture certainty from legacy or invalid metadata', () => {
  const base = {date_iso:'2026-12-02',date:'02/12/2026'};
  assert.equal(Exercise.dateEvidence(base).status,'unconfirmed');
  assert.equal(Exercise.dateEvidence({...base,quality:{issues:['date_from_mtime']}}).status,'mtime');
  assert.equal(Exercise.dateEvidence({...base,quality:{warnings:['date_from_filename','date_from_mtime']}}).status,'inconsistent');
  assert.equal(Exercise.dateEvidence({...base,date_iso:'2026-02-31'}).status,'inconsistent');
  assert.equal(Exercise.dateEvidence({...base,date:'01/12/2026'}).status,'inconsistent');
  assert.equal(Exercise.dateEvidence(null).status,'unavailable');
  assert.equal(Exercise.dateEvidence({date:'02/12/2026'}).status,'unconfirmed');
});
