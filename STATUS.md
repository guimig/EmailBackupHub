# Estado de continuidade — Plano diretor E01–E12

Revisão de referência verificada: 19491563fedb02a76c699cbd4753f15f64c06ca7 (02/12/2026, PR #91 integrado). As evidências abaixo substituem os estados pendentes antigos; o histórico anterior permanece no Git. Não confundir aprovação de CI com recuperação da coleta.

| Etapa | Estado verificado | Evidência / pendência |
|---|---|---|
| E01 | Correções integradas; recuperação operacional pendente | #79, #87, #91; CI da main 46924856116 aprovada. Coleta real 46924856235 estava em andamento no checkout; verificar resultado e confirmação IMAP. |
| E02 | Primeiro incremento integrado | #80; atualidade civil Brasília e consulta voluntária Actions; validar no Pages publicado. |
| E03 | Primeiro incremento integrado | #82; 6 relatórios/11 métricas conciliadas na posição de 28/11, 343 chaves equivalentes. Reauditar após nova coleta, reforçar evidência de exercício. |
| E04 | Prevenção integrada; legado pendente | #81, #91, #92; mascaramento conhecido, minimização de logs e manifesto local. Não garante anonimização; não houve backup efetivo. |
| E05 | Controles integrados; remoção bloqueada | #83, #92; inventário anterior 7,45 GB/216.761 arquivos. Limites 5.000 JSON/500 HTML; backup independente e revisão exigidos. |
| E06 | Piloto temporário homologado, não implantado | #85, #88, #90; run 46921986413 aprovado em navegador desktop/mobile e CSV; piloto anterior 273.120.926 bytes/111 arquivos/22 relatórios. |
| E07 | Primeiro incremento integrado | #89; evita carga inicial de detalhamentos ocultos (~1.088.229 bytes brutos), valida identidade/hash/data; busca normalizada. |
| E08 | Primeiro incremento proposto nesta revisão | Extração de I/O JSON e versionamento conjunto, sem mudança de parser, esquema ou dependências. CI necessária antes de integração. |
| E09 | Pendente | Leitura gerencial com atualidade, cobertura e qualidade explícitas; preservar métricas e distinção de recortes. |
| E10 | Contrato e critérios iniciais; integração de dados pendente | INTEGRATION.md; não combinar fontes por semelhança de rótulo. |
| E11 | Primeiro incremento integrado | #84; referência explícita e ambiguidade do exercício, 000/013/014, SERIES_START_DATE mínimo 2024; padrão 2026; seletor histórico pendente. |
| E12 | Documentação inicial em consolidação | ROADMAP, STATUS, CHANGELOG, DATA_CONTRACT, METRICS, RETENTION, RUNBOOK e INTEGRATION; revisão contínua. |

## Checkpoint operacional
- Índice consultado: gerado 02/12/2026 12:57:37 -03:00, 22 relatórios. Datas de extração: 12 em 28/11/2026, 4 em 31/10/2026, 1 em 08/10/2026, 2 em 01/10/2026, 2 em 25/06/2026 e 1 em 31/12/2025. Não inferir exercício ou competência pela data.
- Último rebuild bem-sucedido conhecido: 46919756147; não prova coleta.
- CI do PR #91 46922950181: 185 Python e 134 JS aprovados; CI pós-merge 46924856116 aprovada.
- Pages 46922726047 aprovado no commit 48b4295; Pages 46924854083 ainda em andamento na consulta inicial.
- Aguardar resultado da coleta 46924856235 antes de integrar alterações que avancem main e possam disputar publicação. Se houver falha, investigar etapa e retry; não executar versão antiga do coletor.

## Ordem de retomada
1. Verificar resultado agregado da coleta, confirmação IMAP, revisão da main, atualização de datas/hashes, conciliação e Pages. Não considerar no-op ou zero e-mails como avanço documental.
2. Homologar a extração E08; manter compatibilidade e avaliar dependências separadamente com versões verificadas.
3. E03b/E09: reforçar evidência de exercício e cobertura; análises gerenciais com dados ausentes explícitos.
4. E10: navegação e comparação entre fontes com contrato explícito; nada de substituir o Tesouro pelo Observatório sem evidência.
5. E04/E05/E06: custodiante, destino privado, manifesto e restauração independentes, política de URLs e acesso; nenhuma exclusão, mudança de Pages ou reescrita de histórico sem autorização específica.
6. E11/E12: seleção histórica sem misturar exercícios; atualização contínua de contratos e documentação.

Documentos complementares em docs/. rollback de alterações de código por revert do PR correspondente, sem reverter commits financeiros posteriores.
