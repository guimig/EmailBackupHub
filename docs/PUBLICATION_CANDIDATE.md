# E06b — Piloto descartável de publicação operacional

A medição independente da revisão 7ed5653604488b900c2aea9e3257e71d6deaf376, por árvores Git e referências do catálogo, encontrou:
- Perfil operacional: 110 arquivos, 286.296.085 bytes, 22 relatórios, nenhuma referência operacional ausente.
- Preservação do catálogo histórico: 3.772 arquivos, 5.343.800.967 bytes; 3.662 destinos históricos ficariam fora do perfil operacional.
- Catálogo + snapshots: 216.599 arquivos, 7.443.044.613 bytes (usando os 212.827 snapshots do E05). Não equivale ao artefato comprimido do Pages.
- A implantação legada de 02/12/2026 (46906288877) falhou por timeout após build e upload de 218.776.367 bytes comprimidos.

O piloto gera **somente em diretório temporário descartável** uma versão operacional, sem incluir o acervo histórico individual, mapas de UIDs, cache, logs, código Python ou arquivos experimentais. Preserva caminhos dos relatórios atuais, HTMLs da raiz, JSONs e séries; catálogo alternativo deixa explícito que versões históricas individuais não estão incluídas; o índice não anuncia API de snapshots. O catálogo original permanece intacto.

- Valida correspondência de índice, resumo, busca, relatórios e hash original da fonte.
- Aplica mascaramento conhecido a HTML/JSON, mantém métricas, valores numéricos, contagens, cabeçalhos e hash original para vincular versões; registra também hash do HTML mascarado. Não afirma identidade byte a byte com a fonte.
- Varre o piloto com auditoria de identificadores reconhecíveis e verifica orçamento de tamanho. Falha se houver identificador conhecido residual ou origem inconsistente.
- A CI materializa apenas os HTMLs atuais apontados no índice. Não faz deploy, não publica artefato de dados, não altera o Pages, não exclui histórico. Artefato contém exclusivamente contagens e estados.
- O piloto não é aprovação de privacidade, segurança de HTML externo, compatibilidade histórica ou alteração de fonte de Pages. O acervo e o histórico Git continuam públicos. Remediação em ambiente autorizado e decisão sobre preservação/URLs históricas são requisitos independentes. Próximos passos: verificar piloto real e teste de navegação/CSV com fontes mascaradas; planejar armazenamento restrito e migração de Pages somente com autorização explícita.


## E06c — Navegação e exportação com a base real
O primeiro piloto (46920467835) aprovou 22 relatórios, 111 arquivos, 273.120.926 bytes e zero ocorrências reconhecidas, com seis HTMLs mascarados. A homologação sintética de interface não comprovava a navegação com essa base.
A nova etapa serve o candidato temporário somente em loopback, usa Chromium em desktop e celular, confirma a lista de 22 tipos, quatro KPIs, gráficos detalhados sob demanda, busca/limpeza, visualizador, paginação e exportação CSV de relatório operacional. O CSV é capturado em memória; não se faz download nem upload de conteúdo. Não abre os HTMLs externos de origem em um navegador. O único artefato é o relatório de contagens, verificações e estados, nunca DOM, valores, screenshots ou dados. Falha de navegador impede aprovação técnica; aprovação continua sem equivaler à autorização de implantação. 

## E06d — Compatibilidade do piloto com núcleo e pesquisa sob demanda

A falha de sincronização do Pages 47124845189 ocorreu após build e upload de 222.714.034 bytes; outro artefato semelhante (222.721.182 bytes, 47106653325) havia sido publicado com sucesso. Isso justifica testar novamente o perfil operacional, mas não demonstra causalidade pelo tamanho. O piloto verifica o núcleo de origem quando presente, exige igualdade com a projeção do resumo, reconstrói o núcleo sobre os JSONs mascarados e verifica igualdade com o núcleo mascarado. Legado sem núcleo conserva fallback ao resumo integral. O índice textual deve ter cobertura sem duplicidades e versões coerentes, com hash de fonte exato quando versionado; legado não ganha comprovação fictícia. O teste em navegador exige busca por metadados sem baixar o índice textual, carga explícita e cache de conteúdo, uso do núcleo ou fallback previsto. Nenhuma alteração de política de URLs, retenção, fonte de Pages, hospedagem, visibilidade ou acervo; CI sobre dados reais e aprovação de custódia continuam necessárias.

## E06e — Medição do pacote descartável e diagnóstico de publicação

Em 03/12/2026, Pages 47124845189 falhou duas vezes na etapa de deploy do mesmo SHA 3628194c, após build/upload válidos; tentativa 1 em syncing_files até timeout e tentativa 2 com estado vazio até timeout, ambas canceladas pelo action após 600 s. Não repetir em loop nem atribuir a falha ao parser. O último Pages bem-sucedido localizado é 47106653325 (4824dbc6); não foi possível confirmar o site por HTTP nesta sessão. A documentação oficial (https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits) limita o site publicado a 1 GB e o deploy a dez minutos. A árvore Git fixada de 3628194c contém 3.742 arquivos em emails/ totalizando 5.271.410.685 bytes (árvore não truncada); esse volume não é a medição do site publicado nem do artefato comprimido. A homepage do GitHub Status consultada indicava Pages operacional, sem comprovação da causa individual.

O piloto agora pode medir um tar/gzip simulado do site temporário (nível 6, cabeçalhos normalizados, sem gravar ou transmitir bytes do pacote), com contagens e tamanhos agregados por categoria. Os bytes brutos, tar e gzip são reportados separadamente; não equivalem ao ZIP/tar do deploy oficial nem estimam latência. A medição roda somente após passar o gate técnico de privacidade/tamanho, verifica correspondência das contagens com o piloto e não altera a fonte ou cria pacote de dados. O perfil continua não implantável sem decisão explícita sobre custódia, backup restaurável, URLs históricas e configuração de hospedagem. Não aumentar timeout como solução para o limite do serviço nem excluir o acervo para recuperar deploy.

## E09b — Diagnóstico HTTP da main antes da integração

Enquanto o Pages anterior não se estabiliza, o workflow Live Publication Check também observa, em PRs internos que alteram o verificador ou seu workflow, os sete endpoints públicos fixos contra um checkout separado da main. Registra o SHA efetivamente observado, não compara a publicação com a branch de desenvolvimento. Apenas leituras, sem credenciais persistidas, sem corpo, hashes ou artefato de dados nos logs. Divergência/indisponibilidade gera aviso explícito e não reprova a CI de código; sucesso do workflow isoladamente não certifica publicação. O gate operacional permanece independente: comparar resultados individuais e confirmar deploy, depois revalidar revisão corrente e coleta. O workflow manual na main continua estrito. Não houve alteração na hospedagem, retenção, dados ou URLs.
