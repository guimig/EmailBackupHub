# Métricas e qualidade financeira

Fonte das regras: report_definitions.py, data_generator.py, rap_metrics.py e financial_audit.py; evidência e limites em [docs/financial-reconciliation.md](docs/financial-reconciliation.md).

| Família auditada | Métricas do primeiro incremento |
|---|---|
| Crédito | credito_disponivel |
| Provisionamentos | provisionado |
| GRU | gru_arrecadada |
| RAP | rap_pago, rap_a_pagar |
| Execução da despesa | empenhado, liquidado, pago |
| Saldos do exercício | saldo_a_liquidar, liquidado_a_pagar, pago |

A auditoria independente usa centavos inteiros, coluna descritiva única, total geral único, detalhes e metadados de origem. Estados: conciliado, divergente, parcial, indisponível. Avisos não são certificação contábil nem bloqueio de coleta automático.

Para comparar fases/saldos, verificar fonte, exercício, data, cobertura única de NE/ND/ND detalhada e conciliação das bases. O campo legado exercicio pode ser inferido da extração: reforçar verificação de exercise_reference no próximo incremento, sem retroagir ou imputar exercício. Não agregar valores de fontes/dimensões diferentes, somar saldos acumulados, usar subtotais como totais ou transformar ausência em zero. Gráficos e exportações devem conservar contexto e proveniência.
