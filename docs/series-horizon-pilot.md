# H8 — Piloto de ampliação do horizonte histórico (sem implantação)

A auditoria H1 confirmou 1.102 posições selecionadas, 88 anteriores a 2026; nenhuma extração de 2024 nessa seleção. Não confundir data atribuída ao relatório com exercício contábil ou posição de fechamento. O piloto mede a projeção de inclusão dos snapshots já selecionados a partir de 2024-01-01; não cria dados ausentes.

`python series_horizon_pilot.py --root . --start 2024-01-01`

- Reutiliza o construtor de séries vigente e o mascaramento para as posições adicionais; lê os snapshots anteriores ao corte e preserva as posições publicadas e os demais campos compactos sem recalculá-los. Confere identidades do conjunto selecionado por data e prefixo do hash, contagens do plano, compatibilidade entre catálogo, séries e resumo. Não abre novamente os snapshots já publicados, não relê HTML e não certifica valores contábeis.
- Mede bytes de JSON antes e projetados usando a serialização da publicação, tanto nas 22 séries quanto no resumo inicial do painel; não mede rede, compressão, tempo de Pages ou uso efetivo de memória. Retorna apenas contagens, tamanhos e slugs publicados, nunca valores, linhas, hashes ou caminhos de fontes.
- Seis testes sintéticos, incluindo fechamento 2026 recebido em janeiro de 2027 (014), abertura 2027 (000), referência ambígua e não confirmada; o exercício não é inferido pelo ano da data. Nenhum gráfico é alterado.
- CI somente leitura, checkout esparso de snapshots 2024/2025 para o corte atual 2026, sem HTML, upload de artefatos de dados, credenciais IMAP, geração de arquivos, commits automáticos ou deploy. Se o corte publicado mudar para além de 2026, revisar explicitamente o checkout antes de executar. Ausência de snapshot requerido bloqueia a projeção.
- O resultado não autoriza mudar SERIES_START_DATE, retenção, visibilidade ou hospedagem. Decisão posterior depende do tamanho, cobertura, desempenho e navegação por exercício indicado; preservar categorias sem confirmação. Para reverter o incremento, reverter o PR de código, nunca os commits financeiros posteriores.

## Continuidade

Base de referência 733557c4 (merge #111). CI pós-merge 47104826279 aprovada; Pages 47104824274 em andamento na consulta. #112 com base reposicionada, árvore da base anterior idêntica à árvore de 733557c4, CI inicial 47101999870 aprovada. Aguardar conclusão de Pages e confirmar ausência de coleta concorrente antes de integrar #112. Coleta real com mensagens novas pós-B3/B5/B6 ainda não comprovada. Piloto H8 deve passar CI e projeção sobre dados reais antes de qualquer decisão de ampliar horizonte.

## H8b — Reavaliação após o núcleo do painel

A opção `--check-core` projeta o núcleo atual e o núcleo com horizonte ampliado usando o construtor real. Se o arquivo publicado existe, exige sua igualdade com a projeção atual. Confere preservação dos documentos atuais (todos os campos e posições; RAP pode receber posições antigas no início da série). Executa funções reais do dashboard em Node para comparar resultados monetários, fontes disponíveis, posição corrente, totais e GRU. Variações de diagnóstico RAP em métricas indisponíveis são contadas separadamente; não autorizam a mudança de regra nem são apresentadas como equivalência total. Relata bytes e meta de 500 KB, sem gerar ou publicar dados. A CI roda com o núcleo quando presente; a ausência é informada, não confundida com implantação. O horizonte continua inalterado até avaliação de cobertura, referência de exercício e desempenho. Não confundir data de extração com exercício.

## H8c/G2 — Diagnóstico corrente versus qualidade histórica de RAP

Investigação da revisão financeira 3628194c: nove extrações RAP omitidas em 2025; três (12/08, 01/09 e 01/10) têm 229 linhas cada, mas nenhum total estruturado nos snapshots. As duas métricas estão indisponíveis nesses snapshots; os seis restantes têm origem nos totais. Não se conclui que o HTML original não tenha total nem que os valores sejam zero. Na série 2026, três posições (03, 06 e 07/01) já trazem rap_pago indisponível, com rap_a_pagar indicado. A variação anterior de diagnóstico era causada pelo uso de evidência antiga em rapMetricIssue, que consultava todas as posições.

A função passa a considerar, para diagnosticar a posição corrente, apenas o documento e pontos com data e hash exatamente correspondentes. O alerta gerencial de RAP corrente consulta apenas métricas efetivamente indisponíveis; a qualidade de outras posições (inclusive revisões diferentes na mesma data) aparece em aviso próprio com contagens, sem atribuir exercício ou invalidar os totais atuais. Pontos sem identidade verificável são contados separadamente. Métricas zero auditáveis continuam válidas. Nenhuma alteração de parser, valores, fonte, horizonte, política de retenção ou histórico.

O piloto H8b agora exige equivalência estrita de valores **e diagnósticos correntes**; a qualidade histórica deve ser preservada e é apresentada como contagem anterior/projetada. A meta de tamanho não autoriza a mudança de horizonte. Não imputar totais a partir de linhas nem alterar a heurística RAP sem validação específica da fonte e da regra contábil. Reverter somente código se necessário.
