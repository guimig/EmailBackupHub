(function () {
  async function loadReportDefinitions(path = 'data/report-definitions.json') {
    try {
      const response = await fetch(path);
      if (!response.ok) return {};
      const payload = await response.json();
      return payload.reports || {};
    } catch {
      return {};
    }
  }

  function reportDefinition(definitions, slug) {
    return (definitions || {})[slug] || {};
  }

  // Presentation only: the financial source identity and its path stay intact.
  // Never turn a derived representation into an original or follow metadata URLs.
  function describeSource(report) {
    const source = report?.publication_source;
    if (source?.source_html_available === false ||
        source?.source_path_representation === 'unavailable_interstitial') {
      const path = report?.html_path;
      const derived = source.source_html_available === false &&
        source.source_path_representation === 'unavailable_interstitial' &&
        source.passive_view_is_original === false && typeof path === 'string' &&
        /^emails\/[\p{L}\p{N}_-]+\/[\p{L}\p{N}_-]+_\d{2}-\d{2}-\d{4}\.html$/u.test(path) &&
        source.passive_view_path === 'data/views/' + path.slice('emails/'.length);
      return {
        catalogLabel: 'Disponibilidade da fonte',
        viewerLabel: 'Disponibilidade da fonte',
        notice: derived
          ? 'HTML original indisponível neste pacote; visualização derivada separada.'
          : 'HTML original indisponível neste pacote.',
        exportPathLabel: 'Caminho de origem (disponibilidade)'
      };
    }
    if (source?.masked === true) {
      return {
        catalogLabel: 'HTML mascarado', viewerLabel: 'HTML com mascaramento',
        notice: 'A cópia HTML contém mascaramento aplicado.',
        exportPathLabel: 'Caminho da cópia HTML mascarada'
      };
    }
    return {
      catalogLabel: 'HTML', viewerLabel: 'HTML original', notice: '',
      exportPathLabel: 'Arquivo estático'
    };
  }

  window.EmailBackupHub = {
    ...(window.EmailBackupHub || {}),
    loadReportDefinitions,
    reportDefinition,
    describeSource
  };
}());
