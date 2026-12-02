# E06 — Separação da publicação operacional e do acervo

## Evidência e objetivo

Inventário E05 de 02/12/2026, run 46905214066: 216.761 arquivos regulares, 7.445.913.143 bytes na árvore rastreada, sem o histórico Git. Fontes HTML: 3.706 arquivos, 5.161.176.383 bytes. Snapshots: 212.827 arquivos, 2.099.243.646 bytes. A soma destes dois conjuntos supera 97% do volume. Não é a medida do artefato Pages publicado.

A publicação precisa ter orçamento próprio e não deve depender da transferência de todo o arquivo histórico. Este incremento é exclusivamente diagnóstico.

## Três perfis comparáveis

1. Operacional: quatro páginas de entrada, assets, HTMLs de resumo da raiz, quatro JSONs de uso operacional e referências exatas dos relatórios atuais no índice (HTML de origem, relatório e série).
2. Compatibilidade do catálogo: perfil operacional acrescido dos destinos locais efetivamente referenciados nas páginas de entrada, inclusive o catálogo histórico.
3. Compatibilidade de snapshots: perfil anterior acrescido dos snapshots JSON; o índice anuncia API histórica, embora o painel use séries consolidadas.

O script estima quantidade e bytes dos perfis usando tamanhos dos arquivos rastreados no checkout completo, sem copiar fontes. Conta referências faltantes e vínculos que seriam perdidos; não imprime conteúdo financeiro, CPFs, UIDs ou nomes dos arquivos de origem. O orçamento de 1 GB é uma meta conservadora de projeto, não uma certificação das quotas vigentes nem prova de que um artefato pode ser publicado. Nenhum perfil é autorizado para deployment.

## Condições para a futura migração

- Concluir E04 e preservar as fontes oficiais em ambiente autorizado; uma publicação menor não torna privado um repositório público.
- Decidir explicitamente a compatibilidade das URLs históricas e do contrato de snapshots. Não substituir documentos históricos por dados atuais nem criar links quebrados.
- Homologar links, rotas, carregamento JSON, relatórios atuais, séries, CSV, renderização móvel e privacidade num ambiente isolado; verificar tamanho real do artefato e rollback.
- Só depois introduzir workflow de Pages com artefato explícito e sem credenciais no front-end. Não alterar configuração Pages nem apagar arquivo nesta fase.

Execução: `python publication_plan.py --output publication-plan.json` a partir do checkout da revisão. A revisão CI usa checkout completo e `git ls-files -z` + `stat`, sem consultar o tamanho de blobs ausentes em clone parcial. Não possui escrita.

## Continuidade
PR E06 prepara somente o diagnóstico; após medir os perfis e resolver E04/E01, projetar catálogo de consulta histórica que explicite disponibilidade das fontes e política de URLs. E07 avaliar carga inicial, busca e paginação sem comprometer os totais.

### Correção de homologação
A primeira avaliação (46906690143) permaneceu sem conclusão na etapa de estimativa após os testes específicos. A inspeção identificou o uso de `git ls-tree -rlz` em checkout esparso/possivelmente blobless, que pode demandar objetos ausentes. A nova versão usa o inventário local comprovado pelo E05, rejeita checkout incompleto e tem limite de execução explícito. Não se presume que a causa de todo atraso tenha sido demonstrada por log.
