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
