let indexData = null;
    let reports = [];
    let financialReports = {};
    let gruActiveView = 'codes';
    let reportDefinitions = {};
    let sortKey = 'title';
    let sortDir = 1;
    const Catalog = typeof window !== 'undefined' ? window.EmailBackupHubCatalog : null;
    const Exercise = typeof window !== 'undefined' ? window.EmailBackupHubExercise : null;
    let catalogState = { version: 1, seen: [], unread: [], favorites: [] };
    let catalogPersistence = false;
    let catalogWarning = '';
    let catalogMissing = [];
    let searchIndexState = 'idle';
    let searchIndexPromise = null;
    let searchIndexHasHash = false;
    let lastFreshnessDay = null;
    let lastManagementValues = null;
    const renderedDetailViews = new Set();
    // Cache only the current GRU document for accurate emission-month reconciliation.
    // Historical extraction snapshots are never treated as transaction movements.
    let gruDetailState = { key: '', status: 'idle', document: null, error: '' };
    let ndDetailState = { key: '', status: 'idle', document: null, error: '' };
    let ndGroupingMode = 'general';
    let ndSelectedParent = '';
    let ndShowAll = false;

    const byId = id => document.getElementById(id);

    const THEME_KEY = 'dap-dashboard-theme';

    function applyTheme(theme) {
      const nextTheme = theme === 'dark' ? 'dark' : 'light';
      document.documentElement.dataset.theme = nextTheme;
      try { localStorage.setItem(THEME_KEY, nextTheme); } catch {}
      const button = byId('themeToggle');
      if (button) button.textContent = nextTheme === 'dark' ? 'Tema claro' : 'Tema escuro';
      // O grafico precisa refletir o novo tema, mas nao deve redesenhar em filtros do catalogo.
      if (Object.keys(financialReports).length) renderFinancialSummary();
    }

    function initTheme() {
      let storedTheme = 'light';
      try { storedTheme = localStorage.getItem(THEME_KEY) || 'light'; } catch {}
      applyTheme(storedTheme);
    }

    const normalize = text => (text || '').toString().normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
    const infoQualityCodes = new Set(['date_from_filename', 'date_from_mtime', 'inconsistent_columns', 'totals_separated']);
    const qualityLabels = {
      date_from_filename: 'data obtida pelo nome do arquivo',
      date_from_mtime: 'data obtida pela modificação do arquivo',
      inconsistent_columns: 'largura de linhas normalizada',
      totals_separated: 'totais separados da tabela principal',
      rap_metric_unavailable: 'RAP sem linha de total geral confiável',
      rap_metric_invalid: 'RAP com métrica monetária inválida ou suspeita'
    };
    const qualityCodes = {
      date_from_filename: 'D',
      date_from_mtime: 'M',
      inconsistent_columns: 'L',
      totals_separated: 'T'
    };
    const friendlyNames = {
      '2024-acompanhamento-das-liquidacoes-e-pagamentos-por-natureza-de-despesa': 'Liquidações e Pagamentos por Natureza - 2024',
      '2025-acompanhamento-das-liquidacoes-e-pagamentos-por-natureza-de-despesa': 'Liquidações e Pagamentos por Natureza - 2025',
      'acompanhamento-das-liquidacoes-e-pagamentos-por-data': 'Liquidações e Pagamentos por Data',
      'acompanhamento-das-liquidacoes-e-pagamentos-por-natureza-de-despesa': 'Liquidações e Pagamentos por Natureza',
      'credito-disponivel-mes-lancamento': 'Crédito Disponível por Mês de Lançamento',
      'despesas-empenhadas-liquidadas-e-pagas-mes-lancamento': 'Despesas Empenhadas, Liquidadas e Pagas por Mês',
      'despesas-empenhadas-liquidadas-e-pagas-2024': 'Despesas Empenhadas, Liquidadas e Pagas - 2024',
      'despesas-empenhadas-liquidadas-e-pagas-2025': 'Despesas Empenhadas, Liquidadas e Pagas - 2025',
      'despesas-empenhadas-liquidadas-e-pagas-strictu-sensu': 'Despesas Empenhadas, Liquidadas e Pagas - Stricto Sensu',
      'evolucao-das-despesas-empenhadas': 'Evolução das Despesas Empenhadas',
      'imoveis-por-ug-conta-contabil-e-rip': 'Imóveis por UG, Conta Contábil e RIP',
      'limite-de-saque-conta-contabil': 'Limite de Saque por Conta Contábil',
      'provisionamentos': 'Provisionamentos',
      'recolhimento-proprio-gru': 'Recolhimento Próprio - GRU',
      'restos-a-pagar-rap': 'Restos a Pagar - RAP',
      'saldo-de-empenhos-a-liquidar-mes-a-mes': 'Saldo de Empenhos a Liquidar Mês a Mês',
      'saldo-patrimonio-e-almoxarifado-conta-contabil': 'Saldo de Patrimônio e Almoxarifado por Conta Contábil',
      'saldo-por-natureza-de-despesa': 'Saldo por Natureza de Despesa',
      'saldos-de-contas-de-contratos': 'Saldos de Contas de Contratos',
      'saldos-de-empenhos-do-exercicio-conta-contabil': 'Saldos de Empenhos do Exercício por Conta Contábil',
      'suprimento-de-fundos-empenhos': 'Suprimento de Fundos - Empenhos',
      'suprimento-de-fundos-liquidacoes-e-pagamentos': 'Suprimento de Fundos - Liquidações e Pagamentos'
    };

    async function loadData() {
      const [indexResponse, definitions] = await Promise.all([
        fetch('data/index.json'),
        EmailBackupHub.loadReportDefinitions()
      ]);
      if (!indexResponse.ok) throw new Error(`Índice de relatórios indisponível (HTTP ${indexResponse.status}).`);
      indexData = await indexResponse.json();
      reportDefinitions = definitions;
      reports = (indexData.reports || []).map(report => ({ ...report, displayTitle: friendlyTitle(report), searchText: '' }));
      initializeCatalog();
      populateFilters();
      handleSearchInput();
      // Os indicadores nao bloqueiam a listagem e nao sao recalculados durante a pesquisa.
      loadFinancialReports().then(renderFinancialSummary).catch(error => {
        const notice = byId('financePanelDate');
        if (notice) notice.textContent = 'Indicadores indisponíveis';
        console.error('Falha no carregamento financeiro:', error);
      });
    }

    // Metadata lookup is always available without the multi-megabyte index.
    function catalogSearchMode() {
      return byId('searchMode')?.value === 'content' ? 'content' : 'metadata';
    }

    function catalogSearchTerm() {
      return normalize(byId('search').value.trim());
    }

    function metadataSearchText(report) {
      if (typeof report.normalizedMetadataText !== 'string') {
        report.normalizedMetadataText = normalize(
          [report.displayTitle, report.title, report.date, report.date_iso, report.slug, report.html_path]
            .filter(value => typeof value === 'string').join(' ')
        );
      }
      return report.normalizedMetadataText;
    }

    function cachedReportSearchText(report) {
      if (catalogSearchMode() === 'content' && searchIndexState === 'ready'
          && typeof report.normalizedSearchText === 'string') {
        return report.normalizedSearchText;
      }
      return metadataSearchText(report);
    }

    function verifiedSearchDocuments(data) {
      if (!data || !Array.isArray(data.documents)
          || (indexData?.schema_version && data.schema_version !== indexData.schema_version)
          || (data.search_version != null && data.search_version !== '1')
          || (indexData?.search_version != null && data.search_version !== indexData.search_version)) {
        throw new Error('Índice textual incompatível.');
      }
      const hasHash = data.search_version === '1';
      const expected = new Map(reports.map(report => [report.slug, report]));
      const entries = new Map();
      if (expected.size !== reports.length || data.documents.length !== expected.size) {
        throw new Error('Cobertura textual incompatível.');
      }
      for (const item of data.documents) {
        const report = expected.get(item?.slug);
        if (!report || entries.has(item.slug) || typeof item.text !== 'string'
            || item.date_iso !== report.date_iso || item.json_path !== report.json_path
            || item.html_path !== report.html_path
            || (hasHash && (!report.metadata?.hash_conteudo
                || item.hash_conteudo !== report.metadata.hash_conteudo))) {
          throw new Error('Identidade textual incompatível.');
        }
        entries.set(item.slug, item.text);
      }
      return {entries, hasHash};
    }

    function ensureSearchIndex() {
      if (searchIndexState !== 'idle') return searchIndexPromise;
      searchIndexState = 'loading';
      searchIndexPromise = fetch('data/search-index.json')
        .then(response => {
          if (!response.ok) throw new Error('Índice textual indisponível.');
          return response.json();
        })
        .then(data => {
          const {entries, hasHash} = verifiedSearchDocuments(data);
          // Check the complete publication before installing any detailed text.
          // Keep only the normalized content, not a second copy of the source.
          reports.forEach(report => {
            report.normalizedSearchText = normalize(metadataSearchText(report) + ' ' + entries.get(report.slug));
            report.searchText = '';
          });
          searchIndexHasHash = hasHash;
          searchIndexState = 'ready';
          renderReportCatalog();
        })
        .catch(() => {
          searchIndexState = 'error';
          searchIndexHasHash = false;
          console.warn('Índice de busca textual indisponível ou incompatível; pesquisa por metadados preservada.');
          renderReportCatalog();
        });
      return searchIndexPromise;
    }

    function handleSearchInput() {
      if (catalogSearchMode() === 'content' && catalogSearchTerm()
          && reports.length && searchIndexState === 'idle') ensureSearchIndex();
      renderReportCatalog();
    }

    function handleSearchMode() {
      const content = catalogSearchMode() === 'content';
      byId('search').placeholder = content
        ? 'Pesquisar colunas ou conteúdo indexado'
        : 'Pesquisar título, data ou relatório';
      if (content && searchIndexState === 'error') {
        // Switching back to content explicitly retries a failed request.
        searchIndexState = 'idle';
        searchIndexPromise = null;
      }
      handleSearchInput();
    }

    function browserCatalogStorage() {
      try { return localStorage; } catch { return null; }
    }

    function initializeCatalog() {
      if (!Catalog) return;
      const result = Catalog.read(browserCatalogStorage(), reports.map(report => report.slug));
      catalogState = result.state;
      catalogPersistence = result.available;
      catalogWarning = result.message;
      catalogMissing = result.missing || [];
      renderCatalogNotice();
    }

    function renderCatalogNotice() {
      const panel = byId('catalogNotice');
      if (!panel) return;
      const count = catalogState.unread.length;
      const parts = [];
      if (count) parts.push(count + (count === 1
        ? ' novo relatório identificado neste navegador desde o último acesso.'
        : ' novos relatórios identificados neste navegador desde o último acesso.'));
      if (catalogMissing.length) {
        parts.push(catalogMissing.length + ' relatório(s) anteriormente conhecidos não constam no índice atual. A exclusão na origem não é presumida; confira a publicação dos dados.');
      }
      if (catalogWarning) parts.push(catalogWarning);
      panel.hidden = parts.length === 0;
      byId('catalogNoticeText').textContent = parts.join(' ');
      byId('catalogMarkSeen').hidden = count === 0;
    }

    function toggleCatalogFavorite(slug) {
      if (!Catalog || !reports.some(report => report.slug === slug)) return;
      catalogState = Catalog.toggleFavorite(catalogState, slug);
      if (catalogPersistence && !Catalog.persist(browserCatalogStorage(), catalogState)) {
        catalogPersistence = false;
        catalogWarning = 'Favoritos disponíveis apenas durante esta visita.';
      }
      renderCatalogNotice();
      renderReportCatalog();
    }

    function acknowledgeCatalogReports() {
      if (!Catalog) return;
      catalogState = Catalog.acknowledge(catalogState);
      if (catalogPersistence && !Catalog.persist(browserCatalogStorage(), catalogState)) {
        catalogPersistence = false;
        catalogWarning = 'A marcação foi aplicada apenas nesta visita.';
      }
      byId('catalogScope').value = 'all';
      renderCatalogNotice();
      renderReportCatalog();
    }

    function populateFilters() {
      const values = [...new Set(reports.map(reportPeriodicity).filter(Boolean))].sort();
      byId('periodicity').insertAdjacentHTML('beforeend', values.map(value => `<option value="${escapeHtml(value)}">${escapeHtml(value)}</option>`).join(''));
      const exercise = byId('exerciseScope');
      if (exercise && Exercise) {
        exercise.innerHTML = '<option value="">Todos exercícios</option>' + Exercise.options(reports)
          .map(item => `<option value="${escapeHtml(item.key)}">${escapeHtml(item.label)} (${item.count})</option>`).join('');
      }
    }

    function filteredReports() {
      const term = catalogSearchTerm();
      const periodicity = byId('periodicity').value;
      const status = byId('status').value;
      const scope = byId('catalogScope')?.value || 'all';
      const exercise = byId('exerciseScope')?.value || '';
      const scoped = Catalog ? Catalog.filterByScope(reports, scope, catalogState) : reports;
      return scoped.filter(report => {
        const matchesTerm = !term || cachedReportSearchText(report).includes(term);
        const matchesPeriodicity = !periodicity || reportPeriodicity(report) === periodicity;
        const matchesStatus = !status || reportStatus(report) === status;
        const matchesExercise = !exercise || (Exercise && Exercise.matches(report, exercise));
        return matchesTerm && matchesPeriodicity && matchesStatus && matchesExercise;
      }).sort((a, b) => {
        const av = sortValue(a, sortKey);
        const bv = sortValue(b, sortKey);
        return String(av).localeCompare(String(bv), 'pt-BR', { numeric: true }) * sortDir;
      });
    }

    function sortValue(report, key) {
      if (key === 'title') return report.displayTitle || report.title;
      if (key === 'status') return reportStatus(report);
      if (key === 'periodicidade') return reportPeriodicity(report) || '';
      if (key === 'idade_dias') return reportAge(report) ?? '';
      if (key in report) return report[key];
      return report.metadata[key] || '';
    }

    function friendlyTitle(report) {
      const definition = EmailBackupHub.reportDefinition(reportDefinitions, report.slug);
      return definition.title || friendlyNames[report.slug] || report.title || report.slug || 'Relatório';
    }

    function qualitySummary(report) {
      const quality = report.quality || {};
      const rawIssues = quality.issues || [];
      const warnings = [...(quality.warnings || []), ...rawIssues.filter(issue => infoQualityCodes.has(issue))];
      const issues = rawIssues.filter(issue => !infoQualityCodes.has(issue));
      if (issues.length) return { ok: false, codes: ['P'], text: issues.map(qualityLabel).join(', ') };
      if (warnings.length) {
        const uniqueWarnings = [...new Set(warnings)];
        return { ok: true, codes: uniqueWarnings.map(warning => qualityCodes[warning] || 'O'), text: uniqueWarnings.map(qualityLabel).join(', ') };
      }
      return { ok: true, codes: ['OK'], text: 'sem alerta' };
    }

    function qualityBadges(report) {
      const quality = qualitySummary(report);
      const badgeClass = quality.ok ? (quality.codes[0] === 'OK' ? '' : ' warn') : ' bad';
      return `<div class="quality-badges" title="${escapeHtml(quality.text)}">${quality.codes.map(code => `<span class="quality-code${badgeClass}">${escapeHtml(code)}</span>`).join('')}</div>`;
    }
    function qualityLabel(code) {
      return qualityLabels[code] || code;
    }

    async function loadFinancialReports() {
      const slugs = [
        'saldo-de-empenhos-a-liquidar-mes-a-mes',
        'saldos-de-empenhos-do-exercicio-conta-contabil',
        'despesas-empenhadas-liquidadas-e-pagas-mes-lancamento',
        'restos-a-pagar-rap',
        'recolhimento-proprio-gru',
        'credito-disponivel-mes-lancamento',
        'provisionamentos'
      ];
      const targets = reports.filter(report => slugs.includes(report.slug));
      const matchesIndex = (report, doc) => Boolean(doc && typeof doc === 'object'
        && doc.slug === report.slug
        && (!report.date_iso || doc.date_iso === report.date_iso)
        && (!report.metadata?.hash_conteudo || doc.metadata?.hash_conteudo === report.metadata.hash_conteudo));
      // The optional core is an exact projection, not another financial source.
      // Legacy indexes lack a schema/hash; go directly to the existing fallback.
      if (indexData?.schema_version && targets.every(report => report.date_iso && report.metadata?.hash_conteudo)) {
        try {
          const response = await fetch('data/dashboard-core.json');
          if (response.ok) {
            const core = await response.json();
            const entries = core?.reports;
            if (core?.core_version === '1' && core?.summary_version === '1'
              && core.schema_version === indexData.schema_version
              && core.generated_at === indexData.generated_at
              && entries && typeof entries === 'object' && !Array.isArray(entries)
              && Object.keys(entries).length === targets.length
              && targets.every(report => matchesIndex(report, entries[report.slug])
                && Array.isArray(entries[report.slug]?.series_data?.series))) {
              financialReports = Object.fromEntries(targets.map(report => [report.slug, entries[report.slug]]));
              return;
            }
          }
        } catch (error) {
          console.warn('Núcleo do painel indisponível; usando resumo integral.', error);
        }
      }
      // O resumo e opcional, com versao e horario consistentes com o indice.
      // Checkouts antigos continuam consumindo os JSONs completos sem modificacoes.
      try {
        const summaryResponse = await fetch('data/dashboard-summary.json');
        if (summaryResponse.ok) {
          const summary = await summaryResponse.json();
          const entries = summary?.reports;
          if (summary?.generated_at === indexData?.generated_at
            && summary?.summary_version === '1'
            && entries && targets.every(report => matchesIndex(report, entries[report.slug]))) {
            financialReports = Object.fromEntries(targets.map(report => [report.slug, entries[report.slug]]));
            return;
          }
        }
      } catch (error) {
        console.warn('Resumo compacto indisponivel; usando relatorios completos.', error);
      }
      const loaded = await Promise.all(targets.map(async report => {
        try {
          const [reportResponse, seriesResponse] = await Promise.all([
            fetch(report.json_path),
            report.series_path ? fetch(report.series_path).catch(() => null) : null
          ]);
          if (!reportResponse.ok) return [report.slug, null];
          const doc = await reportResponse.json();
          if (!matchesIndex(report, doc)) return [report.slug, null];
          if (seriesResponse?.ok) doc.series_data = await seriesResponse.json();
          return [report.slug, doc];
        } catch {
          return [report.slug, null];
        }
      }));
      financialReports = Object.fromEntries(loaded.filter(([, doc]) => doc));
    }

    // Report dates are civil dates, not timestamps in the visitor's timezone.
    // The generated status and age are deliberately not used as evidence of freshness.
    function isoDay(value) {
      if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return null;
      const ms = Date.parse(value + 'T00:00:00Z');
      if (!Number.isFinite(ms) || new Date(ms).toISOString().slice(0, 10) !== value) return null;
      return ms / 86400000;
    }

    function brasiliaDay(now = new Date()) {
      if (!Number.isFinite(now.getTime())) return null;
      const parts = new Intl.DateTimeFormat('en-CA', {
        timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit'
      }).formatToParts(now);
      const p = Object.fromEntries(parts.map(part => [part.type, part.value]));
      return isoDay(p.year + '-' + p.month + '-' + p.day);
    }

    function reportPeriodicity(report) {
      return reportDefinitions[report?.slug]?.periodicidade || report?.metadata?.periodicidade;
    }

    function reportFreshness(report, now = new Date()) {
      const metadata = report?.metadata || {};
      const definition = reportDefinitions[report?.slug] || {};
      const periodicity = reportPeriodicity(report);
      const today = brasiliaDay(now);
      const legacy = typeof report?.date === 'string' && report.date.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
      const source = isoDay(report?.date_iso ?? (legacy ? legacy[3] + '-' + legacy[2] + '-' + legacy[1] : null));
      const age = today !== null && source !== null && source <= today ? today - source : null;
      const defaults = { diaria: 1, mensal: 35, anual: 370, historico: null };
      let limit;
      if (Object.prototype.hasOwnProperty.call(definition, 'limite_dias')) {
        limit = definition.limite_dias;
      } else if (Object.prototype.hasOwnProperty.call(defaults, periodicity)) {
        // The Python-generated limit can include a temporary Monday grace period.
        // Restore the base limit from the definition/default rather than freezing it.
        limit = defaults[periodicity];
        if (typeof metadata.limite_dias === 'number' && metadata.limite_dias > (periodicity === 'diaria' ? 2 : (limit ?? Infinity))) {
          limit = metadata.limite_dias;
        }
      } else {
        limit = metadata.limite_dias;
      }
      if (periodicity === 'historico') limit = null;
      if (limit !== null && (!Number.isInteger(limit) || limit < 0)) limit = undefined;
      if (periodicity === 'diaria' && Number.isInteger(limit) && today !== null
          && new Date(today * 86400000).getUTCDay() === 1) limit = Math.max(limit, 2);
      const historical = periodicity === 'historico';
      const recurring = !historical && (Object.prototype.hasOwnProperty.call(defaults, periodicity)
        || (typeof periodicity === 'string' && Boolean(periodicity.trim()) && Number.isInteger(limit)));
      const status = age === null ? 'indisponivel'
        : historical ? 'historico'
          : !recurring || !Number.isInteger(limit) ? 'indisponivel'
            : age <= limit ? 'atualizado' : 'desatualizado';
      return { age, limit: limit ?? null, status, historical, recurring };
    }

    function reportStatus(report) { return reportFreshness(report).status; }
    function reportAge(report) { return reportFreshness(report).age; }
    function reportLimit(report) { return reportFreshness(report).limit; }

    function summarizeFreshness(items, now = new Date()) {
      const counts = { total: items.length, historical: 0, historicalUnknown: 0, recurring: 0,
        updated: 0, stale: 0, unknown: 0, unclassified: 0 };
      for (const report of items) {
        const freshness = reportFreshness(report, now);
        if (freshness.historical) {
          counts.historical++;
          if (freshness.status === 'indisponivel') counts.historicalUnknown++;
        } else if (freshness.recurring) {
          counts.recurring++;
          if (freshness.status === 'atualizado') counts.updated++;
          else if (freshness.status === 'desatualizado') counts.stale++;
          else counts.unknown++;
        } else {
          counts.unclassified++;
        }
      }
      return counts;
    }

    function renderFreshnessNotice() {
      const notice = byId('financeFreshnessNotice');
      const now = new Date();
      lastFreshnessDay = brasiliaDay(now);
      const counts = summarizeFreshness(reports, now);
      const { stale, unknown, unclassified, historicalUnknown } = counts;
      if (notice) {
        const parts = [];
        if (stale) parts.push(stale + ' relatório(s) fora da periodicidade esperada');
        if (unknown) parts.push(unknown + ' relatório(s) recorrente(s) com atualidade não verificável');
        if (unclassified) parts.push(unclassified + ' relatório(s) sem periodicidade verificável');
        if (historicalUnknown) parts.push(historicalUnknown + ' relatório(s) histórico(s) com data não verificável');
        notice.textContent = parts.length ? parts.join(' · ') + '. Confira as datas e os avisos antes de utilizar os valores.' : '';
        notice.hidden = !parts.length;
      }
      const stamp = indexData?.generated_at;
      const validStamp = typeof stamp === 'string' && Number.isFinite(Date.parse(stamp));
      setText('dataGenerationStatus', validStamp
        ? 'Geração do índice financeiro: ' + new Intl.DateTimeFormat('pt-BR', {
            timeZone: 'America/Sao_Paulo', dateStyle: 'short', timeStyle: 'short'
          }).format(new Date(stamp)) + ' (Brasília). Não comprova a última execução da coleta.'
        : 'Data de geração do índice financeiro indisponível.');
      return counts;
    }

    function refreshFreshnessIfDayChanged() {
      if (!indexData || brasiliaDay() === lastFreshnessDay) return;
      renderReportCatalog();
      if (lastManagementValues) renderManagementAlerts(lastManagementValues);
    }

    function describeWorkflowRun(run) {
      if (!run || typeof run !== 'object') return 'Sem execução verificável';
      const labels = { success: 'Sucesso', failure: 'Falha', cancelled: 'Cancelada',
        timed_out: 'Tempo excedido', skipped: 'Ignorada', action_required: 'Ação necessária',
        neutral: 'Neutra', stale: 'Interrompida' };
      const state = run.status === 'completed' ? (labels[run.conclusion] || 'Conclusão não reconhecida')
        : ['queued', 'in_progress', 'waiting', 'requested', 'pending'].includes(run.status)
          ? 'Em andamento ou aguardando' : 'Estado não reconhecido';
      const stamp = typeof run.updated_at === 'string' && Number.isFinite(Date.parse(run.updated_at))
        ? ' · ' + new Intl.DateTimeFormat('pt-BR', {
            timeZone: 'America/Sao_Paulo', dateStyle: 'short', timeStyle: 'short'
          }).format(new Date(run.updated_at)) + ' (Brasília)' : '';
      return state + stamp;
    }

    function workflowRunAgeLabel(ms) {
      const minutes = Math.floor(ms / 60000);
      const hours = Math.floor(minutes / 60);
      return hours ? hours + 'h ' + (minutes % 60) + 'min' : minutes + 'min';
    }

    function describeOperationalWorkflow(runs, policy, now = new Date()) {
      const current = now.getTime();
      if (!Array.isArray(runs) || !Number.isFinite(current)) return 'Histórico operacional não verificável';
      const timestamp = value => {
        if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(value)) return null;
        const parsed = Date.parse(value);
        return Number.isFinite(parsed) && parsed <= current ? parsed : null;
      };
      const operational = runs.filter(run => run && run.head_branch === 'main'
        && policy.events.includes(run.event));
      const dated = operational.map(run => ({run, created:timestamp(run.created_at)}));
      const missingDate = dated.filter(item => item.created === null).length;
      const ordered = dated.filter(item => item.created !== null).sort((a,b)=>b.created-a.created);
      if (!ordered.length) return 'Sem execução operacional com data verificável na amostra de até 10 execuções';
      const latest = ordered[0];
      const age = current-latest.created;
      const parts = [describeWorkflowRun(latest.run), 'último registro há ' + workflowRunAgeLabel(age)];
      if (age > policy.warningHours*3600000) {
        parts.push('ATENÇÃO: intervalo acima de ' + policy.warningHours + 'h (referência do agendamento: ' + policy.intervalHours + 'h)');
      }
      if (missingDate) parts.push('há registro(s) sem horário verificável');
      const successes = ordered.filter(item => item.run.status === 'completed' && item.run.conclusion === 'success')
        .map(item=>({updated:timestamp(item.run.updated_at),created:item.created}))
        .filter(item=>item.updated !== null && item.updated >= item.created)
        .sort((a,b)=>b.updated-a.updated);
      if (successes.length) {
        const successAge = current-successes[0].updated;
        parts.push('último sucesso verificável há ' + workflowRunAgeLabel(successAge)
          + (successAge > policy.warningHours*3600000 ? ' (acima do intervalo de atenção)' : ''));
      } else {
        parts.push('sem sucesso verificável na amostra consultada');
      }
      return parts.join(' · ');
    }

    async function checkWorkflowHealth() {
      const button = byId('workflowCheckButton');
      const result = byId('workflowCheckResult');
      if (!button || !result || button.disabled) return;
      button.disabled = true;
      result.textContent = 'Consultando as execuções operacionais públicas de cada automação...';
      // These thresholds are attention signals, not service guarantees.
      // Retention's PR audits are not scheduled operational reviews.
      const workflows = [
        ['Coleta de e-mails', 'email_processor.yml', {intervalHours:1,warningHours:3,events:['schedule','workflow_dispatch','push']}],
        ['Retenção', 'scheduled_retention_review.yml', {intervalHours:24,warningHours:48,events:['schedule','workflow_dispatch']}]
      ];
      const now = new Date();
      try {
        const descriptions = await Promise.all(workflows.map(async ([label, file, policy]) => {
          try {
            const url = 'https://api.github.com/repos/guimig/EmailBackupHub/actions/workflows/' + file + '/runs?branch=main&per_page=10';
            const options = { headers: { Accept: 'application/vnd.github+json' }, cache: 'no-store' };
            if (typeof AbortSignal !== 'undefined' && typeof AbortSignal.timeout === 'function') options.signal = AbortSignal.timeout(10000);
            const response = await fetch(url, options);
            if (!response.ok) throw new Error('HTTP ' + response.status);
            const payload = await response.json();
            return label + ': ' + describeOperationalWorkflow(payload.workflow_runs, policy, now);
          } catch {
            return label + ': estado não verificável (consulte o histórico de execuções)';
          }
        }));
        result.textContent = descriptions.join(' | ') + '. A amostra considera até 10 execuções; os intervalos são sinais de atenção, não SLA. O sucesso da automação não comprova recebimento, atualidade ou completude dos relatórios.';
      } finally {
        button.disabled = false;
      }
    }

    function renderReportCatalog() {
      const rows = filteredReports();
      const counts = renderFreshnessNotice();
      byId('totalReports').textContent = counts.total;
      byId('updatedReports').textContent = counts.updated;
      byId('staleReports').textContent = counts.stale;
      setText('historicalReports', 'Históricos: ' + counts.historical + (counts.unclassified ? ' · ' + counts.unclassified + ' sem periodicidade verificável' : ''));
      setText('recurringReports', 'atualizados de ' + counts.recurring + (counts.recurring === 1 ? ' recorrente' : ' recorrentes'));
      setText('unknownFreshnessReports', counts.unknown ? counts.unknown + ' recorrente(s) com atualidade não verificável' : '');
      byId('qualityIssues').textContent = reports.filter(report => !qualitySummary(report).ok).length;
      const searchingContent = catalogSearchMode() === 'content' && Boolean(catalogSearchTerm());
      const pending = searchingContent && searchIndexState !== 'ready';
      const searchStatus = byId('catalogSearchStatus');
      const exportButton = byId('exportCsv');
      if (exportButton) exportButton.disabled = pending;
      const notice = searchingContent && searchIndexState === 'loading'
        ? 'Carregando conteúdo indexado; resultados provisórios por título e data.'
        : searchingContent && searchIndexState === 'error'
          ? 'Pesquisa por conteúdo indisponível ou incompatível. Selecione título e data para exportar os resultados disponíveis, ou alterne o modo para tentar novamente.'
          : searchingContent && searchIndexState === 'ready' && !searchIndexHasHash
            ? 'Índice textual legado: data e caminhos conferidos; revisão na mesma data não verificável.'
            : '';
      if (searchStatus) {
        searchStatus.textContent = notice;
        searchStatus.hidden = !notice;
      }
      const searchNotice = pending ? '<tr><td colspan="7">Resultados por título e data enquanto o conteúdo não está disponível.</td></tr>' : '';
      const emptyNotice = !rows.length && !searchNotice
        ? '<tr><td colspan="7">Nenhum relatório corresponde aos filtros escolhidos.</td></tr>' : '';
      byId('rows').innerHTML = searchNotice + emptyNotice + rows.map(report => {
        const favorite = catalogState.favorites.includes(report.slug);
        const unread = catalogState.unread.includes(report.slug);
        const validFavorite = Catalog && Catalog.validSlug(report.slug);
        const star = validFavorite
          ? `<button type="button" class="catalog-favorite" data-favorite-report="${escapeHtml(report.slug)}"
              aria-pressed="${favorite}" title="${favorite ? 'Retirar dos favoritos' : 'Adicionar aos favoritos'}"
              aria-label="${favorite ? 'Retirar dos favoritos:' : 'Adicionar aos favoritos:'} ${escapeHtml(report.displayTitle)}">${favorite ? '★' : '☆'}</button>`
          : '';
        const newLabel = unread ? '<span class="catalog-new">Novo neste catálogo</span>' : '';
        const htmlPath = safeCatalogLink(report.html_path);
        const sourcePresentation = EmailBackupHub.describeSource?.(report) || {catalogLabel: 'Fonte HTML', notice: ''};
        const jsonPath = safeCatalogLink(report.json_path);
        const seriesPath = safeCatalogLink(report.series_path);
        return `
        <tr>
          <td><div class="catalog-row-title">${star}<span>
            <a href="report-viewer.html?report=${encodeURIComponent(jsonPath)}">${escapeHtml(report.displayTitle)}</a>${newLabel}
          </span></div></td>
          <td title="${escapeHtml(Exercise?.dateEvidence?.(report).label || 'Origem da data não comprovada')}">${escapeHtml(report.date)}<small class="catalog-exercise">${escapeHtml(Exercise?.reference(report).label || 'Exercício não confirmado')}</small></td>
          <td><span class="tag">${escapeHtml(reportPeriodicity(report) || 'não informada')}</span></td>
          <td class="${reportStatus(report) === 'atualizado' ? 'ok' : reportStatus(report) === 'historico' ? '' : 'bad'}">${escapeHtml(({ historico: 'histórico (sem prazo)', indisponivel: 'indisponível' })[reportStatus(report)] || reportStatus(report))}</td>
          <td>${reportAge(report) === null ? '—' : escapeHtml(reportAge(report)) + ' dias'}${reportLimit(report) != null ? ` / limite ${escapeHtml(reportLimit(report))}` : ''}</td>
          <td>${qualityBadges(report)}</td>
          <td><a href="${escapeHtml(htmlPath)}"${sourcePresentation.notice ? ` title="${escapeHtml(sourcePresentation.notice)}"` : ''}>${escapeHtml(sourcePresentation.catalogLabel)}</a> | <a href="${escapeHtml(jsonPath)}">JSON</a> | <a href="${escapeHtml(seriesPath)}">Série</a></td>
        </tr>`;
      }).join('');
    }

    function safeCatalogLink(input) {
      const path = String(input || '').trim();
      if (!path || /^(?:[a-z][a-z0-9+.-]*:|\/\/|\/)/i.test(path)
        || /(?:^|\/)\.\.(?:\/|$)/.test(path) || /[\\<>"'\r\n]/.test(path)) return '#';
      return path;
    }

    function renderFinancialSummary() {
      const committed = firstValue([
        metricValue('despesas-empenhadas-liquidadas-e-pagas-mes-lancamento', 'empenhado', ['Valor 7']),
        metricValue('saldos-de-empenhos-do-exercicio-conta-contabil', 'empenhado', ['Empenhado'])
      ]);
      const liquidated = firstValue([
        metricValue('despesas-empenhadas-liquidadas-e-pagas-mes-lancamento', 'liquidado', ['Valor 8']),
        sumAudit('Despesas liquidadas', [
          metricValue('saldos-de-empenhos-do-exercicio-conta-contabil', 'pago', ['Valor 10']),
          metricValue('saldos-de-empenhos-do-exercicio-conta-contabil', 'liquidado_a_pagar', ['Valor 9'])
        ])
      ]);
      const paid = firstValue([
        metricValue('saldos-de-empenhos-do-exercicio-conta-contabil', 'pago', ['Valor 10']),
        metricValue('despesas-empenhadas-liquidadas-e-pagas-mes-lancamento', 'pago', ['Valor 9'])
      ]);
      // Rates are only derived from one audited extraction of the expenditure report.
      // Independent KPIs above may use other explicitly identified fallback sources.
      const stagesDoc = financialReports['despesas-empenhadas-liquidadas-e-pagas-mes-lancamento'];
      const stageKeys = ['empenhado', 'liquidado', 'pago'];
      const stageAudited = Boolean(stagesDoc && stagesDoc.quality?.ok !== false
        && stageKeys.every(key => Number.isFinite(stagesDoc.metrics?.[key])
          && stagesDoc.metrics_meta?.[key]?.status === 'ok'
          && !stagesDoc.metrics_meta?.[key]?.fallback));
      const provisionGaugeModel = window.EmailBackupHubFinancialCharts?.buildCommitmentProvisionRatio(
        financialReports['provisionamentos'], stagesDoc
      ) || { ok: false, reason: 'Comparação indisponível.' };
      const stageModel = window.EmailBackupHubFinancialCharts?.buildExpenseStages(
        stageAudited ? {
          committed: stagesDoc.metrics.empenhado,
          liquidated: stagesDoc.metrics.liquidado,
          paid: stagesDoc.metrics.pago
        } : null,
        { audited: stageAudited, quality: stagesDoc?.quality?.ok !== false, date: stagesDoc?.date_iso }
      ) || { ok: false, reason: 'Modelo de execução indisponível.' };
      const rapPaid = metricValue('restos-a-pagar-rap', 'rap_pago', ['Valor 11']);
      const rapPayable = metricValue('restos-a-pagar-rap', 'rap_a_pagar', ['Valor 12']);
      const gru = metricValue('recolhimento-proprio-gru', 'gru_arrecadada', ['last']);
      const provisioned = metricValue('provisionamentos', 'provisionado', ['last']);
      const credit = metricValue('credito-disponivel-mes-lancamento', 'credito_disponivel', ['last']);
      const rapTotal = sumAudit('Restos a pagar total', [rapPaid, rapPayable]);
      const budget = provisioned;
      // Do not compute stage ratios from different reports, filters or periods.
      const paidRatio = auditValue(stageModel.ok ? stageModel.rates.paidOfLiquidated : null, stageModel.reason);
      const rapPaidRatio = ratio(rapPaid, rapTotal);
      const provisionOpen = subtractAudit('Saldo estimado a empenhar', provisioned, committed);

      setText('budgetBase', formatMoney(budget));
      setText('creditAvailable', formatMoney(credit));
      setText('rapTotal', formatMoney(rapPayable));
      setText('gruCollected', formatMoney(gru));
      setText('financePanelDate', latestFinancialDate());
      [
        ['budgetReportLink', 'budgetCardLink', 'provisionamentos'],
        ['creditReportLink', 'creditCardLink', 'credito-disponivel-mes-lancamento'],
        ['rapReportLink', 'rapCardLink', 'restos-a-pagar-rap'],
        ['gruReportKpiLink', 'gruCardLink', 'recolhimento-proprio-gru']
      ].forEach(([elementId, cardLinkId, slug]) => {
        const link = byId(elementId);
        const cardLink = byId(cardLinkId);
        const url = chartSourceUrl(slug);
        if (link) {
          if (url) link.href = url;
          else link.removeAttribute('href');
          link.hidden = !url;
        }
        if (cardLink) {
          if (url) {
            cardLink.href = url;
            cardLink.removeAttribute('aria-disabled');
          } else {
            cardLink.removeAttribute('href');
            cardLink.setAttribute('aria-disabled', 'true');
          }
        }
      });

      const rapCompositionValid = isAvailable(rapPaid) && isAvailable(rapPayable)
        && valueOf(rapPaid) >= 0 && valueOf(rapPayable) >= 0 && valueOf(rapTotal) > 0;
      setText('rapShareValue', rapCompositionValid ? formatPercent(rapPaid, rapTotal) : '-');
      setText('rapShareMeaning', rapCompositionValid
        ? 'do total de RAP acompanhado já foi pago'
        : 'percentual indisponível: total nulo, negativo ou não auditável');
      setText('gruValue', formatMoney(gru));
      setText('committedGaugeValue', stageModel.ok
        ? formatPercent(stageModel.liquidated, stageModel.committed) : '-');
      setText('liquidatedGaugeValue', stageModel.ok
        ? formatPercent(stageModel.paid, stageModel.liquidated) : '-');
      setText('openGaugeValue', stageModel.ok && stageModel.liquidated > 0
        ? formatPercent(stageModel.unpaidLiquidated, stageModel.liquidated) : '-');
      setText('provisionGaugeValue', provisionGaugeModel.ok
        ? (provisionGaugeModel.value * 100).toLocaleString('pt-BR', {minimumFractionDigits: 1, maximumFractionDigits: 1}) + '%' : '-');
      byId('provisionGaugeValue').title = provisionGaugeModel.reason;
      byId('provisionGauge').title = provisionGaugeModel.reason;

      renderStageInterpretation(stageModel);
      renderExpenseComparison('expenseTrendChart', { committed, liquidated, paid }, stageModel);
      renderRapHistory('rapStackChart', { rapPaid, rapPayable });
      renderHalfGauge('committedGauge', stageModel.ok ? stageModel.rates.liquidatedOfCommitted : null);
      renderHalfGauge('liquidatedGauge', stageModel.ok ? stageModel.rates.paidOfLiquidated : null);
      renderHalfGauge('openGauge', stageModel.ok && stageModel.liquidated > 0
        ? stageModel.unpaidLiquidated / stageModel.liquidated : null);
      renderHalfGauge('provisionGauge', provisionGaugeModel.ok ? provisionGaugeModel.value : null);
      configureStageGaugeDetails(provisionGaugeModel, stageModel);
      // RAP controls retain their own selected visual state.
      for (const item of document.querySelectorAll('.rap-composition-item')) {
        item.setAttribute('role', 'button');
        item.setAttribute('tabindex', '0');
        item.setAttribute('aria-pressed', 'false');
        item.dataset.chartSelectable = '1';
      }
      updateDashboardInsights({ budget, credit, rapTotal, rapPaid, rapPayable, gru, committed, liquidated, paid, provisioned, provisionOpen, rapPaidRatio, stageModel });
      updateGraphInsights({ budget, credit, rapTotal, rapPaid, rapPayable, gru, committed, liquidated, paid, provisioned, provisionOpen, stageModel });
      lastManagementValues = { budget, credit, rapTotal, rapPaid, rapPayable, gru, committed, liquidated, paid, provisioned, provisionGaugeModel };
      renderManagementAlerts(lastManagementValues);
      renderedDetailViews.clear();
      renderActiveDetailView();
    }

    // O resumo compacto não inclui linhas detalhadas; carregar a origem para conferir os GNDs.
    let provisionDetailState = { key: '', status: 'idle', document: null };
    async function renderProvisionComposition() {
      const chart = byId('provisionCompositionChart');
      const detail = byId('provisionCompositionDetail');
      const link = byId('provisionCompositionLink');
      const actionsChart = byId('provisionActionsChart');
      const actionsDetail = byId('provisionActionsDetail');
      const actionsLink = byId('provisionActionsLink');
      const renderer = window.EmailBackupHubProvisions;
      const source = financialReports['provisionamentos'];
      const url = chartSourceUrl('provisionamentos');
      for (const target of [link, actionsLink]) {
        if (!target) continue;
        if (url) target.href = url;
        else target.removeAttribute('href');
        target.hidden = !url;
      }
      if (!chart || !actionsChart || !renderer) return;
      const showUnavailable = reason => {
        renderer.render(chart, { ok: false, reason }, detail);
        renderer.renderActions(actionsChart, { ok: false, reason }, actionsDetail);
      };
      const id = String(source?.metadata?.hash_conteudo || '') + ':'
        + String(source?.date_iso || '') + ':' + String(source?.metrics?.provisionado ?? '');
      if (!source || id === '::') {
        showUnavailable('Relatório de provisões não disponível.');
        return;
      }
      if (provisionDetailState.key !== id) {
        provisionDetailState = { key: id, status: 'loading', document: null };
        chart.innerHTML = '<p class="chart-empty">Conferindo grupos de despesa…</p>';
        const loadingKey = id;
        try {
          const report = reports.find(item => item.slug === 'provisionamentos');
          if (!report?.json_path) throw Error('Relatório de origem não encontrado no catálogo.');
          const response = await fetch(report.json_path);
          if (!response.ok) throw Error('HTTP ' + response.status);
          const document = await response.json();
          if (provisionDetailState.key !== loadingKey) return;
          provisionDetailState = { key: id, status: 'ready', document };
        } catch (error) {
          if (provisionDetailState.key !== loadingKey) return;
          provisionDetailState = { key: id, status: 'error', document: null };
          console.warn('Não foi possível conferir os provisionamentos:', error);
        }
      }
      if (provisionDetailState.status === 'loading') return;
      if (provisionDetailState.status !== 'ready') {
        showUnavailable('Falha ao carregar o relatório detalhado para conciliação.');
        return;
      }
      const model = renderer.buildModel(provisionDetailState.document, source);
      renderer.render(chart, model, detail);
      const actionModel = renderer.buildActionsModel(provisionDetailState.document, source);
      renderer.renderActions(actionsChart, actionModel, actionsDetail);
    }

    function configureStageGaugeDetails(provisionModel, stageModel) {
      const specs = [
        {
          id: 'provisionGauge', label: 'Empenhado / provisionado',
          valid: provisionModel?.ok,
          numerator: provisionModel?.committed, denominator: provisionModel?.provisioned,
          explanation: 'Relação indicativa entre dois relatórios; não constitui taxa formal de utilização orçamentária. '
            + (provisionModel?.reason || '')
        },
        {
          id: 'committedGauge', label: 'Liquidado / empenhado',
          valid: stageModel?.ok, numerator: stageModel?.liquidated,
          denominator: stageModel?.committed,
          explanation: 'Parcela dos empenhos já liquidada, na mesma posição auditada. Não mede prazo de pagamento.'
        },
        {
          id: 'liquidatedGauge', label: 'Pago / liquidado',
          valid: stageModel?.ok && stageModel.liquidated > 0,
          numerator: stageModel?.paid, denominator: stageModel?.liquidated,
          explanation: 'Parcela das despesas liquidadas já paga, na mesma posição auditada.'
        },
        {
          id: 'openGauge', label: 'Liquidado ainda não pago',
          valid: stageModel?.ok && stageModel.liquidated > 0,
          numerator: stageModel?.unpaidLiquidated, denominator: stageModel?.liquidated,
          explanation: 'Diferença entre liquidado e pago no exercício, sobre o total liquidado; não é RAP.'
        }
      ];
      const detail = byId('stageGaugeDetail');
      if (detail) {
        detail.hidden = true;
        detail.textContent = '';
      }
      for (const spec of specs) {
        const card = byId(spec.id)?.closest('.stage-gauge-card');
        if (!card) continue;
        const reason = spec.id === 'provisionGauge' ? provisionModel?.reason : stageModel?.reason;
        const money = spec.valid
          ? formatMoney(spec.numerator) + ' de ' + formatMoney(spec.denominator)
          : 'Valores nominais indisponíveis: ' + (reason || 'denominador nulo ou base não auditável');
        const percentage = byId(spec.id + 'Value')?.textContent || '-';
        const description = spec.label + ': ' + percentage + '. ' + money + '. '
          + (spec.valid ? spec.explanation : 'Consulte o relatório de origem.');
        card.dataset.stageDetail = description;
        card.title = description + ' Selecione para consultar o detalhamento.';
        card.setAttribute('role', 'button');
        card.setAttribute('tabindex', '0');
        card.setAttribute('aria-pressed', 'false');
        card.setAttribute('aria-label', description + ' Pressione Enter ou Espaço para expandir.');
        card.setAttribute('aria-controls', 'stageGaugeDetail');
        card.dataset.chartSelectable = '1';
        const gauge = byId(spec.id);
        if (gauge) gauge.title = description;
      }
    }

    function renderStageInterpretation(model) {
      const banner = byId('stagesInterpretation');
      if (!banner) return;
      if (model?.ok) {
        banner.hidden = true;
        banner.textContent = '';
        banner.dataset.state = 'available';
      } else {
        banner.hidden = false;
        banner.textContent = 'Comparação entre etapas indisponível: '
          + (model?.reason || 'dados não auditáveis na mesma posição.');
        banner.dataset.state = 'unavailable';
      }
    }

    function setInsight(anchorId, title, text) {
      const card = byId(anchorId)?.closest('.kpi-card, .chart-card');
      if (!card) return;
      card.dataset.insightTitle = title;
      card.dataset.insightText = text;
      card.title = title + '. ' + text;
      const cardLink = card.querySelector('.kpi-card-main');
      if (cardLink) {
        const instruction = cardLink.hasAttribute('href')
          ? 'Clique para consultar o relatório de origem. '
          : 'Relatório de origem indisponível no catálogo. ';
        cardLink.title = instruction + text;
        cardLink.setAttribute('aria-label', title + ': ' + text + ' ' + instruction);
      } else {
        card.tabIndex = 0;
      }
    }

    function setElementInsight(id, title, text) {
      const element = byId(id);
      if (!element) return;
      element.tabIndex = 0;
      element.dataset.insightTitle = title;
      element.dataset.insightText = text;
      element.title = text;
    }

    function grandTotalRow(doc) {
      const totals = doc?.totals || [];
      const firstColumn = doc?.columns?.[0];
      const grand = totals.filter(total => ['total', 'total geral'].includes(normalize(total.label || '')) || ['total', 'total geral'].includes(normalize(total.raw?.[firstColumn] || '')));
      if (grand.length) return grand[grand.length - 1].raw || grand[grand.length - 1].values || null;
      const typedTotals = (doc?.row_types || []).filter(item => item.type === 'total' && ['total', 'total geral'].includes(normalize(item.raw?.[firstColumn] || ''))).map(item => item.raw || item);
      if (typedTotals.length) return typedTotals[typedTotals.length - 1];
      return null;
    }

    function renderTreemap(id, legendId, items) {
      const top = items.slice(0, 4);
      byId(id).innerHTML = `<div class="treemap">${top.map(item => `<div class="tree-cell" title="${escapeHtml(item.label)}">${escapeHtml(shortLabel(item.label))}</div>`).join('')}</div>`;
      byId(legendId).innerHTML = top.map((item, index) => `<span><i class="legend-dot" style="background:${['var(--accent)', 'var(--tree-2)', 'var(--tree-3)', 'var(--tree-4)'][index]}"></i>${escapeHtml(shortLabel(item.label))}</span>`).join('');
    }

    function shortLabel(value) {
      const text = String(value || '').replace(/\s+/g, ' ').trim();
      return text.length > 28 ? `${text.slice(0, 25)}...` : text;
    }

    function sumReport(slug, columnPatterns) {
      const doc = financialReports[slug];
      if (!doc) return null;
      const rows = doc.totals?.length ? doc.totals.map(total => total.raw || total.values || {}) : (doc.rows || []);
      let total = 0;
      let matched = false;
      for (const row of rows) {
        for (const [column, value] of Object.entries(row)) {
          if (!matchesAnyColumn(column, columnPatterns)) continue;
          const number = parseBrNumber(value);
          if (Number.isFinite(number)) {
            total += number;
            matched = true;
          }
        }
      }
      return matched ? total : null;
    }

    function matchesAnyColumn(column, patterns) {
      const normalizedColumn = normalize(column);
      return patterns.some(parts => parts.every(part => normalizedColumn.includes(normalize(part))));
    }

    function parseBrNumber(value) {
      if (typeof value === 'number') return Number.isFinite(value) ? value : null;
      let text = String(value ?? '').trim();
      const negative = text.startsWith('(') && text.endsWith(')');
      if (negative) text = text.slice(1, -1).trim();
      text = text.replace(/^R\$\s*/i, '').replace(/\s*%$/, '').trim();
      if (!/^[+-]?(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)$/.test(text)) return null;
      if (text.includes(',')) text = text.replace(/\./g, '').replace(',', '.');
      else if (/^[+-]?\d{1,3}(?:\.\d{3})+$/.test(text)) text = text.replace(/\./g, '');
      const number = Number(text);
      return Number.isFinite(number) ? (negative ? -number : number) : null;
    }

    function auditValue(value, source = 'Origem nao informada.', fallback = false) {
      return { value: Number.isFinite(value) ? value : null, source, fallback };
    }

    function valueOf(item) {
      return Number.isFinite(item?.value) ? item.value : (Number.isFinite(item) ? item : null);
    }

    function isAvailable(item) {
      return Number.isFinite(valueOf(item));
    }

    function sourceDate(doc, item) {
      return item?.date || doc?.date || 'data indisponivel';
    }

    function latestSeriesMetric(doc, metric) {
      const series = doc?.series_data?.series || [];
      for (let index = series.length - 1; index >= 0; index -= 1) {
        const item = series[index];
        if (item?.date_iso !== doc?.date_iso || item?.hash_conteudo !== doc?.metadata?.hash_conteudo) continue;
        const value = item?.metrics?.[metric];
        if (Number.isFinite(value) && metricIsReliable(item, metric, doc?.slug)) return { value, date: item.date || item.date_iso, meta: item?.metrics_meta?.[metric] };
      }
      return null;
    }

    function metricIsReliable(item, metric, slug = '') {
      if (item?.metrics_quality && item.metrics_quality.ok === false) return false;
      const meta = item?.metrics_meta?.[metric];
      if (slug === 'restos-a-pagar-rap') {
        return Boolean(meta && meta.status === 'ok' && (meta.source || meta.method));
      }
      return !meta || meta.status === 'ok';
    }

    function reportLabel(slug) {
      return EmailBackupHub.reportDefinition(reportDefinitions, slug).title || friendlyNames[slug] || financialReports[slug]?.title || slug;
    }

    function metricValue(slug, metric, fallbackColumns = []) {
      const doc = financialReports[slug];
      if (!doc) return auditValue(null, `Relatorio ausente: ${reportLabel(slug)}.`);
      const reportMetric = metricFromReport(doc, slug, metric);
      if (isAvailable(reportMetric)) return reportMetric;
      if (doc?.metrics_meta?.[metric]?.status && doc.metrics_meta[metric].status !== 'ok') return reportMetric;
      const seriesMetric = latestSeriesMetric(doc, metric);
      if (seriesMetric) {
        const meta = seriesMetric.meta || {};
        const line = meta.line ? ` linha: ${meta.line};` : '';
        const column = meta.column ? ` coluna: ${meta.column};` : '';
        return auditValue(seriesMetric.value, `Fonte: ${reportLabel(slug)}; data: ${sourceDate(doc, seriesMetric)}; metrica: ${metric}; origem: data/series;${line}${column}`, Boolean(meta.fallback));
      }
      if (slug === 'restos-a-pagar-rap') {
        const reportMetric = metricFromReport(doc, slug, metric);
        if (isAvailable(reportMetric)) return reportMetric;
        const issueText = rapMetricIssue(metric);
        return auditValue(null, issueText || `RAP indisponivel: ${metric}. Metrica exige origem auditavel no JSON.`);
      }
      for (const column of fallbackColumns) {
        const fallback = totalValue(slug, column);
        if (isAvailable(fallback)) {
          const positional = /^Valor\s+\d+$/i.test(column);
          const note = positional ? ' Fallback posicional: coluna tecnica, auditoria limitada.' : ' Fallback: coluna/linha de total do JSON do relatorio.';
          return auditValue(fallback.value, `${fallback.source}${note}`, true);
        }
      }
      return auditValue(null, `Dado indisponivel: ${reportLabel(slug)}; metrica: ${metric}.`);
    }

    function rapPositionHasIdentity(point) {
      return typeof point?.date_iso === 'string' && Boolean(point.date_iso)
        && typeof point?.hash_conteudo === 'string' && Boolean(point.hash_conteudo);
    }

    function rapPositionMatchesCurrent(doc, point) {
      const current = {date_iso:doc?.date_iso,hash_conteudo:doc?.metadata?.hash_conteudo};
      return rapPositionHasIdentity(current) && rapPositionHasIdentity(point)
        && point.date_iso === current.date_iso && point.hash_conteudo === current.hash_conteudo;
    }

    function rapMetricIssue(metric) {
      const doc = financialReports['restos-a-pagar-rap'];
      const reportMeta = doc?.metrics_meta?.[metric];
      if (reportMeta && reportMeta.status !== 'ok') return reportMeta.reason || 'Metrica de RAP insegura.';
      if (doc?.metrics && metric in doc.metrics && !(reportMeta?.status === 'ok' && (reportMeta.source || reportMeta.method))) {
        return 'Metrica de RAP sem origem auditavel no JSON do relatorio.';
      }
      // Only the exact source revision can explain the current position.
      // Older dates and other revisions of the same date are not evidence
      // about the current totals. Keep their quality in a separate summary.
      const series = doc?.series_data?.series || [];
      for (let index = series.length - 1; index >= 0; index -= 1) {
        const point = series[index];
        if (!rapPositionMatchesCurrent(doc, point)) continue;
        const meta = point?.metrics_meta?.[metric];
        if (meta && meta.status !== 'ok') return meta.reason || 'Metrica de RAP insegura na serie.';
        if (point?.metrics && metric in point.metrics && !(meta?.status === 'ok' && (meta.source || meta.method))) {
          return 'Metrica de RAP sem origem auditavel na serie.';
        }
        if (point?.metrics_quality?.ok === false) return 'Qualidade das metricas da posicao atual de RAP nao aprovada.';
      }
      const qualityIssues = doc?.quality?.issues || [];
      if (qualityIssues.some(issue => String(issue).startsWith('rap_metric_'))) return qualityIssues.join(', ');
      return null;
    }

    function rapHistoryQuality(doc) {
      const result = {other_positions:0,incomplete_positions:0,unverified_identity_positions:0};
      const current = {date_iso:doc?.date_iso,hash_conteudo:doc?.metadata?.hash_conteudo};
      for (const point of doc?.series_data?.series || []) {
        if (rapPositionMatchesCurrent(doc, point)) continue;
        if (!rapPositionHasIdentity(current) || !rapPositionHasIdentity(point)) {
          result.unverified_identity_positions++;
          continue;
        }
        result.other_positions++;
        const incomplete = point.metrics_quality?.ok === false
          || ['rap_pago','rap_a_pagar'].some(metric => {
            const meta = point.metrics_meta?.[metric];
            return !Number.isFinite(point.metrics?.[metric]) || meta?.status !== 'ok' || !(meta.source || meta.method);
          });
        if (incomplete) result.incomplete_positions++;
      }
      return result;
    }

    function metricFromReport(doc, slug, metric) {
      const value = doc?.metrics?.[metric];
      const meta = doc?.metrics_meta?.[metric] || {};
      if (slug === 'restos-a-pagar-rap' && !(meta.status === 'ok' && (meta.source || meta.method))) {
        return auditValue(null, meta.reason || `Metrica RAP sem origem auditavel: ${metric}.`);
      }
      if (!Number.isFinite(value) || (meta.status && meta.status !== 'ok')) {
        return auditValue(null, meta.reason || `Metrica indisponivel no JSON do relatorio: ${metric}.`);
      }
      const line = meta.line ? ` linha: ${meta.line};` : '';
      const column = meta.column ? ` coluna: ${meta.column};` : '';
      return auditValue(value, `Fonte: ${reportLabel(slug)}; data: ${doc.date || 'indisponivel'}; metrica: ${metric}; origem: data/reports;${line}${column}`, Boolean(meta.fallback));
    }

    function firstValue(values) {
      const available = values.find(isAvailable);
      return available || auditValue(null, values.map(auditSource).filter(Boolean).join(' | ') || 'Nenhuma origem disponivel.');
    }

    function setText(id, value) {
      const element = byId(id);
      if (element) element.textContent = value;
    }

    function safeNumber(value) {
      return valueOf(value);
    }

    function ratio(part, total) {
      const numerator = valueOf(part);
      const denominator = valueOf(total);
      if (!Number.isFinite(numerator) || !Number.isFinite(denominator) || denominator <= 0) {
        return auditValue(null, `Percentual indisponivel. Numerador: ${auditSource(part)} Denominador: ${auditSource(total)}`);
      }
      return auditValue(Math.max(0, Math.min(1, numerator / denominator)), `Numerador: ${auditSource(part)} Denominador: ${auditSource(total)}`);
    }

    function sumAudit(label, items) {
      if (!items.every(isAvailable)) return auditValue(null, `${label}: componentes indisponiveis. ${auditSources(items)}`);
      return auditValue(items.reduce((sum, item) => sum + valueOf(item), 0), `${label}. ${auditSources(items)}`);
    }

    function subtractAudit(label, total, part) {
      if (!isAvailable(total) || !isAvailable(part)) return auditValue(null, `${label}: componentes indisponiveis. ${auditSources([total, part])}`);
      return auditValue(Math.max(0, valueOf(total) - valueOf(part)), `${label}. Total: ${auditSource(total)} Parcela: ${auditSource(part)}`);
    }

    function latestFinancialDate() {
      const latest = Object.values(financialReports)
        .map(doc => doc?.date_iso)
        .filter(value => typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value))
        .sort()
        .at(-1);
      return latest
        ? `Último relatório: ${latest.slice(8, 10)}/${latest.slice(5, 7)}/${latest.slice(0, 4)}`
        : 'Data indisponível';
    }

    function totalValue(slug, column) {
      const doc = financialReports[slug];
      const row = grandTotalRow(doc);
      if (!doc) return auditValue(null, `Relatorio ausente: ${reportLabel(slug)}.`);
      if (!row) return auditValue(null, `Linha de total nao encontrada: ${reportLabel(slug)}.`);
      if (column === 'last') {
        const last = lastNumericValue(row);
        return auditValue(last.value, `Fonte: ${reportLabel(slug)}; data: ${doc.date || 'indisponivel'}; linha: total; coluna: ${last.column || 'ultima numerica'}.`, true);
      }
      return auditValue(parseBrNumber(row[column]), `Fonte: ${reportLabel(slug)}; data: ${doc.date || 'indisponivel'}; linha: total; coluna: ${column}.`, /^Valor\s+\d+$/i.test(column));
    }

    function lastNumericValue(row) {
      const entries = Object.entries(row || {}).map(([column, value]) => [column, parseBrNumber(value)]).filter(([, value]) => Number.isFinite(value));
      if (!entries.length) return { value: null, column: null };
      const [column, value] = entries[entries.length - 1];
      return { value, column };
    }

    function unavailableChart(id) {
      byId(id).innerHTML = '<div class="chart-empty">indisponivel</div>';
    }

    function renderTrend(id, values) {
      if (!values.every(isAvailable)) return unavailableChart(id);
      const numbers = values.map(valueOf);
      const max = Math.max(...numbers, 1);
      const points = numbers.map((value, index) => {
        const x = 18 + index * 62;
        const y = 112 - (value / max) * 88;
        return `${x},${y}`;
      }).join(' ');
      byId(id).innerHTML = `
        <svg viewBox="0 0 170 128" width="100%" height="128" role="img" aria-label="Evolucao das despesas">
          <path d="M18 112 L80 112 L142 112" stroke="var(--line)" stroke-width="1"/>
          <polygon points="18,112 ${points} 142,112" fill="var(--chart-fill)"/>
          <polyline points="${points}" fill="none" stroke="var(--accent)" stroke-width="3"/>
          ${numbers.map((value, index) => `<circle cx="${18 + index * 62}" cy="${112 - (value / max) * 88}" r="4" fill="var(--accent-2)"/>`).join('')}
          <text x="18" y="124" font-size="8" fill="var(--muted)">Emp.</text>
          <text x="75" y="124" font-size="8" fill="var(--muted)">Liq.</text>
          <text x="138" y="124" font-size="8" fill="var(--muted)">Pago</text>
        </svg>`;
    }

    function renderDonut(id, values, colors) {
      if (!values.every(isAvailable)) return unavailableChart(id);
      const numbers = values.map(valueOf);
      const total = numbers.reduce((sum, value) => sum + value, 0);
      if (total <= 0) return unavailableChart(id);
      let offset = 25;
      const circles = numbers.map((value, index) => {
        const pct = value / total * 100;
        const circle = `<circle cx="50" cy="50" r="34" fill="none" stroke="${colors[index]}" stroke-width="18" stroke-dasharray="${pct} ${100 - pct}" stroke-dashoffset="${offset}" pathLength="100"/>`;
        offset -= pct;
        return circle;
      }).join('');
      byId(id).innerHTML = `<svg viewBox="0 0 100 100" width="128" height="128" role="img" aria-label="Grafico de rosca">${circles}<circle cx="50" cy="50" r="21" fill="var(--card)"/></svg>`;
    }

    function renderStack(id, paid, payable) {
      if (!isAvailable(paid) || !isAvailable(payable)) return unavailableChart(id);
      const total = valueOf(paid) + valueOf(payable);
      if (total <= 0) return unavailableChart(id);
      const paidPct = valueOf(paid) / total * 100;
      const payablePct = Math.max(0, 100 - paidPct);
      byId(id).innerHTML = `
        <div class="stack-bar" role="img" aria-label="Restos a pagar pagos e a pagar">
          <div class="stack-paid" style="height:${paidPct}%"></div>
          <div class="stack-open" style="height:${payablePct}%"></div>
        </div>`;
    }

    function renderHalfGauge(id, value) {
      const element = byId(id);
      if (!element) return;
      // The stage model rejects invalid or incomparable metrics upstream.
      // Do not display a capped 100% arc for an impossible percentage.
      if (!Number.isFinite(value) || value < 0) {
        element.innerHTML = '<span class="stage-gauge-unavailable" role="status">Sem base</span>';
        element.setAttribute('aria-label', 'Percentual indisponível');
        return;
      }
      const percent = (value * 100).toLocaleString('pt-BR', {
        minimumFractionDigits: 1, maximumFractionDigits: 1
      }) + '%';
      const fraction = (Math.min(value, 1) * 100).toFixed(3);
      // SVG paths share the same geometry and never require a chart dependency.
      element.innerHTML =
        '<svg viewBox="0 0 144 84" role="img" aria-label="' + percent + '" focusable="false">'
        + '<path class="stage-gauge-track" d="M 13 73 A 59 59 0 0 1 131 73" pathLength="100"></path>'
        + '<path class="stage-gauge-progress" d="M 13 73 A 59 59 0 0 1 131 73" pathLength="100"'
        + ' stroke-dasharray="' + fraction + ' 100"></path></svg>';
      element.removeAttribute('aria-label');
    }

    function renderGauge(id, value) {
      if (!isAvailable(value)) return unavailableChart(id);
      const percentage = valueOf(value) * 100;
      if (!Number.isFinite(percentage)) return unavailableChart(id);
      const fill = Math.max(0, Math.min(100, percentage));
      const label = percentage.toLocaleString('pt-BR', {
        minimumFractionDigits: 1, maximumFractionDigits: 1
      });
      // The exact percentage is already shown above; avoid a second, rounded label.
      byId(id).innerHTML =
        '<div class="ratio-meter" role="img" aria-label="Proporção: ' + label + '%">' +
        '<span class="ratio-meter-fill" style="width:' + fill.toFixed(1) + '%"></span>' +
        '</div>';
    }

    function formatMoney(value) {
      const number = valueOf(value);
      if (!Number.isFinite(number)) return '-';
      return number.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
    }

    function formatPercent(part, total) {
      const numerator = valueOf(part);
      const denominator = valueOf(total);
      if (!Number.isFinite(numerator) || !Number.isFinite(denominator) || denominator <= 0) return '-';
      return (numerator / denominator).toLocaleString('pt-BR', { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1 });
    }

    function auditSource(item) {
      if (!item) return 'Origem indisponivel.';
      const suffix = item.fallback ? ' (fallback)' : '';
      return `${item.source || 'Origem nao informada.'}${suffix}`;
    }

    function auditSources(items) {
      const sources = [...new Set(items.map(auditSource).filter(Boolean))];
      return sources.length ? `Origens: ${sources.join(' | ')}` : 'Origem indisponivel.';
    }

    function valueInsight(item, detail) {
      return isAvailable(item) ? `${formatMoney(item)}. ${detail} ${auditSource(item)}` : `Dado indisponivel. ${auditSource(item)}`;
    }

    function percentInsight(part, total, detail) {
      const percent = formatPercent(part, total);
      if (percent === '-') return `Percentual indisponivel porque numerador ou denominador nao esta disponivel. ${auditSources([part, total])}`;
      return `${percent} ${detail} ${auditSources([part, total])}`;
    }

    function updateDashboardInsights(values) {
      setInsight('budgetBase', 'Provisionamentos', valueInsight(values.budget, 'Valor provisionado na posição do relatório de origem, não dotação inicial nem saldo disponível.'));
      setInsight('creditAvailable', 'Crédito disponível', valueInsight(values.credit, 'Saldo disponível na posição do relatório; não é nova liberação ou movimentação do mês.'));
      setInsight('rapTotal', 'Restos a pagar a pagar', valueInsight(values.rapPayable, `Saldo pendente de pagamento de exercícios anteriores. RAP pagos: ${formatMoney(values.rapPaid)}; total acompanhado: ${formatMoney(values.rapTotal)}. Não confundir com o total originalmente inscrito.`));
      setInsight('gruCollected', 'Arrecadação própria (GRU)', valueInsight(values.gru, 'Movimentação líquida auditada de recolhimentos; o mês de emissão do documento não é necessariamente o mês da entrada financeira.'));
      setInsight('rapShareValue', 'Proporção de RAP pagos', percentInsight(values.rapPaid, values.rapTotal, 'de RAP pago + RAP a pagar corresponde ao valor pago, sem usar o total originalmente inscrito.'));
      setInsight('gruValue', 'Arrecadacao propria', valueInsight(values.gru, 'Total de GRU arrecadadas.'));
      const st = values.stageModel;
      const stageDetail = st?.ok
        ? 'Mesma posição auditada. Diferenças não implicam atraso.'
        : 'Comparação indisponível: ' + (st?.reason || 'origens divergentes.');
      setInsight('committedGaugeValue', 'Liquidado / empenhado', st?.ok
        ? formatPercent(st.liquidated, st.committed) + '. ' + stageDetail : stageDetail);
      setInsight('liquidatedGaugeValue', 'Pago / liquidado', st?.ok
        ? formatPercent(st.paid, st.liquidated) + '. ' + stageDetail : stageDetail);
      setInsight('openGaugeValue', 'Liquidado ainda não pago', st?.ok && st.liquidated > 0
        ? formatPercent(st.unpaidLiquidated, st.liquidated) + '. ' + stageDetail : stageDetail);
    }

    function updateGraphInsights(values) {
      setElementInsight('expenseTrendChart', 'Execução da despesa na última extração', `Comparação entre indicadores atuais, não evolução por lançamento. Empenhado: ${formatMoney(values.committed)}. Liquidado: ${formatMoney(values.liquidated)}. Pago: ${formatMoney(values.paid)}. ${auditSources([values.committed, values.liquidated, values.paid])}`);
      setElementInsight('rapStackChart', 'Composição de Restos a Pagar', `RAP pagos: ${formatMoney(values.rapPaid)}. RAP a pagar: ${formatMoney(values.rapPayable)}. Base do percentual: a soma dessas duas parcelas, ${formatMoney(values.rapTotal)}. Não é o total originalmente inscrito. ${auditSources([values.rapPaid, values.rapPayable, values.rapTotal])}`);
      setElementInsight('gruTreeChart', 'GRU por mês de emissão', `Valores líquidos em reais por mês de emissão, com escala vertical comum e referência em zero; estornos aparecem abaixo de zero. Selecione uma barra para valor e número de documentos. Total reconciliado: ${formatMoney(values.gru)}. Emissão não equivale à data da arrecadação efetiva. ${auditSource(values.gru)}`);
      const stage = values.stageModel;
      const stageNote = stage?.ok ? 'Percentual da posição auditada em ' + stage.date
        : 'Etapas indisponíveis para comparação: ' + (stage?.reason || 'falta de base comum.');
      setElementInsight('committedGauge', 'Liquidado / empenhado', stage?.ok
        ? formatPercent(stage.liquidated, stage.committed) + '. ' + stageNote : stageNote);
      setElementInsight('liquidatedGauge', 'Pago / liquidado', stage?.ok
        ? formatPercent(stage.paid, stage.liquidated) + '. ' + stageNote : stageNote);
      setElementInsight('openGauge', 'Liquidado ainda não pago',
        stage?.ok && stage.liquidated > 0
          ? formatPercent(stage.unpaidLiquidated, stage.liquidated) + '. ' + stageNote
          : stageNote);
    }


    function chartSourceUrl(slug) {
      const path = reports.find(report => report.slug === slug)?.json_path;
      return path ? 'report-viewer.html?report=' + encodeURIComponent(path) : '';
    }

    function renderExpenseComparison(id, currentValues, stageModel) {
      const renderer = window.EmailBackupHubFinancialCharts;
      if (!renderer?.renderComparison) return unavailableChart(id);
      if (!stageModel?.ok) {
        byId(id).innerHTML = '<p class="chart-empty" role="status">Comparação entre etapas indisponível: '
          + escapeHtml(stageModel?.reason || 'não há três valores auditáveis na mesma posição.')
          + '. Consulte os valores individuais e os relatórios de origem.</p>';
        return;
      }
      const date = financialReports['despesas-empenhadas-liquidadas-e-pagas-mes-lancamento']?.date || 'não informada';
      renderer.renderComparison(byId(id), [
        { label: 'Empenhado', value: stageModel.committed },
        { label: 'Liquidado', value: stageModel.liquidated },
        { label: 'Pago', value: stageModel.paid }
      ], {
        note: 'Posição consultada em ' + date
          + '. Valores acumulados/auditados na extração, não lançamentos por data.',
        url: chartSourceUrl('despesas-empenhadas-liquidadas-e-pagas-mes-lancamento')
      });
    }

    const DASHBOARD_VIEWS = ['overview', 'provision', 'execution', 'revenue'];
    let selectedDashboardView = 'overview';
    function fitVisibleTreemaps() {
      const fit = window.EmailBackupHubFinancialCharts?.fitTreemapLabels;
      if (!fit) return;
      for (const id of ['gruCodesChart', 'ndCommitmentsChart']) {
        const root = byId(id);
        if (root && root.getClientRects().length) fit(root);
      }
    }
    function renderActiveDetailView() {
      if (!lastManagementValues || selectedDashboardView === 'overview'
        || renderedDetailViews.has(selectedDashboardView)) return;
      // Preserve drill-down/selection when switching back to an already
      // rendered tab. A new financial summary or theme marks views dirty.
      renderedDetailViews.add(selectedDashboardView);
      if (selectedDashboardView === 'provision') renderProvisionComposition();
      else if (selectedDashboardView === 'execution') renderNdCommitmentsView();
      else if (selectedDashboardView === 'revenue') {
        renderGruMonthlyView('gruTreeChart', 'gruLegend', lastManagementValues.gru);
      }
    }

    function setDashboardView(view, focus = false) {
      if (!DASHBOARD_VIEWS.includes(view)) return;
      selectedDashboardView = view;
      const panel = byId('dashboardCharts');
      const tabs = [...document.querySelectorAll('[data-dashboard-view]')];
      const active = tabs.find(tab => tab.dataset.dashboardView === view);
      for (const tab of tabs) {
        const selected = tab === active;
        tab.classList.toggle('is-active', selected);
        tab.setAttribute('aria-selected', String(selected));
        tab.tabIndex = selected ? 0 : -1;
      }
      for (const card of panel.querySelectorAll('[data-dashboard-panel]')) {
        card.hidden = card.dataset.dashboardPanel !== view;
      }
      if (active) panel.setAttribute('aria-labelledby', active.id);
      if (focus && active) active.focus();
      renderActiveDetailView();
      requestAnimationFrame(fitVisibleTreemaps);
    }

    function setGruView(view) {
      if (view !== 'codes' && view !== 'months') return;
      gruActiveView = view;
      const codes = byId('gruCodesChart');
      const months = byId('gruTreeChart');
      if (!codes || !months) return;
      codes.hidden = view !== 'codes';
      months.hidden = view !== 'months';
      for (const button of document.querySelectorAll('[data-gru-view]')) {
        const selected = button.dataset.gruView === view;
        button.classList.toggle('is-active', selected);
        button.setAttribute('aria-pressed', String(selected));
      }
      const selectedDetail = byId('gruSelectionDetail');
      if (selectedDetail) {
        selectedDetail.textContent = '';
        selectedDetail.hidden = true;
      }
    }

    function renderGruMonthlyView(id, legendId, currentValue) {
      const renderer = window.EmailBackupHubFinancialCharts;
      if (!renderer?.renderGruMonthly || !renderer?.renderGruCodes) return unavailableChart(id);
      const container = byId(id);
      const codesContainer = byId('gruCodesChart');
      const slug = 'recolhimento-proprio-gru';
      const report = reports.find(item => item.slug === slug);
      const compact = financialReports[slug];
      const legend = byId(legendId);
      if (legend) legend.textContent = 'GRU com vistas por código e por mês de emissão, ambas reconciliadas.';
      const showError = reason => {
        renderer.renderGruMonthly(container, { ok: false, reason });
        renderer.renderGruCodes(codesContainer, { ok: false, reason });
      };
      if (!isAvailable(currentValue) || !report?.json_path) {
        showError('Total auditado ou relatório detalhado indisponível.');
        return;
      }
      const key = String(indexData?.generated_at || '') + '|' + report.json_path;
      if (gruDetailState.key !== key) {
        gruDetailState = { key, status: 'loading', document: null, error: '' };
        fetch(report.json_path)
          .then(response => {
            if (!response.ok) throw new Error('Falha HTTP ' + response.status);
            return response.json();
          })
          .then(document => {
            if (gruDetailState.key !== key) return;
            gruDetailState = { key, status: 'ready', document, error: '' };
            renderGruMonthlyView(id, legendId, currentValue);
          })
          .catch(error => {
            if (gruDetailState.key !== key) return;
            gruDetailState = { key, status: 'error', document: null, error: String(error.message || error) };
            renderGruMonthlyView(id, legendId, currentValue);
          });
      }
      if (gruDetailState.status === 'loading') {
        container.innerHTML = '<p class="chart-empty" role="status">Conferindo valores mensais…</p>';
        codesContainer.innerHTML = '<p class="chart-empty" role="status">Carregando códigos de recolhimento…</p>';
        return;
      }
      if (gruDetailState.status === 'error') {
        showError('Não foi possível carregar os registros: ' + gruDetailState.error);
        return;
      }
      const doc = gruDetailState.document;
      const expectedHash = compact?.metadata?.hash_conteudo;
      if (expectedHash && doc?.metadata?.hash_conteudo !== expectedHash) {
        showError('O detalhamento não corresponde à mesma versão do resumo auditado.');
        return;
      }
      const total = valueOf(currentValue);
      const monthly = renderer.buildGruMonthly(doc, total);
      const codes = renderer.buildGruByCode(doc, total);
      renderer.renderGruMonthly(container, monthly);
      renderer.renderGruCodes(codesContainer, codes);
      requestAnimationFrame(fitVisibleTreemaps);
      const source = chartSourceUrl(slug);
      const link = byId('gruReportLink');
      if (link) {
        link.innerHTML = source
          ? '<a class="financial-chart-link" href="' + escapeHtml(source) + '">Ver relatório ↗</a>'
          : '';
      }
      setGruView(gruActiveView);
    }

    function renderNdCommitmentsView() {
      const slug = 'saldos-de-empenhos-do-exercicio-conta-contabil';
      const target = byId('ndCommitmentsChart');
      const renderer = window.EmailBackupHubFinancialCharts;
      if (!target || !renderer?.buildNdCommitments || !renderer?.renderNdCommitments) return;
      const report = reports.find(item => item.slug === slug);
      const compact = financialReports[slug];
      const url = chartSourceUrl(slug);
      const link = byId('ndReportLink');
      if (link) {
        link.hidden = !url;
        if (url) {
          // Named parameters survive column reordering in the report viewer.
          const query = new URLSearchParams(url.slice(url.indexOf('?') + 1));
          query.set('sv', '2');
          query.set('vg', ndGroupingMode === 'general'
            ? 'Natureza Despesa' : 'Natureza Despesa Detalhada');
          query.set('vgs', JSON.stringify([
            '622920101 / = EMPENHOS A LIQUIDAR / Saldo - R$ (Conta Contábil)',
            '622920103 / = EMPENHOS LIQUIDADOS A PAGAR / Saldo - R$ (Conta Contábil)',
            '622920104 / = EMPENHOS PAGOS / Saldo - R$ (Conta Contábil)'
          ]));
          query.set('ps', 'all');
          query.set('totals', '0');
          link.href = 'report-viewer.html?' + query.toString();
        } else link.removeAttribute('href');
      }
      if (!report?.json_path) {
        target.innerHTML = '<p class="chart-empty" role="status">Relatório de empenhos não encontrado no índice.</p>';
        return;
      }
      const key = String(indexData?.generated_at || '') + '|' + report.json_path;
      if (ndDetailState.key !== key) {
        ndDetailState = { key, status: 'loading', document: null, error: '' };
        fetch(report.json_path)
          .then(response => {
            if (!response.ok) throw new Error('HTTP ' + response.status);
            return response.json();
          })
          .then(doc => {
            if (ndDetailState.key !== key) return;
            ndDetailState = { key, status: 'ready', document: doc, error: '' };
            renderNdCommitmentsView();
          })
          .catch(error => {
            if (ndDetailState.key !== key) return;
            ndDetailState = { key, status: 'error', document: null, error: String(error.message || error) };
            renderNdCommitmentsView();
          });
      }
      if (ndDetailState.status === 'loading') {
        target.innerHTML = '<p class="chart-empty" role="status">Agrupando naturezas de despesa…</p>';
        return;
      }
      if (ndDetailState.status === 'error') {
        target.innerHTML = '<p class="chart-empty" role="status">Falha ao carregar a composição: '
          + escapeHtml(ndDetailState.error) + '</p>';
        return;
      }
      const doc = ndDetailState.document;
      const expectedHash = compact?.metadata?.hash_conteudo;
      if (expectedHash && doc?.metadata?.hash_conteudo !== expectedHash) {
        target.innerHTML = '<p class="chart-empty" role="status">A versão detalhada não coincide com o resumo auditado.</p>';
        return;
      }
      const stageReport = financialReports['despesas-empenhadas-liquidadas-e-pagas-mes-lancamento'];
      const samePosition = stageReport?.date_iso && doc?.date_iso
        && stageReport.date_iso === doc.date_iso
        && renderer.compareExerciseContext(stageReport, doc).ok;
      const committedMeta = stageReport?.metrics_meta?.empenhado;
      const auditedCommitment = samePosition && stageReport.quality?.ok !== false
        && committedMeta?.status === 'ok' && committedMeta?.fallback !== true
        && Number.isFinite(stageReport.metrics?.empenhado)
        ? stageReport.metrics.empenhado : null;
      const model = renderer.buildNdCommitments(doc, auditedCommitment);
      const view = renderer.buildNdCommitmentView(model, {
        mode: ndGroupingMode, parent: ndSelectedParent, showAll: ndShowAll
      });
      renderer.renderNdCommitments(target, view);
      requestAnimationFrame(fitVisibleTreemaps);
      for (const button of document.querySelectorAll('[data-nd-view]')) {
        const active = button.dataset.ndView === ndGroupingMode;
        button.classList.toggle('is-active', active);
        button.setAttribute('aria-pressed', String(active));
      }
      const back = byId('ndBackButton');
      if (back) back.hidden = !ndSelectedParent;
      const more = byId('ndShowAllButton');
      if (more) {
        more.hidden = !view.ok || !view.remainingCount || ndShowAll;
        if (!more.hidden) more.textContent = 'Mostrar outras ' + view.remainingCount + ' naturezas';
      }
      const scope = byId('ndMapScope');
      if (scope) scope.textContent = view.ok
        ? (ndGroupingMode === 'general' ? 'Visão por natureza de despesa'
          : ndSelectedParent ? 'NDs detalhadas de ' + ndSelectedParent : 'Todas as NDs detalhadas')
          + ' · ' + view.allCount + ' categorias' : '';
      const total = byId('ndChartTotal');
      if (total) total.textContent = model.ok
        ? model.groups + ' descrições detalhadas · ' + model.uniqueCommitments + ' NEs · '
          + formatMoney(model.total)
        : '';
      const detail = byId('ndChartDetail');
      if (detail) {
        detail.hidden = true;
        detail.textContent = '';
      }
    }

    function renderRapHistory(id, currentValues) {
      if (!isAvailable(currentValues.rapPaid) || !isAvailable(currentValues.rapPayable)) {
        unavailableChart(id);
        return;
      }
      renderRapBars(id, currentValues.rapPaid, currentValues.rapPayable);
    }

    function renderRapBars(id, paid, payable) {
      if (!isAvailable(paid) || !isAvailable(payable)) return unavailableChart(id);
      const paidValue = valueOf(paid);
      const payableValue = valueOf(payable);
      const total = paidValue + payableValue;
      if (!Number.isFinite(total) || paidValue < 0 || payableValue < 0) {
        byId(id).innerHTML = '<p class="chart-empty" role="status">Não é possível representar a composição: verifique os valores auditados de RAP pagos e a pagar.</p>';
        return;
      }
      if (total === 0) {
        byId(id).innerHTML = '<p class="chart-empty" role="status">RAP pagos e a pagar são ambos R$ 0,00. Não há total positivo para calcular uma proporção.</p>';
        return;
      }
      const paidPercent = paidValue / total * 100;
      const payablePercent = payableValue / total * 100;
      const percentLabel = value => (value / total).toLocaleString('pt-BR', {
        style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1
      });
      const formatValue = value => escapeHtml(formatMoney(value));
      const url = chartSourceUrl('restos-a-pagar-rap');
      const detailsLink = url
        ? '<a class="rap-composition-link" href="' + escapeHtml(url) + '">Ver relatório ↗</a>'
        : '';
      byId(id).innerHTML =
        '<div class="rap-composition" role="group" aria-label="Composição de RAP pagos e a pagar, relativa ao total acompanhado">' +
          '<div class="rap-composition-track" role="img" aria-label="RAP pago: ' + escapeHtml(percentLabel(paidValue)) +
              '; RAP a pagar: ' + escapeHtml(percentLabel(payableValue)) + '">' +
            '<span class="rap-composition-fill paid" style="width:' + paidPercent.toFixed(3) + '%"></span>' +
            '<span class="rap-composition-fill open" style="width:' + payablePercent.toFixed(3) + '%"></span>' +
          '</div>' +
          '<dl class="rap-composition-details">' +
            '<div class="rap-composition-item" title="RAP pagos: ' + formatValue(paidValue)
              + ' (' + escapeHtml(percentLabel(paidValue)) + ' do total acompanhado). Valores já pagos de despesas de exercícios anteriores.">' +
              '<dt><i class="legend-dot legend-accent" aria-hidden="true"></i>RAP pagos</dt>' +
              '<dd><strong>' + formatValue(paidValue) + '</strong><span>' + escapeHtml(percentLabel(paidValue)) + '</span></dd>' +
            '</div>' +
            '<div class="rap-composition-item" title="RAP a pagar: ' + formatValue(payableValue)
              + ' (' + escapeHtml(percentLabel(payableValue)) + ' do total acompanhado). Saldo ainda pendente de pagamento.">' +
              '<dt><i class="legend-dot legend-accent-2" aria-hidden="true"></i>RAP a pagar</dt>' +
              '<dd><strong>' + formatValue(payableValue) + '</strong><span>' + escapeHtml(percentLabel(payableValue)) + '</span></dd>' +
            '</div>' +
          '</dl>' +
          '<div class="rap-composition-total">Total acompanhado (base dos percentuais): <strong>' + formatValue(total) + '</strong></div>' +
          detailsLink +
        '</div>';
    }

    function gruBreakdown() {
      const doc = financialReports['recolhimento-proprio-gru'];
      const totals = (doc?.row_types || []).filter(item => item.type === 'total').map(item => item.raw || {});
      const result = totals.filter(row => normalize(row['Emissão - Mês'] || row['EmissÃ£o - MÃªs'] || '').includes('total') && !normalize(row['Cód. Recolhimento GRU'] || row['CÃ³d. Recolhimento GRU'] || '').includes('total')).map(row => {
        const last = lastNumericValue(row);
        return {
          label: row['Cód. Recolhimento GRU (2)'] || row['CÃ³d. Recolhimento GRU (2)'] || row['Cód. Recolhimento GRU'] || row['CÃ³d. Recolhimento GRU'] || 'GRU',
          value: last.value
        };
      }).filter(item => Number.isFinite(item.value) && item.value > 0);
      return result.sort((a, b) => b.value - a.value);
    }

    function renderManagementAlerts(values) {
      const alerts = [
        ...statusAlerts(),
        ...qualityAlerts(),
        ...expectedMetricAlerts(values),
        ...financialAlerts(values)
      ];
      const container = byId('managementAlerts');
      if (!container) return;
      setText('managementAlertCount', alerts.length === 1 ? '1 aviso' : String(alerts.length) + ' avisos');
      if (!alerts.length) {
        container.innerHTML = '<p class="alert-empty">Nenhum alerta gerencial identificado.</p>';
        return;
      }
      container.innerHTML = alerts.map(alertHtml).join('');
    }

    function statusAlerts() {
      return reports.flatMap(report => {
        const status = reportStatus(report);
        const periodicity = reportPeriodicity(report);
        if (status !== 'desatualizado' || !['diaria', 'mensal'].includes(periodicity)) return [];
        return [makeAlert({
          level: periodicity === 'diaria' ? 'critical' : 'warning',
          type: periodicity === 'diaria' ? 'Relatorio diario desatualizado' : 'Relatorio mensal desatualizado',
          report,
          message: `${friendlyTitle(report)} esta desatualizado. Data: ${report.date || 'indisponivel'}; idade: ${reportAge(report) ?? '-'} dia(s); limite: ${reportLimit(report) ?? 'indisponivel'}.`
        })];
      });
    }

    function qualityAlerts() {
      return reports.flatMap(report => {
        const summary = qualitySummary(report);
        if (summary.ok) return [];
        return [makeAlert({
          level: 'critical',
          type: 'Problema de parsing',
          report,
          message: `${friendlyTitle(report)} possui problema de parsing: ${summary.text || 'qualidade nao aprovada'}.`
        })];
      });
    }

    function expectedMetricAlerts(values) {
      const monitored = [
        ['Provisionamentos', values.provisioned],
        ['Credito disponivel', values.credit],
        ['Despesas empenhadas', values.committed],
        ['Despesas liquidadas', values.liquidated],
        ['Despesas pagas', values.paid],
        ['RAP pago', values.rapPaid],
        ['RAP a pagar', values.rapPayable],
        ['GRU arrecadada', values.gru]
      ];
      return monitored.filter(([, item]) => !isAvailable(item)).map(([label, item]) => makeAlert({
        level: 'info',
        type: 'Metrica ou coluna esperada indisponivel',
        message: `${label}: nao foi possivel calcular a metrica com seguranca. ${auditSource(item)}`
      }));
    }

    function comparableFinancialPositions(left, right) {
      return Boolean(window.EmailBackupHubFinancialCharts?.confirmedComparablePositions?.(left, right));
    }

    function financialAlerts(values) {
      const alerts = [];
      const stages = financialReports['despesas-empenhadas-liquidadas-e-pagas-mes-lancamento'];
      const provisions = financialReports['provisionamentos'];
      const creditDoc = financialReports['credito-disponivel-mes-lancamento'];
      const provisionComparison = values.provisionGaugeModel;
      const scopeUnconfirmed = (provisionComparison?.ok && !comparableFinancialPositions(stages, provisions))
        || (isAvailable(values.credit) && isAvailable(values.provisioned) && creditDoc && provisions
          && !comparableFinancialPositions(creditDoc, provisions));
      if (scopeUnconfirmed) {
        alerts.push(makeAlert({
          level: 'info',
          type: 'Comparações entre relatórios ainda indicativas',
          message: 'Data de extração e exercício indicado não estão comprovadamente alinhados para todas as comparações. Os totais individuais continuam disponíveis; os alertas de limite entre fontes exigem evidência compatível.'
        }));
      }
      if (provisionComparison?.ok && provisionComparison.aboveScale && comparableFinancialPositions(stages, provisions)) {
        alerts.push(makeAlert({
          level: 'critical',
          type: 'Empenhado maior que provisionado',
          report: reportBySlug('provisionamentos') || reportBySlug('despesas-empenhadas-liquidadas-e-pagas-mes-lancamento'),
          message: `Empenhado (${formatMoney(provisionComparison.committed)}) supera provisionado (${formatMoney(provisionComparison.provisioned)}). Comparação indicativa; conferir escopo e fonte dos dois relatórios.`
        }));
      }
      const auditedStage = key => Number.isFinite(stages?.metrics?.[key]) && stages?.quality?.ok !== false
        && stages?.metrics_meta?.[key]?.status === 'ok' && stages.metrics_meta[key].fallback !== true;
      if (auditedStage('pago') && auditedStage('liquidado') && stages.metrics.pago > stages.metrics.liquidado + 0.01) {
        alerts.push(makeAlert({
          level: 'warning',
          type: 'Pago maior que liquidado',
          report: reportBySlug('saldos-de-empenhos-do-exercicio-conta-contabil') || reportBySlug('despesas-empenhadas-liquidadas-e-pagas-mes-lancamento'),
          message: `Pago (${formatMoney(stages.metrics.pago)}) supera liquidado (${formatMoney(stages.metrics.liquidado)}) no mesmo relatório auditado de despesas.`
        }));
      }
      if (isAvailable(values.rapPayable) && isAvailable(values.rapTotal) && valueOf(values.rapTotal) > 0) {
        const ratioValue = valueOf(values.rapPayable) / valueOf(values.rapTotal);
        if (ratioValue > 0.5) {
          alerts.push(makeAlert({
            level: 'warning',
            type: 'RAP a pagar elevado',
            report: reportBySlug('restos-a-pagar-rap'),
            message: `RAP a pagar representa ${ratioValue.toLocaleString('pt-BR', { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1 })} do total acompanhado. Limite: 50%.`
          }));
        }
      }
      const rapDoc = financialReports['restos-a-pagar-rap'];
      const missingRapMetrics = [
        ['rap_pago', values.rapPaid], ['rap_a_pagar', values.rapPayable]
      ].filter(([, value]) => !isAvailable(value));
      if (rapDoc && missingRapMetrics.length) {
        const reasons = [...new Set(missingRapMetrics.map(([metric]) => rapMetricIssue(metric)).filter(Boolean))];
        alerts.push(makeAlert({
          level: 'critical',
          type: 'RAP sem metrica confiavel',
          report: reportBySlug('restos-a-pagar-rap'),
          message: 'Nao foi possivel validar os totais da posicao atual de Restos a Pagar. '
            + (reasons.join(' | ') || 'As metricas indisponiveis exigem evidencia da propria fonte atual.')
        }));
      }
      if (rapDoc) {
        const history = rapHistoryQuality(rapDoc);
        if (history.incomplete_positions || history.unverified_identity_positions) {
          alerts.push(makeAlert({
            level: 'warning',
            type: 'Qualidade histórica de RAP',
            report: reportBySlug('restos-a-pagar-rap'),
            message: `${history.incomplete_positions} de ${history.other_positions} outra(s) posição(ões) identificada(s) de RAP na série têm métricas incompletas ou qualidade não aprovada; ${history.unverified_identity_positions} posição(ões) sem identidade verificável. Este aviso não invalida os totais correntes e não atribui exercício às extrações. Consulte a série do relatório para examinar as posições.`
          }));
        }
      }
      if (comparableFinancialPositions(creditDoc, provisions) && isAvailable(values.credit) && isAvailable(values.provisioned) && valueOf(values.provisioned) > 0) {
        const ratioValue = valueOf(values.credit) / valueOf(values.provisioned);
        if (ratioValue < 0.1) {
          alerts.push(makeAlert({
            level: 'warning',
            type: 'Credito disponivel baixo',
            report: reportBySlug('credito-disponivel-mes-lancamento') || reportBySlug('provisionamentos'),
            message: `Credito disponivel representa ${ratioValue.toLocaleString('pt-BR', { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1 })} do provisionado. Limite conservador: 10%.`
          }));
        }
      }
      return alerts;
    }

    function makeAlert({ level = 'info', type, report = null, message }) {
      return { level, type, report, message };
    }

    function alertHtml(alert) {
      const report = alert.report;
      const title = report ? friendlyTitle(report) : alert.type;
      const date = report?.date ? `Data informada: ${escapeHtml(report.date)} (${escapeHtml(Exercise?.dateEvidence?.(report).shortLabel || 'origem não comprovada')}). ` : '';
      const link = report?.json_path ? `<a href="report-viewer.html?report=${encodeURIComponent(report.json_path)}">Abrir relatorio</a>` : '';
      return `<article class="alert-item alert-${escapeHtml(alert.level)}"><strong>${escapeHtml(alert.type)} - ${escapeHtml(title)}</strong><p>${date}${escapeHtml(alert.message)}</p>${link}</article>`;
    }

    function reportBySlug(slug) {
      return reports.find(report => report.slug === slug) || null;
    }

    function exportCsv() {
      if (catalogSearchMode() === 'content' && catalogSearchTerm() && searchIndexState !== 'ready') return;
      const header = ['titulo', 'data', 'periodicidade', 'status', 'idade_dias', 'html_path', 'json_path'];
      const lines = [header.join(',')];
      for (const report of filteredReports()) {
        lines.push([
          report.displayTitle,
          report.date,
          reportPeriodicity(report),
          reportStatus(report),
          reportAge(report),
          report.html_path,
          report.json_path
        ].map(csvCell).join(','));
      }
      download('relatorios.csv', lines.join('\n'));
    }

    function csvCell(value) {
      const text = String(value ?? '');
      const numeric = /^[+-]?(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)$/.test(text.trim());
      const safeText = !numeric && (/^[\t\r\n]/.test(text) || /^\s*[=+@-]/.test(text)) ? `'${text}` : text;
      return `"${safeText.replace(/"/g, '""')}"`;
    }
    function download(name, content) {
      const blob = new Blob([content], { type: 'text/csv;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = name;
      link.click();
      URL.revokeObjectURL(url);
    }
    function escapeHtml(value) {
      return String(value ?? '').replace(/[&<>"]/g, char => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[char]));
    }

    byId('search').addEventListener('input', handleSearchInput);
    byId('searchMode')?.addEventListener('change', handleSearchMode);
    byId('periodicity').addEventListener('change', renderReportCatalog);
    byId('exerciseScope')?.addEventListener('change', renderReportCatalog);
    byId('catalogScope').addEventListener('change', renderReportCatalog);
    byId('catalogMarkSeen').addEventListener('click', acknowledgeCatalogReports);
    byId('rows').addEventListener('click', event => {
      const button = event.target.closest('[data-favorite-report]');
      if (button) toggleCatalogFavorite(button.dataset.favoriteReport);
    });
    byId('status').addEventListener('change', renderReportCatalog);
    byId('workflowCheckButton')?.addEventListener('click', checkWorkflowHealth);
    document.addEventListener('visibilitychange', () => { if (!document.hidden) refreshFreshnessIfDayChanged(); });
    window.setInterval(refreshFreshnessIfDayChanged, 60000);
    byId('exportCsv').addEventListener('click', exportCsv);
    byId('themeToggle').addEventListener('click', () => applyTheme(document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark'));
    initTheme();
    const dashboardTabs = byId('dashboardViewTabs');
    dashboardTabs.addEventListener('click', event => {
      const button = event.target.closest('[data-dashboard-view]');
      if (button) setDashboardView(button.dataset.dashboardView);
    });
    dashboardTabs.addEventListener('keydown', event => {
      if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
      event.preventDefault();
      const position = DASHBOARD_VIEWS.indexOf(selectedDashboardView);
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? DASHBOARD_VIEWS.length - 1
        : (position + (event.key === 'ArrowRight' ? 1 : -1) + DASHBOARD_VIEWS.length) % DASHBOARD_VIEWS.length;
      setDashboardView(DASHBOARD_VIEWS[next], true);
    });
    window.addEventListener('resize', () => requestAnimationFrame(fitVisibleTreemaps));
    setDashboardView('overview');

    document.querySelector('.chart-card--gru .gru-view-switch').addEventListener('click', event => {
      const button = event.target.closest('[data-gru-view]');
      if (button) setGruView(button.dataset.gruView);
    });
    document.querySelector('.chart-card--gru').addEventListener('click', event => {
      const selected = event.target.closest('[data-gru-code], [data-gru-month]');
      if (!selected) return;
      const group = selected.closest('.gru-view-panel');
      for (const node of group.querySelectorAll('[aria-pressed]')) {
        node.setAttribute('aria-pressed', String(node === selected));
      }
      const detail = byId('gruSelectionDetail');
      if (detail) detail.hidden = false;
      if (selected.dataset.gruCode) {
        setText('gruSelectionDetail', selected.dataset.gruCode + ' · '
          + selected.dataset.gruDescription + ' — ' + selected.dataset.gruValue
          + ' · ' + String(selected.dataset.gruShare).replace('.', ',')
          + '% dos valores positivos por código · ' + selected.dataset.gruRecords + ' registro(s).');
      } else {
        setText('gruSelectionDetail', selected.dataset.gruMonth + ' — '
          + selected.dataset.gruValue + ' · ' + selected.dataset.gruRecords + ' registro(s).');
      }
    });
    // Selection provides visible focus/feedback; no redundant readout for ordinary charts.
    const selectChartItem = item => {
      const group = item.closest('.chart-card');
      if (!group) return;
      for (const other of group.querySelectorAll('[data-chart-selectable]')) {
        other.setAttribute('aria-pressed', String(other === item));
      }
      const stageDetail = byId('stageGaugeDetail');
      if (stageDetail && item.matches('.stage-gauge-card')) {
        stageDetail.textContent = item.dataset.stageDetail || 'Detalhamento indisponível.';
        stageDetail.hidden = false;
      }
    };
    const overview = byId('dashboardCharts');
    overview.addEventListener('click', event => {
      const item = event.target.closest('[data-chart-selectable]');
      if (item && overview.contains(item)) selectChartItem(item);
    });
    overview.addEventListener('keydown', event => {
      if (event.key !== 'Enter' && event.key !== ' ') return;
      const item = event.target.closest('[data-chart-selectable]');
      if (!item || !overview.contains(item)) return;
      event.preventDefault();
      selectChartItem(item);
    });
    const ndCard = document.querySelector('.chart-card--nd');
    ndCard.addEventListener('click', event => {
      const switchButton = event.target.closest('[data-nd-view]');
      if (switchButton) {
        ndGroupingMode = switchButton.dataset.ndView;
        ndSelectedParent = '';
        ndShowAll = false;
        renderNdCommitmentsView();
        return;
      }
      if (event.target.closest('#ndBackButton')) {
        ndGroupingMode = 'general';
        ndSelectedParent = '';
        ndShowAll = false;
        renderNdCommitmentsView();
        return;
      }
      if (event.target.closest('#ndShowAllButton')) {
        ndShowAll = true;
        renderNdCommitmentsView();
        return;
      }
      const item = event.target.closest('[data-nd-description]');
      if (!item) return;
      if (item.dataset.ndOther === 'true') {
        ndShowAll = true;
        renderNdCommitmentsView();
        return;
      }
      if (ndGroupingMode === 'general') {
        ndSelectedParent = item.dataset.ndKey || item.dataset.ndDescription;
        ndGroupingMode = 'detailed';
        ndShowAll = false;
        renderNdCommitmentsView();
        return;
      }
      for (const tile of ndCard.querySelectorAll('[data-nd-description]')) {
        tile.setAttribute('aria-pressed', String(tile === item));
      }
      const detail = byId('ndChartDetail');
      detail.hidden = false;
      detail.textContent = item.dataset.ndDescription + ' — ' + item.dataset.ndValue
        + ' · ' + item.dataset.ndShare.replace('.', ',') + '% dos valores positivos'
        + ' · ' + item.dataset.ndRecords + ' registro(s).';
    });
    document.querySelectorAll('th[data-sort]').forEach(th => th.addEventListener('click', () => {
      const nextKey = th.dataset.sort;
      sortDir = sortKey === nextKey ? -sortDir : 1;
      sortKey = nextKey;
      renderReportCatalog();
    }));
    loadData().catch(error => { byId('rows').innerHTML = `<tr><td colspan="7">Erro ao carregar dados: ${escapeHtml(error.message)}</td></tr>`; });
