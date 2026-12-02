# Estado de continuidade — Plano diretor E01–E12

## E01 — Correção dos testes integrada; recuperação operacional a verificar
- Base examinada: 1b9b531952048abb22f33e8b582d06978e744bf7.
- Falha reproduzida nos logs de 01 e 02/12/2026: teste estrutural exigia 11 linhas em relatório operacional com 10 linhas legítimas.
- Conferência do HTML de 28/11: dez detalhes, sete totais/subtotais, total de R$ 99.012,40.
- Alteração: teste estrutural conserva linhas da grade; fixture sintética imutável; conciliação do crédito com linhas físicas do HTML e total geral, usando Decimal.
- Nenhum dado financeiro, parser, workflow de coleta, secret ou política de retenção alterado.
- PR #79 integrada em 515561b2688544c7195e8e883edfcc38ae0fcc3c; CI 46903023713: 139 Python e 125 JavaScript aprovados, smoke tests e validação estática aprovados.
- Pendente: verificar a primeira execução real de Process Emails and Update Repository após o merge. Não confundir aprovação de testes com recuperação da coleta. Não reexecutar workflow antigo de commit anterior.

## E02 — Atualidade dinâmica e saúde operacional (integrado)
- Idade/status recalculados com a data civil de Brasília, respeitando periodicidade, limites e a tolerância de segunda-feira; datas inválidas/futuras ficam indisponíveis.
- Catálogo, ordenação, filtros, CSV e alertas usam a mesma classificação. Aviso visível de relatórios fora da periodicidade, recalculado na mudança de dia.
- Data de geração do índice não é apresentada como comprovação de coleta. Consulta voluntária da última execução de coleta/ retenção pela API pública do GitHub, sem token; falha de rede ou limite de API é exibido como estado não verificável, com link para histórico. Não consulta IMAP nem gera commits.
- CI ampliada para alterações de assets e páginas. Testes adicionados para fuso, virada de dia, periodicidade, data inválida, metadados congelados, catálogo e indisponibilidade da consulta operacional.
- PR #80 integrada em b7b529ea01f4fe6621eede54c169e5eb651df4b5; CI 46903697600: 139 Python e 130 JavaScript aprovados. Pendente: validação do acesso real à API pública no navegador publicado; competência/fechamento permanece distinta.

## E04 — Privacidade (antecipado, prevenção e inventário em homologação)
- Amostra de 10 JSONs operacionais e HTML de suprimento de fundos confirmou 2 CPFs distintos (36 ocorrências no JSON e 10 no HTML); 1.592 UIDs no mapa de fontes e 19 nos metadados do índice. Não registrar valores originais nos logs nem no plano.
- Prevenção: mascaramento de CPF formatado válido, CPF sem pontuação e SIAPE somente quando explicitamente rotulados; HTML/texto recebido, HTML atual na raiz, novos parsings, relatório atual, índice de busca derivado e séries. UIDs novos no mapa registram apenas presença; metadados publicados novos mantêm campo nulo.
- Auditoria somente leitura da árvore pública atual, com totais e caminhos (sem valores), em workflow independente. Não exclui, não reescreve histórico, não altera fonte/caches históricos existentes.
- Limitações: não detecta todos os dados pessoais, números sem contexto ou identificadores divididos em tags; fontes e snapshots legados permanecem expostos até remediação controlada. Necessário preservar fonte oficial em ambiente autorizado, auditar, planejar migração e verificar referências, hashes, valores e histórico Git. Não interpretar o inventário como garantia de ausência de exposição.
- Pendente: CI, inventário real da árvore, merge, remediação do legado e verificação de prevenção na coleta real.

## Próximas etapas
1. E01: confirmar processamento real e conciliação dos relatórios recuperados.
2. E02: verificar a consulta operacional no site publicado.
3. E04: homologar e medir inventário de privacidade; priorizar remediação legada. E03: integridade; E11: transição de exercício; E05/E06/E07: retenção e publicação; E08/E09/E10/E12: evolução e integração.
4. Retenção: PR automático bloqueado por configuração de Actions; branch maintenance/retention-review-46763541399 não integrada. Não autorizar exclusão automática nem alterar configuração sem revisão específica.
