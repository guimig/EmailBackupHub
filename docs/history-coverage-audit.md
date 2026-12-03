# H1 — Cobertura histórica selecionada e diagnóstico de 2025

A ferramenta de leitura local `audit_history_coverage.py` cruza índice, manifesto de retenção e cache. Valida os vínculos de todos os registros selecionados; abre apenas os snapshots com data de extração anterior ao limite escolhido. Reutiliza `exercise_context.exercise_reference`; emite contagens por ano/mês/relatório, evidência de exercício, tamanho bruto dos snapshots lidos e códigos de erro, sem imprimir células, títulos originais, caminhos de fontes ou identificadores. Rejeita caminhos não canônicos e links simbólicos; a verificação de prefixo de hash é de identidade do snapshot, não de integridade criptográfica de todo o arquivo. Não comprova existência de todos os snapshots posteriores ao limite nem de um backup independente.

Executar em checkout local completo e autorizado:
```sh
python audit_history_coverage.py --root . --before 2026-01-01
python -m unittest discover -s tests -p test_audit_history_coverage.py
```

Saída 0: verificações estruturais do escopo aprovado; 1: divergências; 2: entrada inválida. A falta de evidência de exercício é um diagnóstico, não uma falha estrutural. O limite é data de extração, não ano contábil. Nenhum arquivo é escrito, copiado para outro destino, excluído ou publicado.

## Resultado da auditoria independente em 02/12/2026

Revisão financeira fixada `4bc1b98488e6dc4274808b4dc1a3d304ed09b2d6`, índice e plano gerados às 13:29:55 Brasília. 1.118 fontes e snapshots únicos selecionados, sem divergência de slug/data no cache; 1.882 entradas de cache, 764 não selecionadas (todas de 2026). Todos os caminhos de snapshot selecionados passam pelo padrão do PR #101.

- 1.030 extrações selecionadas de 2026, 88 de 2025 (12/08 a 31/12, 11 tipos); nenhuma extração de 2024 na seleção. 8/8/8/9/55 registros de agosto a dezembro de 2025.
- Leitura individual dos 88 JSONs via conector: todos encontrados, datas e prefixos de hash coincidentes; 24.787.165 bytes UTF-8 brutos (24,79 MB). Isso não é a estimativa incremental de séries compactas nem o custo de Pages, pois os snapshots já existem.
- Os 88 snapshots legados não trazem `exercise_reference`. A reconstrução independente pelas regras de títulos/cabeçalhos (equivalente à regra atual para os campos lidos) identificou 23 com 2025 indicado: saldo a liquidar mês a mês (9), patrimônio/almoxarifado (5), saldos de contratos (9). 65 sem indicação, nenhum ambíguo. 14 com cabeçalhos de períodos especiais 000/013/014. Nenhuma inferência pelo ano de extração ou da NE.
- As quatro séries rotuladas 2024/2025 no catálogo são extrações de 2026, não cobertura retrospectiva de extrações naqueles exercícios. A ampliação de horizonte não cria dados que não existem; ainda exige piloto temporário com `build_series`, verificação de payload compacto, métricas e transição, sem misturar exercícios.

Quatro testes unitários sintéticos do novo script aprovados localmente com o mesmo blob de `exercise_context.py` da revisão. A execução do script sobre checkout completo permanece pendente (DNS de GitHub indisponível no ambiente local). A auditoria real acima foi independente, por leitura do conector, não uma execução do novo script no acervo. Não modificar o horizonte ou a retenção automaticamente.

## Execução integral automatizada — 03/12/2026
A opção `--all-selected` abre todos os snapshots selecionados, sem limite temporal e sem alterar o horizonte das séries. O campo `historical` mantém o nome por compatibilidade e representa o subconjunto auditado (todos os selecionados nesse modo); `scope=all_selected` e `before_extraction_date=null` distinguem a execução. A CI History and Coverage Audit faz checkout esparso somente dos módulos e JSONs necessários, sem HTML, credenciais IMAP ou upload de artefatos; executa também o diagnóstico anterior a 2026 e a auditoria H4/H5. A aprovação não equivale a backup, validação contábil ou auditoria criptográfica. O workflow não dispara coleta, rebuild, publicação ou descarte.
