# E09/E10 — Evidência gerencial e compatibilidade entre fontes

## E09 — Alertas gerenciais

Os gráficos indicativos continuam disponíveis quando a regra anterior permite e mantêm aviso de posição provisória. Alertas de limiar que comparam dois relatórios passam a exigir data de extração válida e coincidente, exercício indicado e metadados coerentes em ambas as fontes; sem isso, apresentam um único aviso informativo. A checagem não certifica igualdade de escopo, valor ou competência. A regra de RAP e as comparações dentro do mesmo relatório permanecem.

## E10 — Diagnóstico de compatibilidade (somente leitura)

Consulta em revisões fixadas, 02/12/2026:
- ConsultaTesouro: 19491563fedb02a76c699cbd4753f15f64c06ca7. Esquema 1.6, 22 relatórios, posição recente 28/11. O relatório de despesa apresenta 343 chaves NE com formato UG (6), gestão (5), exercício do documento (4), tipo NE e sequencial; seu exercício de relatório permanece unconfirmed. Não confundir exercício da NE com competência do relatório.
- Observatório: 847677fc288970210af40aba71e5a699e3d588a9. data/manifest.json: schema_version 1, unit 158459, meses 2024-01 a 2026-12. Manifesto não comprova cobertura. Novembro: 668 documentos (62 fase 1, 267 fase 2, 339 fase 3), 608 relações, 25 dias completos e 5 incompletos em cada fase; identificadores de documento em formato composto compatível em estrutura. Dezembro: nenhum documento, cobertura 01/12 não confirmada e 02/12 dia em aberto; zero registros não significa zero despesa. Status CGU 405/unknown, 02/12 15:03:54Z.
- O próprio plano do Observatório (docs/INTEGRIDADE-CATALOGOS.md) mantém integração Tesouro/STA suspensa. Não modificar aquele projeto, não iniciar sincronização, não cruzar valores e não publicar novo acervo.

| Dimensão | ConsultaTesouro | Observatório | Avaliação |
|---|---|---|---|
| Unidade | NE CCor composto em relatórios específicos; nem todo relatório tem unidade explícita | manifest.unit=158459 | verificar gestão e recorte por relatório |
| Documento | NE CCor em 343 linhas do relatório de despesa, com ND/ND detalhada | documents.id composto, tipo e fase, relações from/to | formato estruturalmente compatível; identidade/cobertura não homologadas |
| Data | data de extração; períodos nos cabeçalhos quando presentes | documents.date e coverage.date por fase | não equivalentes sem regra de fechamento |
| Exercício | exercise_reference; campo legado pode ser inferido | ano do ID documental e mês observado | não presumir exercício contábil |
| Valor | métricas/totais acumulados ou saldos do relatório | cents por documento, valueSource, observações e relações | não somar documentos/observações como saldo |
| ND | Natureza Despesa e Natureza Despesa Detalhada | documents.nature quando disponível | validar domínio e nível antes de vincular |
| Cobertura | qualidade, data e chaves presentes | complete/count/invalid por dia/fase | lacunas devem permanecer explícitas |

Decisão técnica: preservar as aplicações independentes. Próximo incremento, condicionado à retomada autorizada da integração e confirmação da cobertura: contrato de chave documental em memória, validação dos recortes e conciliação somente de medidas equivalentes. Não transportar favorecidos, CPF/SIAPE, UID, nem resultados reais de cruzamento sem revisão. Este diagnóstico não valida os valores ou todas as chaves e não cria ligação entre bases.
