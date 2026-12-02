# E11 — Preparação da transição de exercício 2026–2027 (primeiro incremento)

A data do e-mail/extração não prova o exercício contábil. A posição extraída em janeiro pode conter 013/014 do exercício anterior, ou dados do exercício novo. O código anterior inferia o exercício exclusivamente do título ou ano da extração; o resumo compacto ainda descartava esse metadado.

- `exercise_context.py`: registra ano indicado pelo título e/ou cabeçalhos de competências; múltiplos anos ou conflito geram ambiguidade; sem evidência, mantém fallback legado marcado como não confirmado. Não usa ano da NE como exercício de execução de RAP.
- Gerador e resumo compacto preservam metadados de exercício e origem; séries são de extrações, não movimentos do período, e cada ponto tem referência própria.
- Comparações e alertas entre relatórios não usam fontes de exercício incompatível, ambíguo ou não confirmado em janeiro. A comparação indicativa fora de janeiro pode utilizar o ano da extração com ressalva. Alertas de pago > liquidado usam somente o mesmo relatório auditado.
- `SERIES_START_DATE` parametriza o horizonte histórico sem alterar o exercício de comparação. Por compatibilidade e volume, o padrão de extração permanece 2026-01-01; aceita início em 2024 ou posterior. O inventário do plano de 28/11 identificou 88 pontos retidos em 2025 e 1.026 em 2026; não ampliar o payload sem aferição de tamanho. Não altera retenção ou elimina arquivos.
- 000, 013 e 014 são evidência de referência do exercício, não meses civis. Regras de período existentes são preservadas.

Pendente: homologação das suítes e execução real com dados de 2027; confirmar periodicidades/competência em relatórios que não têm evidência no título/cabeçalho; implementar seleção por exercício no catálogo e, somente com cobertura comprovada, navegação histórica do painel. Não deduzir o exercício de execução de RAP de seu ano de inscrição. Não confundir extração com fechamento.
