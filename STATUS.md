# Estado de continuidade — Plano diretor E01–E12

Revisão de referência verificada: 4bc1b98488e6dc4274808b4dc1a3d304ed09b2d6 (02/12/2026, dados da coleta posterior à integração do PR #91). As evidências abaixo substituem os estados pendentes antigos; o histórico anterior permanece no Git. Não confundir aprovação de CI com recuperação da coleta.

| Etapa | Estado verificado | Evidência / pendência |
|---|---|---|
| E01 | Coleta recuperada e confirmada | #79, #87, #91; CI da main 46924856116 aprovada. Coleta real 46924856235 aprovada; 36 encontradas/processadas/confirmadas, zero falhas; 193 testes Python no run. |
| E02 | Primeiro incremento integrado | #80; atualidade civil Brasília e consulta voluntária Actions; validar no Pages publicado. |
| E03 | Primeiro incremento integrado | #82; 6 relatórios/11 métricas conciliadas em 02/12, 364 chaves equivalentes; exercício entre fontes ainda não comprovado. #94 aberto para homologação. |
| E04 | Prevenção integrada; legado pendente | #81, #91, #92; mascaramento conhecido, minimização de logs e manifesto local. Não garante anonimização; não houve backup efetivo. |
| E05 | Controles integrados; remoção bloqueada | #83, #92; inventário anterior 7,45 GB/216.761 arquivos. Limites 5.000 JSON/500 HTML; backup independente e revisão exigidos. |
| E06 | Piloto temporário homologado, não implantado | #85, #88, #90; run 46921986413 aprovado em navegador desktop/mobile e CSV; piloto anterior 273.120.926 bytes/111 arquivos/22 relatórios. |
| E07 | Primeiro incremento integrado | #89; evita carga inicial de detalhamentos ocultos (~1.088.229 bytes brutos), valida identidade/hash/data; busca normalizada. |
| E08 | Primeiro incremento proposto nesta revisão | Extração de I/O JSON e versionamento conjunto, sem mudança de parser, esquema ou dependências. CI necessária antes de integração. |
| E09 | Primeiro incremento em homologação | #95; alertas de limiar com evidência explícita. |
| E10 | Diagnóstico de compatibilidade realizado | #95; integração suspensa no Observatório; manter bases independentes. |
| E11 | Primeiro incremento integrado | #84; referência explícita e ambiguidade do exercício, 000/013/014, SERIES_START_DATE mínimo 2024; padrão 2026; seletor histórico pendente. |
| E12 | Documentação inicial em consolidação | ROADMAP, STATUS, CHANGELOG, DATA_CONTRACT, METRICS, RETENTION, RUNBOOK e INTEGRATION; revisão contínua. |

## Checkpoint operacional — coleta real recuperada
- Run 46924856235 concluído com sucesso; 36 mensagens encontradas e processadas, 36 confirmações IMAP, zero falhas. Commit de dados 4bc1b98488e6dc4274808b4dc1a3d304ed09b2d6. Validação: 0 erros, 3 avisos, 50 JSONs verificados.
- Índice gerado 02/12/2026 13:29:55 -03:00; 22 relatórios, 12 passaram de 28/11 para 02/12; 16 atualizados, 6 desatualizados: liquidações/pagamentos por natureza, despesas stricto sensu, RIP imóveis, saldo por ND, suprimento de fundos (empenhos e liquidações/pagamentos). A falta de recebimento de outros relatórios não é resolvida pela recuperação do coletor.
- Conferência independente em centavos: 11 métricas de seis relatórios conciliadas; despesa e saldos com 364 chaves únicas equivalentes, mesma data, referência de exercício unconfirmed em ambos. Igualdade aritmética não comprova exercício. Não inferir competência pela extração.
- Retenção em dry-run: 3.720 HTMLs considerados, 1.118 preservados, 2.602 candidatos; 1.082 cache hits, 36 processamentos novos. Nenhuma remoção efetivada pela coleta.
- CI pós-merge #91 46924856116 aprovada. Pages 46924854083 cancelado por atualização posterior; 46926269799 em andamento na última consulta, relativo ao commit de dados atual.
- #93, #94 e #95 atualizados sobre a revisão de dados recuperada sem alterar os dados. Nenhuma CI dos novos PRs localizada até a verificação prévia; não integrar sem homologação.

## Ordem de retomada
1. Confirmar Pages 46926269799, revisar três avisos e seis relatórios fora da periodicidade. Coleta/ack e conciliação individual já conferidas; reavaliar nas execuções posteriores.
2. Homologar a extração E08; manter compatibilidade e avaliar dependências separadamente com versões verificadas.
3. E03b/E09: reforçar evidência de exercício e cobertura; análises gerenciais com dados ausentes explícitos.
4. E10: navegação e comparação entre fontes com contrato explícito; nada de substituir o Tesouro pelo Observatório sem evidência.
5. E04/E05/E06: custodiante, destino privado, manifesto e restauração independentes, política de URLs e acesso; nenhuma exclusão, mudança de Pages ou reescrita de histórico sem autorização específica.
6. E11/E12: seleção histórica sem misturar exercícios; atualização contínua de contratos e documentação.

Documentos complementares em docs/. rollback de alterações de código por revert do PR correspondente, sem reverter commits financeiros posteriores.

## Programa A — consolidação coordenada (02/12/2026)
- Pages 46926269799: concluído com sucesso sobre `4bc1b984`; artefato 222.636.316 bytes, build 7min56s, deploy 3min03s.
- Homologações individuais aprovadas dos heads exatos: #93 46929244872 e 46929245058 (parser), #94 46927828899, #95 46928265498, #96 46930094303, #97 46928693386.
- Candidato conjunto preserva os cinco heads, combina apenas os hunks não sobrepostos de dashboard.js e conserva a árvore de dados de 4bc1b984. Validar CI conjunta e parser; integrar em uma única janela para evitar cinco reconstruções/publicações concorrentes.
- Não considerar o conjunto implantado antes de confirmação de merge, nova CI, rebuild, coleta e Pages. Próximas tarefas: B1 diagnóstico da programação na origem, B3 UIDVALIDITY, C2/C3 contrato de identidade e caminhos, D4/D5 segurança de HTML e visualizador; H1/H4 cobertura histórica e virada. Ver CONSOLIDATION.md.

## Continuidade da consolidação — 02/12/2026, 23h09 (Brasília)
- Main de referência ainda `4bc1b98488e6dc4274808b4dc1a3d304ed09b2d6`. Candidato original #98 `f66a859ba`: nenhuma execução conjunta ou status de CI localizado.
- O #105 `6cd2506b` é descendente direto do candidato original (1 commit, 0 atrás), altera exclusivamente .github/workflows/tests.yml (5 adições, 1 remoção), CI 46951456897 aprovada. Incorporado ao candidato A por ancestralidade, sem squash/force: capturas reais do viewer ficam no runner; só duas capturas sintéticas são carregadas. Os testes de relatórios reais permanecem; dashboard usa fixture sintética. Não houve exclusão de artefatos anteriores.
- Revalidar o novo head exato de #98 em Unit Tests e Parser Diagnostics antes de integrar à main. Confirmar que a coleta não está concorrente e que a revisão financeira não mudou; preservar ancestralidade dos PRs originais. #105 integra-se com A, não requer merge separado; #102 permanece empilhado, revalidar base depois de A.
- #99 B3 sem CI localizada; #100 C2/C3 (46933898507 e 46933898501), #101 D5 (46932899325), #102 B2 (46937180561), #103 H1 (46937094828), #104 H4/H5 (46949238513) passaram individualmente; #106 B8 `6cdb01f8` com execução 47017454425 iniciada. B8 registra somente contagens por slug cadastrado antes da geração; não comprova publicação ou confirmação IMAP. Revalidar compatibilidade e CI dos candidatos sobre revisão corrente.
- Nenhuma modificação financeira, mudança de secrets, publicação, retenção, histórico ou visibilidade. B1 requer prova do agendamento de origem; B4 requer custódia privada; B5/B6/B7 e C4 precisam de desenvolvimento independente e homologação. Evitar multiplicar PRs sem fechar os gates existentes.

## Checkpoint — 03/12/2026, 06h59 (Brasília)
- Programa A #98 integrado em 2504838e; #93–#97 e #105 fechados como integrados. Rebuild 47017944045, parser 47017944150 e CI 47017944079 aprovados; publicação inicial cancelada por revisão posterior, Pages 47018665160 e 47046234140 aprovados. Main de referência 69298814, índice 03/12 às 02h55: 22 relatórios. Coleta programada 47045529591: 198 testes, zero mensagens encontradas/processadas/ignoradas/falhas, zero confirmações solicitadas; data_changed=true. Não prova processamento de mensagem nova. Retenção 47031638311 concluída; não inferir exclusões.
- Candidato conjunto B/C/D/H: #100, #101, #102, #103, #104, #106. Preserva ancestrais, dados da main 69298814 e blobs dos incrementos; os três hunks de segurança em report-viewer.js foram aplicados sobre A, com remoção de uma linha de contexto obsoleta para preservar o novo rótulo de data e a referência de exercício. Não incluir #99/B3 até validação de B5 e CI. Exigir Unit Tests e Operational Data Contract na revisão conjunta, auditoria de dados correntes, ausência de coleta concorrente e revalidação se a main avançar. Integrar por merge, conferir fechamento dos originais e publicação/coleta. Não modificar custódia, retenção, visibilidade, secrets, filtros de e-mail ou histórico financeiro.

## Checkpoint após consolidação B/C/D/H e IMAP — 03/12/2026
- #107 integrado em 4266da18, CI 47094244528 (222 Python, 143 JS), contrato 47094244542 (22 relatórios, zero erros; fontes HTML não verificadas), CI pós-merge 47094604423 e Pages 47094601938 aprovados. #100/#101/#103/#104/#106 encerrados por integração; #102 encerrado administrativamente com ancestralidade comprovada (comentário 7377350143).
- #99 B3/B5 integrado em a01ea54c, CI conjunta 47094797141 e pós-merge 47100465895 aprovadas. Pages 47100462964 em andamento na consulta inicial; coleta com mensagens novas ainda não demonstrada. Não presumir que falha de verificação após STORE deixa mensagem não lida.
- #108 B6 (0173c36d): gravação atômica e contagens de armazenamento, cinco testes novos e regressão ampliada; CI e coleta real pendentes. Sem arquivo de versões intermediárias ou regra de prevalência; exigem evidência e custódia.
- Novo candidato H1/H4/H5/C4: CI read-only com leitura integral dos snapshots selecionados, séries e catálogo; diagnóstico de ausência de definidos e baseline opcional, sem bloqueio financeiro. A leitura independente atual encontrou 22 definidos/22 publicados, 1.102 posições selecionadas no índice e 6 relatórios desatualizados. Exigir CI real; depois integrar aviso comparativo ao pipeline, B7 evidência da data e preparação 2027. Não alterar o horizonte automaticamente.

## Consolidação B6/B7/C4/H — 03/12/2026
- Main avançou de a01ea54c para 2a12527f apenas por atualização experimental CGU (experimentos/integracao-apis/dados/cgu-ug-158459.json). Pages 47100462964 cancelado, sucessor 47101443168 em execução. Nenhuma coleta nova pós-#99 demonstrada.
- #108 0173c36d CI 47100951091 aprovada; #109 17ec0431 CI 47101184186 e History and Coverage Audit 47101184493 aprovadas; #110 c4bc6c65 CI 47101595233 aprovada. Três conjuntos de arquivos disjuntos, candidato consolidado sobre 2a12527f, preservando todos os ancestrais e dados. Exigir CI conjunta e auditoria real, confirmação da revisão corrente e ausência de concorrência antes de merge. Revalidar se a main mudar.
- Auditoria real #109 (47101184493): 1.102/1.102 snapshots selecionados lidos, 942.237.419 bytes brutos, zero erros; 1.882 entradas no cache, 780 fora da seleção. Extrações 2025: 88; 2026: 1.014. Exercício indicado: 2024=10, 2025=116, 2026=189; não confirmado=787, ambíguo=0. 224 com cabeçalhos 000/013/014, 1.066 sem referência armazenada. Antes de 2026: 88/88, 24.787.165 bytes, 23 indicados 2025, 65 não confirmados. Séries: 22, 1.014 posições publicadas, 88 omitidas; 10/93/189 para 2024/2025/2026 e 722 não confirmadas. Não há prova de backup ou integridade contábil; não ampliar horizonte automaticamente. Checkout de auditoria é efêmero, sem cópia permanente ou artefatos de dados.
- B7: 22/22 datas publicadas com aviso date_from_filename e sufixo coerente; 11 primeiros HTMLs sem padrão bruto reconhecido pelo parser. #110 explicita origem não comprovada de geração, data informada e exercício no visualizador, catálogo e exportação. Não muda métricas ou comparação; fonte/fechamento confiáveis dependem de investigação na origem. B6 não determina precedência nem guarda versões intermediárias; C4 ainda não captura índice anterior automaticamente a cada geração. Próximo: homologar candidato conjunto, observar coleta real pós-#99, B6, B7 e C4 operacional, piloto histórico 2027 sem deploy e controles de privacidade/custódia. Nenhuma exclusão ou alteração de secrets, visibilidade ou retenção autorizada.
