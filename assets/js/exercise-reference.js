/* Exercise evidence, shared by catalog and viewer. Never infer year from extraction. */
(function (root) {
  'use strict';

  const SOURCES = new Set(['title', 'column_periods', 'title_and_column_periods']);
  const STATUS_LABELS = {
    unconfirmed: 'Exercício não confirmado',
    ambiguous: 'Exercício ambíguo',
    inconsistent: 'Referência de exercício inconsistente'
  };

  function reference(report) {
    const metadata = report?.metadata;
    const ref = metadata?.exercise_reference;
    const unknown = status => ({status, year: null, key: status, label: STATUS_LABELS[status]});
    if (ref?.status === 'ambiguous') return unknown('ambiguous');
    if (ref?.status !== 'indicated') return unknown('unconfirmed');
    const year = ref.year;
    if (!Number.isInteger(year) || year < 2000 || year > 2099
      || metadata.exercicio !== year || !SOURCES.has(ref.source)
      || !Array.isArray(ref.evidence_years) || ref.evidence_years.length !== 1
      || ref.evidence_years[0] !== year) return unknown('inconsistent');
    return {status: 'indicated', year, key: 'year:' + year, label: 'Exercício indicado: ' + year};
  }

  function options(reports) {
    const groups = new Map();
    for (const report of Array.isArray(reports) ? reports : []) {
      const item = reference(report);
      const group = groups.get(item.key) || {...item, count: 0};
      group.count += 1;
      groups.set(item.key, group);
    }
    const years = [...groups.values()].filter(item => item.status === 'indicated')
      .sort((a, b) => b.year - a.year);
    const uncertain = ['unconfirmed', 'ambiguous', 'inconsistent']
      .map(key => groups.get(key)).filter(Boolean);
    return [...years, ...uncertain];
  }

  function matches(report, selected) {
    return !selected || selected === 'all' || reference(report).key === selected;
  }

  const api = { reference, options, matches };
  root.EmailBackupHubExercise = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
}(typeof window !== 'undefined' ? window : globalThis));
