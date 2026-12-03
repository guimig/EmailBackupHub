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

  // The displayed date is not necessarily the extraction or accounting date.
  function validIsoDate(value) {
    if (typeof value !== 'string' || !/^20\d{2}-\d{2}-\d{2}$/.test(value)) return null;
    const parsed = new Date(value + 'T00:00:00Z');
    return Number.isFinite(parsed.getTime()) && parsed.toISOString().slice(0, 10) === value ? value : null;
  }

  function dateEvidence(report) {
    const result = (status, shortLabel, label) => ({status, shortLabel, label});
    const invalid = () => result('inconsistent', 'origem inconsistente', 'Evidência de data inconsistente; não confirma geração ou posição contábil.');
    const unknown = () => result('unconfirmed', 'origem não comprovada', 'Origem da data não comprovada; não confirma geração ou posição contábil.');
    const legacy = typeof report?.date === 'string' && /^(\d{2})\/(\d{2})\/(20\d{2})$/.exec(report.date);
    const legacyDate = legacy ? validIsoDate(legacy[3] + '-' + legacy[2] + '-' + legacy[1]) : null;
    const iso = validIsoDate(report?.date_iso);
    if (report?.date_iso != null && !iso) return invalid();
    if (iso && legacy && legacyDate !== iso) return invalid();
    const date = iso || legacyDate;
    if (!date) return result('unavailable', 'data indisponível', 'Data válida indisponível.');
    const quality = report?.quality;
    const flags = new Set([
      ...(Array.isArray(quality?.warnings) ? quality.warnings : []),
      ...(Array.isArray(quality?.issues) ? quality.issues : [])
    ]);
    const filename = flags.has('date_from_filename');
    const mtime = flags.has('date_from_mtime');
    if (filename && mtime) return invalid();
    if (filename) {
      const suffix = typeof report?.html_path === 'string' && /_(\d{2})-(\d{2})-(20\d{2})\.html$/.exec(report.html_path);
      if (!suffix) return result('filename_unverified', 'arquivo não verificado', 'Data atribuída ao nome do arquivo, mas o vínculo não foi verificado; geração não confirmada.');
      if (validIsoDate(suffix[3] + '-' + suffix[2] + '-' + suffix[1]) !== date) return invalid();
      return result('filename', 'nome do arquivo', 'Data obtida do nome do arquivo; não comprova geração, extração ou posição contábil.');
    }
    if (mtime) return result('mtime', 'modificação do arquivo', 'Data obtida da modificação do arquivo; não comprova geração, extração ou posição contábil.');
    // Missing fallback flags do not prove the presence of an explicit source date.
    return unknown();
  }

  const api = { reference, options, matches, dateEvidence };
  root.EmailBackupHubExercise = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
}(typeof window !== 'undefined' ? window : globalThis));
