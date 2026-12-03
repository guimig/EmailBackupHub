# H8d — Reprocessamento diagnóstico de RAP (somente leitura)

Base 3628194c: 77 snapshots RAP selecionados, nove de 2025. Três de 2025 não têm totais estruturados; três de 2026 têm lacuna de RAP pago. H8c separa diagnóstico atual e histórico.

`python audit_rap_history_sources.py --root .`

O auditor confere a cobertura da série em relação ao plano/cache e a identidade dos snapshots RAP, identifica posições incompletas pelo extrator vigente e verifica os hashes dos respectivos HTMLs. Reaplica o parser de produção sem gravar arquivos; compara contagens, estados de disponibilidade e alterações de valores existentes (somente contagens). Também identifica linhas com rótulos reconhecidos de total no grid selecionado pelo parser. A falta de rótulo reconhecido não prova ausência de total em outra tabela ou em formato diferente. Não somar linhas para imputar totais, nem aprovar alteração contábil. O workflow materializa apenas as fontes incompletas selecionadas; não registra conteúdo, valores, hashes ou caminhos no resultado, não acessa IMAP, não publica nem modifica dados. Ausência de fonte/identidade bloqueia a auditoria. Um resultado com métricas ainda indisponíveis é um diagnóstico válido, não validação financeira. A eventual recuperação exige regra e fonte homologadas, não alteração automática da retenção ou do horizonte.

## Evidência da primeira execução real (47126805481)

77 posições selecionadas, seis incompletas e seis HTMLs com hash verificado. Em 12/08, 01/09 e 01/10/2025, o grid selecionado não contém rótulos de total reconhecidos pelo classificador, 229 linhas e zero totais antes/depois. Em 03, 06 e 07/01/2026, 81 linhas e 51 totais antes/depois; RAP pago continua indisponível. Nenhuma métrica nova, nenhuma perda e nenhuma alteração de valor disponível no replay. Para distinguir falta de candidato elegível e rejeição de valor baixo, o auditor passa a contar os candidatos pelo próprio extrator, sem revelar valores. Não relaxar a heurística nem imputar soma de linhas.
