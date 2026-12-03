# C4 — Diagnóstico inicial de ausências no catálogo

`audit_catalog_coverage.py` cruza as definições versionadas em Python com o índice publicado e, se fornecido, com um índice anterior explícito. A ausência de uma definição é um aviso, classificado conforme periodicidade explicitamente cadastrada; não presume obrigatoriedade, atraso de fonte, valor zero ou exclusão indevida. Relatórios não cadastrados continuam aceitos e são contados, sem imprimir slugs não previstos. Um índice anterior permite identificar desaparecimento de relatórios conhecidos e contar os demais desaparecidos sem emitir seus nomes. Baseline ausente fica null, não prova inexistência de desaparecimentos. Entradas inválidas ou duplicadas falham com código 2; avisos não bloqueiam a execução. Esta etapa é read-only e não altera geração, validação estrita, catálogo, periodicidades ou dados.

```sh
python audit_catalog_coverage.py
python audit_catalog_coverage.py --previous-index /caminho/indice-anterior.json
```

Na revisão a01ea54c (03/12/2026), verificação independente por leitura do conector: 22 definições, 22 relatórios publicados, todos os slugs coincidentes; 6 relatórios desatualizados (quatro diários, dois mensais) não equivalem a relatórios ausentes. Índice com 1.102 posições históricas. A CI dedicada executará o script real e H1/H4/H5. Próximo incremento: capturar o índice antes de cada geração e emitir aviso comparativo após geração validada, sem promover uma política de bloqueio até decidir sobre retiradas autorizadas e alterações de escopo. Nenhuma regra financeira nova.
