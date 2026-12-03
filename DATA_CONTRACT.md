# Contrato de dados — API estática

Base examinada: esquema 1.6 na revisão 19491563fedb02a76c699cbd4753f15f64c06ca7. Não é API autenticada nem garantia de disponibilidade histórica permanente. Os caminhos permanecem relativos ao Pages; o perfil operacional piloto não anuncia snapshots individuais.

| Recurso | Estrutura observada | Consumo |
|---|---|---|
| data/index.json | schema_version, generated_at, api, reports[], history_count | catálogo e caminhos declarados |
| data/reports/<slug>.json | slug, title, date, date_iso, columns, rows, totals, row_types, metadata, quality, metrics, metrics_meta, column_schema | relatório detalhado |
| data/series/<slug>.json | slug, series_min_date, series_date_basis, omitted_before_min_date, series[] | pontos por extração; hash_conteudo, métricas, totais, exercício |
| data/dashboard-summary.json | schema_version, summary_version, generated_at, reports por slug | resumo sem linhas de detalhe |
| data/report-definitions.json | reports por slug | configuração semântica/periodicidade e regras de métricas |
| data/search-index.json | documents[] | busca derivada; não é fonte independente |
| data/run-log.json | last_run, recent_runs | diagnóstico resumido, anterior à confirmação IMAP |

Regras de compatibilidade:
- Consumir caminhos do índice, não presumir que um caminho histórico exista. Verificar slug, date_iso, hash de conteúdo e coerência de versões antes de combinar relatório/resumo. O índice e o resumo usam exatamente o mesmo generated_at; esse carimbo é versão de publicação, não extração.
- date_iso é data de relatório/extração. metadata.exercicio pode ser legado/fallback; exercise_reference.status distingue indicado, ambíguo e não confirmado (valores de código: indicated, ambiguous, unconfirmed). Não confundir com competência/fechamento.
- rows são detalhes, totals são separados. Não somar os dois; não somar saldos de períodos sem regra específica. Ausência, nulo, inválido e zero são diferentes.
- Métricas exigem origem e qualidade em metrics_meta, inclusive fallback. Contrato de cálculo em METRICS.md.
- Cabeçalhos dinâmicos: consultar column_schema, manter identificadores como texto e competências 000/013/014 como períodos contábeis, não datas civis.
- Consumidor deve tolerar campos adicionais, detectar ausências e apresentar indisponibilidade. Não exportar UID nem assumir que dados históricos estão integralmente mascarados.
- Alterações incompatíveis exigem versão explícita, testes com dados sintéticos e validação de consumidores. A extração E08 mantém esquema, serialização, nomes e caminhos.
