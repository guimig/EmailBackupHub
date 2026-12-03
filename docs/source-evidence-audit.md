# H2/B7 — Evidência documental da data e do título

O gerador procura a expressão literal "Relatório gerado em:" seguida de data no HTML bruto; quando não a encontra, usa data do nome do arquivo ou mtime. Também substitui o título extraído pelo título configurado antes de calcular a referência de exercício. Consequentemente, é necessário distinguir evidência no HTML original, definição de relatório e cabeçalhos já normalizados. A informação de exercício indicado não é certificação de período contábil.

## Diagnóstico somente leitura

`python audit_source_evidence.py --root .`

- Confere o hash da fonte atual (bytes originais ou normalização de fim de linha) e a identidade do resumo da mesma publicação; divergências estruturais impedem aprovação.
- Conta candidatos de data no texto bruto pela expressão do parser e no texto visível de um prefixo de 256 KiB, incluindo entidades e marcas intercaladas. A ausência no prefixo não comprova ausência no documento completo. Um candidato igual à data publicada não comprova geração, fechamento ou competência.
- Extrai o título da primeira célula com colspan=1 ou elemento title do prefixo, sem fallback pelo nome do arquivo. Compara somente anos encontrados e a referência reconstruída com colunas já publicadas, que não são uma nova leitura integral dos cabeçalhos da fonte. Divergência é diagnóstico, não regra de correção. Não inferir exercício de RAP pelo ano de inscrição.
- Emite contagens, estados, anos e slugs cadastrados; não emite valores, texto original, hashes, caminhos, identificadores ou HTML. Cinco testes sintéticos, incluindo 014/2026 recebido em 2027, título configurado, data com marcas e fonte alterada.
- Workflow read-only, checkout dos 22 HTMLs atuais indexados (não toda a pasta emails), sem credenciais IMAP, upload de arquivos, alteração do parser, geração, configuração ou publicação. Não promove automaticamente novas regras.

Base financeira 733557c4, índice de 03/12 às 02h55: 22/22 com date_from_filename, 14 sem exercício confirmado. A checagem preliminar de quatro fontes pequenas não encontrou o rótulo literal ou visível no prefixo; a auditoria real dos 22 é necessária. Programação e parâmetros da consulta no Tesouro Gerencial permanecem pendentes de verificação na origem. Não alterar datas/exercícios a partir deste diagnóstico sem homologação específica.
