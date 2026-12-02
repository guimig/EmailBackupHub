# Integração — ConsultaTesouro e Observatório de Despesas

Este documento estabelece o contrato inicial, não implementa sincronização. ConsultaTesouro (guimig/EmailBackupHub) conserva os relatórios do Tesouro Gerencial e suas séries; Observatório de Despesas (guimig/observatorio-despesas) tem coleta e modelagem próprias. Não substituir automaticamente uma fonte pela outra.

Nível 1 — navegação: links explícitos, identificação de fontes, atualização e finalidade. Não incorporar dados financeiros em URL.
Nível 2 — dimensões: documentar UG, exercício, período, natureza, documento e recorte da fonte; verificar cobertura e semântica em ambos os sistemas antes de criar correspondência. Identificadores preservados como texto; não transferir CPF/SIAPE/UID.
Nível 3 — conciliação: comparar apenas medidas equivalentes, em centavos, com data de referência, cobertura, critérios de reforço/anulação e provenance de ambas as fontes. Relatar diferenças e indisponibilidade; não unir por fornecedor/rótulo sem evidência de chave. O Tesouro pode conter saldos/fechamentos, enquanto outra fonte pode publicar eventos; não presumir equivalência.

Próxima etapa: examinar contrato real e endpoints do Observatório em revisão fixa, avaliar cobertura UG 158459/UO 26422, produzir matriz de compatibilidade e teste somente leitura; manter pipeline, dados e publicação independentes. Não acrescentar backend, cópia em massa, segredo no cliente ou dependência indisponível.
