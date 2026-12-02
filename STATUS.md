# Estado de continuidade — Plano diretor E01–E12

## E01 — Restabelecimento da coleta (em homologação)
- Base examinada: 1b9b531952048abb22f33e8b582d06978e744bf7.
- Falha reproduzida nos logs de 01 e 02/12/2026: teste estrutural exigia 11 linhas em relatório operacional com 10 linhas legítimas.
- Conferência do HTML de 28/11: dez detalhes, sete totais/subtotais, total de R$ 99.012,40.
- Alteração: teste estrutural conserva linhas da grade; fixture sintética imutável; conciliação do crédito com linhas físicas do HTML e total geral, usando Decimal.
- Nenhum dado financeiro, parser, workflow de coleta, secret ou política de retenção alterado.
- Validação pendente: CI do PR; após aprovação, integrar e verificar a primeira execução real de Process Emails and Update Repository (não confundir aprovação de testes com recuperação da coleta).

## Próximas etapas
1. E01: confirmar CI, merge e processamento real.
2. E02: atualidade dinâmica em Brasília, sem depender de metadados congelados; indicador de saúde separado da geração financeira.
3. E03/E04: integridade e privacidade; E11: transição de exercício; E05/E06/E07: retenção e publicação; E08/E09/E10/E12: evolução e integração.
4. Retenção: PR automático bloqueado por configuração de Actions; branch maintenance/retention-review-46763541399 não integrada. Não autorizar exclusão automática nem alterar configuração sem revisão específica.
