# H4/H5 — Auditoria de séries e transição de exercício

Referência: main 4bc1b98488e6dc4274808b4dc1a3d304ed09b2d6, índice de 02/12/2026. Continuação de H1 (#103), sem dependência de código daquele PR.

## Evidência observada diretamente nas 22 séries

- 1.030 posições publicadas e 88 omitidas pelo horizonte; total 1.118. Classificação: 734 sem exercício confirmado, 192 de 2026, 94 de 2025, 10 de 2024.
- Saldo de empenhos a liquidar mês a mês: 71 posições de 2025, extraídas entre 01/01 e 02/12/2026; cabeçalhos JAN/2025 a DEZ/2025, 013/2025 e 014/2025. Relatório diário recente não demonstra cobertura de 2026. Confirmar intenção e parametrização da consulta na origem, sem presumir erro.
- Patrimônio/almoxarifado: 5 posições de 2025 (01–07/01/2026), 66 de 2026 (03/02–02/12/2026).
- Contratos: 12 posições de 2025 (01/01–13/06/2026), 59 de 2026 (20/06–02/12/2026).
- Os dois últimos relatórios preservam 000, 013 e 014 nos cabeçalhos de 2026. As datas são primeiras/últimas posições disponíveis, não datas da mudança de configuração.
- Não confundir referência indicada, ano de extração e movimentos financeiros; não concatenar exercícios nem imputar ano aos pontos não confirmados.

## Uso

`python audit_exercise_series.py --root .` em checkout completo, com índice e séries da mesma publicação. Saída agregada por exercício, datas de extração e avisos; não inclui valores financeiros, linhas ou identificadores de documentos. Código de saída 1 indica inconsistência estrutural; exercício anterior em relatório recorrente é diagnóstico, não erro. O script não lê snapshots anteriores ao horizonte (H1), não altera arquivos nem amplia a série.

Testes sintéticos incluem partição, exercício anterior, série vazia, evidência contraditória, ordem e caminho inválido. CI e execução em checkout completo ainda necessárias; a leitura independente das 22 séries já foi realizada. Não promover gráficos históricos até homologar agrupamento e lacunas.

## Continuidade

#98 e #99: sem check runs, check suites ou workflow runs na revisão consultada; não integrar. #100 audit e unit-tests aprovados; #101, #102 e #103 unit-tests aprovados. #102 depende de #98. Preservar main e todos os dados. Próximo passo: validar CI conjunta e parser do #98, confirmar #99 e executar auditorias H1/H4 completas; então segmentar gráficos por referência comprovada e preparar cenários 2027. A investigação da programação no Tesouro Gerencial requer confirmação da origem. Nenhuma remoção, deploy ou alteração de configuração autorizada por este diagnóstico.

## H6 — Checkpoint complementar de homologação (02/12/2026)

- Validação independente dos 22 JSONs de séries e do índice em 4bc1b984 via leitura direta pelo conector: 22 slugs únicos, caminhos canônicos, base de datas de extração, limites, ordenação, referências internamente coerentes e correspondência da última posição com o catálogo; zero inconsistências encontradas. Reconciliação 1.030 + 88 = 1.118. A validação reproduz os critérios do script em JavaScript no ambiente de consulta; não é execução do script Python sobre checkout completo nem verifica links simbólicos ou arquivos omitidos.
- Os cinco testes iniciais foram reexecutados sobre blobs idênticos. Acrescentados três cenários sintéticos de 2027 (fechamento 2026 recebido em janeiro, abertura 2027, ausência/ambiguidade; duas posições da mesma data com exercícios distintos; ano de extração incompatível com evidência). Oito testes locais aprovados em Python 3.13.5; blob do arquivo de testes 93e284e2909ec9507586d4cec4ae8befd9509182, script ad137c3beb0a119fb940ab753af909d58aaa664f. Não equivale a validar coleta ou dados reais de 2027.
- #102 (579f5b86) CI 46937180561 aprovada em Python, JavaScript, pip check, navegador desktop/mobile e validação estática. Compare com #98 confirma ancestralidade direta e alteração em apenas quatro arquivos de B2. Evidência indireta de integração A+B2, não CI exata do #98 nem diagnóstico parser conjunto. Registro em comentário #98 de ID 7355690025.
- Sem integração em main, publicação ou alteração de dados. Próxima etapa: CI exata #98/#99/#104, parser conjunto, auditorias em checkout completo, consolidação e validação operacional. A conexão direta Git continua falhando por DNS; não há ferramenta de dispatch manual disponível nesta conexão.
