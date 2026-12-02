# E07 — Desempenho incremental do dashboard

## Diagnóstico medido em 02/12/2026
O resumo compacto (1,52 MB na revisão examinada) era carregado no início, mas três relatórios detalhados eram imediatamente requisitados mesmo com suas abas ocultas: provisionamentos 86.452 bytes, GRU 287.893 bytes e saldos de empenhos 713.884 bytes. Soma: 1.088.229 bytes não comprimidos, além de parsing e renderizações ocultas. O índice textual de busca tinha 8.255.682 bytes e a normalização de todos os textos era repetida a cada filtragem.

## Alterações
- Visão geral mantém KPIs, fases, RAP e avisos. Detalhamentos somente quando a aba correspondente é aberta; reabertura preserva seleção e não repete requisição. Tema/novo resumo invalida renderizações, sem invalidar cache do documento da mesma versão.
- Busca continua completa e carregada sob demanda. Normalização ocorre uma vez por versão, sem manter duas cópias completas do texto bruto e normalizado. Filtros não recalculam financeiro.
- O resumo e o fallback detalhado devem corresponder ao slug, data e hash informados pelo catálogo quando disponíveis; resposta HTTP inválida ou versão incompatível não vira indicador financeiro.
- Smoke tests desktop/mobile passam a verificar explicitamente que nenhuma requisição detalhada ocorre na visão geral, que cada aba carrega seu próprio documento e que revisitas não duplicam requests. Testes de busca e versões de dados.
- Não altera parser, métricas, fontes, estrutura das páginas ou retenção. A economia de 1,09 MB é estimativa de bytes brutos da carga inicial quando o resumo compacto válido está disponível, não medição de tempo de navegação ou compressão.

Próximos passos: após recuperação da coleta e publicação, medir carga real, latência, uso de memória e cobertura do perfil operacional. Avaliar compactação seletiva do resumo sem quebrar API existente. E08/E09 dependem da estabilidade e dos critérios de aceitação de E04/E06.
