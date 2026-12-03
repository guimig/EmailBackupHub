# F5/F6 — Projeção de partição do índice textual (sem implantação)

O índice textual integral atual tem 8.274.405 bytes. Antes de adicionar arquivos estáticos redundantes, medir uma alternativa de manifesto e um shard por relatório. F3/F4 (#117) já elimina a consulta integral quando a pesquisa é por metadados; este piloto trata exclusivamente o modo conteúdo.

`python audit_search_partition.py --root .`

A projeção lê apenas catálogo e índice textual, verifica schema, cobertura e identidade; se search_version=1, verifica também o hash da fonte. O legado é explicitamente limitado. Reconstrói em memória o índice com todos os campos e ordem originais, sem perder conteúdo ou modificar arquivos. Mede bytes UTF-8 minificados e gzip nível 6 determinístico, com manifesto em cache frio. Cenários: todos, um pequeno/mediano/grande, três menores/maiores, periodicidades e exercício indicado/não indicado. Não divulga valores, textos, slugs ou caminhos. Não mede latência, comportamento de HTTP, gzip do Pages, uso de memória no navegador ou ganhos de filtragem efetivos.

Manter o índice integral evita quebrar clientes existentes, mas implica custo adicional de armazenamento se ambos forem publicados. Comparar o custo de requisições e a distribuição de tamanho: consulta textual geral pode ser mais barata com o índice único; filtros restritos podem beneficiar da partição. Não publicar automaticamente os shards, modificar retenção ou excluir o índice integral. Qualquer geração permanente requer homologação da identidade, equivalência da busca (incluindo troca de filtros e resultados parciais), cache, concorrência, privacidade e decisão sobre duplicação. O piloto é descartável e somente leitura.
