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


## E03 — Integridade financeira (primeiro incremento integrado)
- PR #82, merge bd88080382104cc9f0827b97ff22dd37aef8fe93; CI 46904764874: 147 Python e 130 JavaScript aprovados.
- Auditoria independente em centavos, sem inferir coluna monetária nem converter ausência em zero. Amostra: 6 relatórios, 11 métricas conciliadas; 343 chaves únicas equivalentes entre execução e saldos; comparações apenas com cobertura, datas e exercício compatíveis.
- Avisos diagnósticos; não bloqueia recebimento por divergência contábil. Validar resultados da nova coleta e ampliar cobertura.

## E05 — Retenção e inventário (em homologação)
- PR #83, head 8e9e19b0606395a390785c34b651672cf4ed0fd6; testes unitários aprovados (46905213809); revisão completa 46905214066 em execução no último exame.
- Rotina agendada somente leitura, manifestos limitados a 5.000 JSON e 500 HTML; inventário por bytes e categoria. Preparação manual exige confirmação de backup e revisão, SHA fixo, validação de hashes e elegibilidade; nenhum merge automático.
- Não houve exclusão, mudança de permissões ou reescrita de histórico. Branch anterior maintenance/retention-review-46763541399 não integrada. Verificar nova revisão e inventário antes de qualquer preparação manual.

## E11 — Transição de exercício (primeiro incremento integrado)
- PR #84, merge 0c45f5901f928831e23c3b1eb959e79b076697b6; CI 46905761646: 152 Python e 131 JavaScript aprovados; diagnóstico de parser 46905761448 aprovado.
- Referência de exercício preservada com evidência no título/cabeçalhos de períodos, inclusive 000/013/014. Ambiguidade explícita; ano da extração não comprova exercício. Bloqueio de comparações incompatíveis e de janeiro sem referência; alerta pago/liquidado na mesma origem.
- SERIES_START_DATE configurável, mínimo 2024-01-01; padrão 2026-01-01 mantido para compatibilidade. Não houve expansão automática da carga histórica nem implementação de seletor histórico completo.

## Próximas etapas e bloqueios
1. E04: PR #81; testes e diagnóstico do head original aprovados (46904300788 e 46904300792); inventário 46904301237 ainda em execução no último exame. Compatibilização com E11 em novo head, exige revalidação. Inventariar o legado sem divulgar valores; remediação depende de preservação autorizada e rastreabilidade, sem exclusões/regravação em massa.
2. E01: verificar processamento real de e-mails no commit atual e conciliar os resultados; não reexecutar run antigo. E02: verificar publicação Pages e consulta operacional real.
3. E05: verificar revisão e tamanho real; não preparar exclusões sem backup independente verificado. E06/E07: projeto de publicação mínima e desempenho condicionado ao inventário, proteção de dados e estabilidade da coleta.
4. E08/E09/E10/E12: evolução técnica e gerencial, integração ao Observatório e documentação final após os controles fundamentais.
