'use strict';
(function () {
  let attempts = 0;
  async function waitFor(predicate, label) {
    for(let attempt=0;attempt<70;attempt++){
      if(predicate())return;
      await new Promise(resolve=>setTimeout(resolve,50));
    }
    throw new Error('Detalhamento não carregado: '+label);
  }
  async function verify() {
    try {
      const el = id => document.getElementById(id);
      const expense = el('expenseTrendChart');
      const gru = el('gruCodesChart');
      const nd = el('ndCommitmentsChart');
      if (!expense?.querySelector('.financial-comparison')) {
        if (attempts++ < 70) return setTimeout(verify, 100);
        document.documentElement.dataset.dashboardQa = encodeURIComponent(JSON.stringify({
          loaded: false, expense: expense?.textContent.slice(0, 80),
          gru: gru?.textContent.slice(0, 80), nd: nd?.textContent.slice(0, 80)
        }));
        return;
      }

      const qa = {};
      const countDetail = slug => (window.__dashboardFetchCalls || []).filter(url =>
        new URL(url, location.href).pathname.endsWith('/data/reports/'+slug+'.json')).length;
      const detailSlugs = ['provisionamentos','saldos-de-empenhos-do-exercicio-conta-contabil','recolhimento-proprio-gru'];
      qa.overviewDoesNotFetchHiddenDetails = detailSlugs.every(slug => countDetail(slug) === 0);
      const initialPaths=(window.__dashboardFetchCalls||[]).map(url=>new URL(url,location.href).pathname);
      qa.versionedCoreUsedWithoutIntegralSummary=initialPaths.filter(path=>path.endsWith('/data/dashboard-core.json')).length===1
        && !initialPaths.some(path=>path.endsWith('/data/dashboard-summary.json'));
      const chartGrid = el('dashboardCharts');
      const cards = [...chartGrid.querySelectorAll(':scope > .chart-card')];
      const card = name => chartGrid.querySelector('.chart-card--' + name);
      const visible = () => cards.filter(node => !node.hidden).map(node =>
        [...node.classList].find(name => name.startsWith('chart-card--')).replace('chart-card--', ''));
      const rect = node => node.getBoundingClientRect();
      const style = node => getComputedStyle(node);
      const click = name => el('dashboardTab' + name).click();
      const fit = () => {
        const helper = window.EmailBackupHubFinancialCharts?.fitTreemapLabels;
        helper?.(gru); helper?.(nd);
      };
      const labelsFit = container => [...container.querySelectorAll('.gru-treemap-tile')].every(tile => {
        const visibleLabels = [...tile.querySelectorAll('.gru-tile-code, .gru-tile-name, .gru-tile-amount')]
          .filter(node => !node.hidden && style(node).display !== 'none');
        const css = style(tile);
        const innerW = tile.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight);
        const innerH = tile.clientHeight - parseFloat(css.paddingTop) - parseFloat(css.paddingBottom);
        return visibleLabels.every(node => node.scrollWidth <= innerW + 3)
          && visibleLabels.reduce((sum, node) => sum + node.scrollHeight, 0)
            + Math.max(0, visibleLabels.length - 1) * (parseFloat(css.rowGap) || 0) <= innerH + 3
          && !!tile.getAttribute('aria-label')
          && !!tile.getAttribute('title');
      });

      qa.loaded = el('totalReports').textContent === '7';
      qa.auditedKpis = /100\.000/.test(el('budgetBase').textContent)
        && /40\.000/.test(el('creditAvailable').textContent)
        && /2\.000/.test(el('rapTotal').textContent)
        && /2\.500/.test(el('gruCollected').textContent);
      qa.kpisArePrimaryLinks = [
        ['budgetCardLink','provisionamentos'],
        ['creditCardLink','credito-disponivel-mes-lancamento'],
        ['rapCardLink','restos-a-pagar-rap'],
        ['gruCardLink','recolhimento-proprio-gru']
      ].every(([id,slug]) => !!el(id)?.href && el(id).href.includes(slug)
        && !!el(id).getAttribute('aria-label') && !!el(id).getAttribute('title'));
      qa.rapKpiShowsPayableNotPaidTotal = /2\.000/.test(el('rapTotal').textContent)
        && el('rapCardLink').textContent.includes('Restos a pagar a pagar')
        && !/12\.000/.test(el('rapTotal').textContent);
      qa.sevenDistinctCharts = cards.length === 7 &&
        ['stages','expense','rap','provisions','actions','nd','gru'].every(name => !!card(name));
      qa.fourAccessibleTabs = [...document.querySelectorAll('[data-dashboard-view]')].length === 4
        && el('dashboardViewTabs').getAttribute('role') === 'tablist'
        && chartGrid.getAttribute('role') === 'tabpanel'
        && [...document.querySelectorAll('[data-dashboard-view]')].every(tab =>
          tab.getAttribute('role') === 'tab' && !!tab.getAttribute('aria-controls'));
      qa.defaultOverviewOnly = visible().join(',') === 'stages,expense,rap'
        && el('dashboardTabOverview').getAttribute('aria-selected') === 'true';
      qa.overviewWithoutBlankGridTracks = rect(card('stages')).width > 100
        && Math.abs(rect(card('stages')).width - rect(chartGrid).width) < 6
        && rect(card('expense')).width > 100 && rect(card('rap')).width > 100
        && rect(card('expense')).top >= rect(card('stages')).bottom - 6
        && (window.innerWidth <= 760
          ? rect(card('rap')).top >= rect(card('expense')).bottom - 5
          : Math.abs(rect(card('rap')).top - rect(card('expense')).top) < 5);
      qa.expenseShowsStages = expense.querySelectorAll('.financial-bar-row').length === 3
        && expense.textContent.includes('50.000')
        && expense.textContent.includes('30.000')
        && expense.textContent.includes('20.000');
      qa.rapPercentAndValues = el('rapShareValue').textContent.includes('83,3')
        && el('rapStackChart').textContent.includes('10.000')
        && el('rapStackChart').textContent.includes('2.000');
      qa.topReportLinks = [
        ['budgetReportLink','provisionamentos'],
        ['creditReportLink','credito-disponivel-mes-lancamento'],
        ['rapReportLink','restos-a-pagar-rap'],
        ['gruReportKpiLink','recolhimento-proprio-gru']
      ].every(([id,slug]) => !!el(id)?.href && el(id).href.includes(slug));
      qa.helpStaysAvailable = cards.every(node =>
        node.querySelectorAll(':scope > .chart-card-head .chart-help summary').length === 1);
      qa.managementCollapsed = !el('managementAlertsPanel').open;
      qa.noGlossaryOrDuplicateBalances = !document.querySelector('.glossary-panel,.chart-card--credit');

      const gauges = card('stages').querySelectorAll('.stage-gauge-card');
      qa.overviewGaugesInOneRow = window.innerWidth <= 760
        ? rect(gauges[2]).top >= rect(gauges[0]).bottom - 6
        : Math.abs(rect(gauges[0]).top - rect(gauges[3]).top) < 6;
      qa.fourCorrectGauges = gauges.length === 4
        && el('provisionGaugeValue').textContent.includes('50,0')
        && el('committedGaugeValue').textContent.includes('60,0')
        && el('liquidatedGaugeValue').textContent.includes('66,7')
        && el('openGaugeValue').textContent.includes('33,3');
      const brl = number => number.toLocaleString('pt-BR', { style:'currency', currency:'BRL' });
      gauges[0].click();
      qa.stageNominalOnClick = !el('stageGaugeDetail').hidden
        && el('stageGaugeDetail').textContent.includes(brl(50000) + ' de ' + brl(100000))
        && gauges[0].getAttribute('aria-pressed') === 'true'
        && gauges[0].getAttribute('aria-controls') === 'stageGaugeDetail';
      gauges[1].click();
      qa.stageDetailSwitchesWithSelection = el('stageGaugeDetail').textContent.includes(brl(30000) + ' de ' + brl(50000))
        && gauges[1].getAttribute('aria-pressed') === 'true'
        && gauges[0].getAttribute('aria-pressed') === 'false';
      click('Provision');
      await waitFor(()=>el('provisionCompositionChart')?.querySelector('.provision-donut'),'provisionamentos');
      qa.provisionLoadsOnlyOnDemand = countDetail('provisionamentos') === 1 && countDetail(detailSlugs[1]) === 0 && countDetail(detailSlugs[2]) === 0;
      const provisionsCard = card('provisions');
      const actionsCard = card('actions');
      qa.provisionOnly = visible().join(',') === 'provisions,actions'
        && el('dashboardTabProvision').getAttribute('aria-selected') === 'true'
        && chartGrid.getAttribute('aria-labelledby') === 'dashboardTabProvision';
      qa.provisionCardsOrdered = Math.abs(rect(provisionsCard).width - rect(chartGrid).width) < 6
        && Math.abs(rect(actionsCard).width - rect(chartGrid).width) < 6
        && rect(actionsCard).top >= rect(provisionsCard).bottom - 6;
      const totalValue = provisionsCard.querySelector('.provision-donut-center strong');
      qa.provisionTotalFitsRing = !!totalValue
        && totalValue.scrollWidth <= totalValue.clientWidth + 2
        && totalValue.scrollHeight <= totalValue.clientHeight + 2;
      qa.provisionChartLoaded = !!el('provisionCompositionChart')?.querySelector('.provision-donut')
        && !!el('provisionCompositionLink')?.href;
      qa.actionBarsLoaded = el('provisionActionsChart').querySelectorAll('.provision-action-row').length === 2
        && el('provisionActionsChart').querySelectorAll('.provision-action-fill').length === 2
        && !el('provisionActionsChart').querySelector('.provision-action-line')
        && el('provisionActionsChart').textContent.includes('Escala horizontal em reais');
      const actionButton = el('provisionActionsChart').querySelector('.provision-action-row');
      if (actionButton) actionButton.click();
      qa.actionSelectable = !!actionButton && actionButton.getAttribute('aria-pressed') === 'true'
        && !el('provisionActionsDetail').hidden && el('provisionActionsDetail').textContent.includes('90.000');
      click('Execution');
      await waitFor(()=>nd.querySelector('.nd-treemap'),'naturezas');
      qa.executionLoadsOnlyOnDemand = countDetail(detailSlugs[1]) === 1 && countDetail(detailSlugs[2]) === 0;
      fit();
      qa.executionOnly = visible().join(',') === 'nd'
        && el('dashboardTabExecution').getAttribute('aria-selected') === 'true'
        && chartGrid.getAttribute('aria-labelledby') === 'dashboardTabExecution';
      qa.ndButtonsMatchGru = el('ndViewGeneralButton').classList.contains('gru-view-button')
        && el('ndViewDetailedButton').classList.contains('gru-view-button');
      qa.ndStageBalancesReconciled = nd.querySelectorAll('.nd-treemap-tile').length === 3
        && el('ndChartTotal').textContent.includes('2.700,50')
        && el('ndChartTotal').textContent.includes('4 NEs')
        && JSON.parse(new URL(el('ndReportLink').href).searchParams.get('vgs')).length === 3;
      qa.ndLabelsComplete = labelsFit(nd);
      qa.ndFullWidth = Math.abs(rect(card('nd')).width - rect(chartGrid).width) < 6;
      qa.generalModeHasGroups = el('ndViewGeneralButton').getAttribute('aria-pressed') === 'true'
        && nd.querySelectorAll('.nd-treemap-tile').length === 3;
      const generalTile = [...nd.querySelectorAll('.nd-treemap-tile')]
        .find(node => node.dataset.ndDescription === 'AUXILIO FINANCEIRO A ESTUDANTES');
      generalTile.click();
      qa.ndGeneralDrillsDown = el('ndViewDetailedButton').getAttribute('aria-pressed') === 'true'
        && !el('ndBackButton').hidden
        && nd.querySelectorAll('.nd-treemap-tile').length === 2
        && el('ndChartTotal').textContent.includes('2.700,50');
      const detailTile = nd.querySelector('.nd-treemap-tile');
      detailTile.click();
      qa.ndDetailShowsSelectedValue = detailTile.getAttribute('aria-pressed') === 'true'
        && !el('ndChartDetail').hidden
        && el('ndChartDetail').textContent.includes('registro(s)');
      el('ndBackButton').click();
      qa.ndBackRestoresOverview = el('ndViewGeneralButton').getAttribute('aria-pressed') === 'true'
        && el('ndBackButton').hidden && nd.querySelectorAll('.nd-treemap-tile').length === 3;
      el('ndViewDetailedButton').click();
      qa.ndDetailedAllCodes = nd.querySelectorAll('.nd-treemap-tile').length === 4
        && el('ndViewDetailedButton').getAttribute('aria-pressed') === 'true'
        && el('ndChartTotal').textContent.includes('2.700,50');
      fit();
      qa.ndLabelsCompleteAfterDrill = labelsFit(nd);
      el('dashboardTabExecution').dispatchEvent(new KeyboardEvent('keydown', {
        bubbles:true, key:'ArrowRight'
      }));
      qa.keyboardSwitchesTabs = el('dashboardTabRevenue').getAttribute('aria-selected') === 'true';
      await waitFor(()=>gru.querySelector('.gru-treemap'),'arrecadacao');
      qa.revenueLoadsOnlyOnDemand = countDetail(detailSlugs[2]) === 1;

      fit();
      qa.revenueOnly = visible().join(',') === 'gru';
      qa.gruCompositionLoaded = gru.querySelectorAll('.gru-treemap-tile').length === 3
        && gru.textContent.includes('SERVICOS EDUCACIONAIS');
      qa.gruLabelsComplete = labelsFit(gru);
      const code = gru.querySelector('[data-gru-code]');
      code.click();
      qa.gruClickShowsUsefulDetail = code.getAttribute('aria-pressed') === 'true'
        && !el('gruSelectionDetail').hidden
        && el('gruSelectionDetail').textContent.includes(code.dataset.gruCode);
      el('gruViewMonthsButton').click();
      qa.gruMonthlyAlternative = el('gruTreeChart').querySelectorAll('.gru-month-button').length >= 1
        && !el('gruTreeChart').hidden && gru.hidden;
      qa.gruMonthScaleInReais = el('gruTreeChart').querySelectorAll('.gru-month-axis-tick').length === 5
        && el('gruTreeChart').querySelector('.gru-month-axis').textContent.includes('R')
        && el('gruTreeChart').querySelector('.gru-month-positive') !== null
        && el('gruTreeChart').querySelector('.gru-month-negative') !== null;
      el('gruViewCodesButton').click();
      qa.gruBackToCodeView = !gru.hidden && el('gruTreeChart').hidden;

      click('Provision'); click('Execution'); click('Revenue');
      qa.revisitedTabsDoNotRepeatFetch = detailSlugs.every(slug=>countDetail(slug)===1);
      click('Overview');
      qa.switchRestoresOverview = visible().join(',') === 'stages,expense,rap';
      qa.noHorizontalOverflow = document.documentElement.scrollWidth <= window.innerWidth + 4;
      qa.kpisAlwaysVisible = rect(el('budgetBase')).width > 0
        && rect(el('gruCollected')).width > 0;
      qa.dashboardCardPaddingConsistent = cards.every(node =>
        Math.abs(parseFloat(style(node).paddingLeft)
          - parseFloat(style(cards[0]).paddingLeft)) < .5);
      qa.chartLinksUseSameWording = [...document.querySelectorAll(
        '.dashboard-charts--overview .financial-chart-link, .dashboard-charts--overview .rap-composition-link'
      )].every(link => link.textContent.trim() === 'Ver relatório ↗');
      qa.catalogStillUsable = document.querySelectorAll('#rows [data-favorite-report]').length === 7
        && !!el('search') && !!el('catalogScope') && !!el('exportCsv') && !!el('searchMode');
      const searchCount=()=> (window.__dashboardFetchCalls||[]).filter(url=>
        new URL(url,location.href).pathname.endsWith('/data/search-index.json')).length;
      const search=el('search'), mode=el('searchMode');
      search.value='provisionamentos'; search.dispatchEvent(new Event('input'));
      qa.metadataSearchDoesNotFetchContent=mode.value==='metadata' && searchCount()===0
        && document.querySelectorAll('#rows [data-favorite-report]').length===1;
      search.value='palavra exclusiva'; search.dispatchEvent(new Event('input'));
      qa.metadataDoesNotMatchContentOnly=searchCount()===0
        && document.querySelectorAll('#rows [data-favorite-report]').length===0;
      mode.value='content';mode.dispatchEvent(new Event('change'));
      await waitFor(()=>document.querySelectorAll('#rows [data-favorite-report]').length===1,'pesquisa no conteúdo');
      qa.explicitContentSearchOnce=searchCount()===1 && !el('exportCsv').disabled;
      mode.value='metadata';mode.dispatchEvent(new Event('change'));
      qa.metadataScopeRestored=searchCount()===1
        && document.querySelectorAll('#rows [data-favorite-report]').length===0;
      mode.value='content';mode.dispatchEvent(new Event('change'));
      qa.cachedContentSearch=searchCount()===1
        && document.querySelectorAll('#rows [data-favorite-report]').length===1;
      mode.value='metadata';mode.dispatchEvent(new Event('change'));
      search.value='';search.dispatchEvent(new Event('input'));
      qa.catalogSearchNoHorizontalOverflow=document.documentElement.scrollWidth<=window.innerWidth+4;

      document.documentElement.dataset.dashboardQa = encodeURIComponent(JSON.stringify(qa));
    } catch (error) {
      document.documentElement.dataset.dashboardQa = encodeURIComponent(JSON.stringify({
        browserScriptError: String(error),
        stack: String(error?.stack || '').slice(0, 1200)
      }));
    }
  }
  setTimeout(verify, 200);
}());
