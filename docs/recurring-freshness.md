# B2 — Atualidade dos relatórios recorrentes

Referência: índice de `4bc1b98488e6dc4274808b4dc1a3d304ed09b2d6` (02/12/2026, 13:29:55 Brasília). A contagem antiga de 16/22 incluía 4 históricos sem prazo. Dos 18 recorrentes, 12 atualizados e 6 vencidos (66,7%).

- O catálogo distingue o universo recorrente, os históricos e a periodicidade não verificável. Dentro dos recorrentes, distingue atualizado, desatualizado e atualidade não verificável. Datas históricas inválidas são avisadas separadamente.
- Usa a periodicidade efetiva (definição e fallback do índice), com limites e data civil de Brasília já existentes. Periodicidade personalizada exige limite inteiro não negativo; a ausência de programação verificável não é sucesso. Não presume o recebimento de relatórios ausentes do índice nem explica a causa de atrasos.
- O filtro, a ordenação e a tabela tratam histórico com data válida como estado `historico`, sem prazo; data inválida é `indisponivel`. O CSV do catálogo mantém as colunas e passa a emitir `historico` nesse caso, em vez de `atualizado`. O JSON financeiro publicado conserva seu contrato, metadados e valores; a nova classificação é derivada somente no navegador.
- Os 4 cards existentes são mantidos; nenhuma carga ou requisição adicional, cálculo financeiro, parser, coleta, retenção ou mudança de hospedagem.

## Homologação

Testes de regressão adicionados a `tests/dashboard_stage1.test.cjs`. Foram executados seis testes locais sobre as funções extraídas do candidato (cenários sintéticos, distribuição reconstruída do índice, datas inválidas/futuras, segunda-feira, definição efetiva e catálogo vazio), todos aprovados. Não equivale à execução da suíte completa do repositório, cujo clone falhou por DNS; falta CI e smoke desktop/mobile do candidato exato.

Branch baseada no head do Programa A (#98), não em produção. Retarget para main após integração de A preservando o diff incremental; revalidar CI e compatibilidade de status do catálogo/CSV. Rollback de código por revert do PR, sem alterar dados coletados posteriormente.
