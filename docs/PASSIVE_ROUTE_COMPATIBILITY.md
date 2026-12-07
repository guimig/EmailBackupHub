# E06t — Compatibilidade histórica efetiva de rotas

Base: E06s, PR #139, 842c12d. Empilhada enquanto os três perfis são homologados. A auditoria anterior de migração projetava a interseção de caminhos selecionados; esta etapa mede a árvore passiva montada, antes de descartá-la, contra git ls-files (incluindo arquivos não materializados pelo sparse checkout) e o catálogo legado da mesma revisão.

Para cada perfil, distingue links legados não rastreados, caminhos rastreados ausentes, intersticiais presentes, visualizações derivadas com hash verificado, versões JSON individuais e páginas-raiz estáticas de acesso. Confere os conjuntos efetivos, hashes e intersticiais, identidades de relatórios atuais, rotas JSON/série e retirada explícita da API completa de snapshots. A cobertura de snapshots rastreados tem denominador próprio, distinto do plano de retenção. A presença de um intersticial não comprova HTML original, download equivalente, uso por clientes ou disponibilidade HTTP real. Nenhum HTML importado é executado; somente contagens são emitidas.

A execução opt-in usa --audit-routes junto com --include-weekly no workflow Assess Disposable Passive Package. Testes sintéticos abrangem link obsoleto, caminho ausente, hash adulterado e alegação indevida da API. Sem mudança de retenção, configuração de Pages, publicação, custódia ou exclusão.

Gates: Unit Tests e Assess Disposable Passive Package na revisão exata; reconciliar após E06s. Próxima etapa E06u: estabelecer manifesto e prova de restauração de originais em destino de custódia autorizado, sem copiar conteúdo real para um novo destino nem afirmar que o Git atual é custódia independente. Reversão por revert do commit E06t. Checkpoint: implementação em branch empilhada, métricas reais dependem do workflow.
