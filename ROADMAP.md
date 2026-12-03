# Plano diretor — ConsultaTesouro / EmailBackupHub

Prioridades e dependências (02/12/2026). O estado observado, revisões e execuções estão em [STATUS.md](STATUS.md). A arquitetura permanece estática e o coletor usa o Tesouro Gerencial como fonte operacional.

| Eixo | Entrega | Critério de passagem |
|---|---|---|
| E01 | Coleta confiável e confirmação pós-publicação | Run real, contagens, falhas explícitas e data de fonte |
| E02 | Atualidade e saúde | Datas civis e estado de execução distinguíveis |
| E03 | Conciliação | Centavos, total geral, origem e cobertura compatível |
| E04 | Privacidade | Prevenção testada; legado tratado separadamente |
| E05 | Retenção | Manifesto, backup independente restaurável, revisão |
| E06 | Publicação operacional mínima | Piloto compatível, custódia e URLs decididas antes de deploy |
| E07 | Desempenho | Carga por aba e regressões em navegador |
| E08 | Modularização incremental e dependências | Interface estável, testes, pequenas alterações reversíveis |
| E09 | Análises gerenciais | Indicadores interpretáveis, sem inferência de ausentes ou mistura de exercícios |
| E10 | Integração com Observatório | Navegação, dimensões verificadas, conciliação explícita |
| E11 | Virada de exercício e histórico | Exercício indicado, recortes e períodos especiais preservados |
| E12 | Governança documental | Contratos, métricas, retenção, changelog, runbook e registro de continuidade |

Não promover pilotos ou rotinas destrutivas por mera aprovação técnica. Não alterar secrets nem usar credenciais no navegador. Próximos incrementos: E08 modularização isolada, E03/E09 qualidade de evidência e análise, E10 contrato e navegação; E04–E06 dependem de custódia autorizada.
