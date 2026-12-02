# E08b — Baseline de dependências Python reproduzível

A coleta real 46924856235 (36 mensagens, 36 confirmações, zero falhas) e a CI 46927011014 resolveram exatamente as mesmas nove distribuições no CPython 3.11.18. Antes, requirements.txt listava quatro nomes sem versão: uma execução futura poderia instalar versões não homologadas mesmo sem alteração no código.

A proposta fixa apenas as versões observadas nas duas execuções bem-sucedidas, no arquivo já consumido pelos workflows e sparse checkouts existentes. Mantém as quatro dependências diretas, inclusive o pacote de compatibilidade bs4, e cinco dependências transitivas. Não altera código Python, secrets, agendamentos, dados ou workflow de coleta. A suíte Unit Tests acrescenta pip check após instalação para detectar incompatibilidade declarada.

## Limites e manutenção
- A evidência é a resolução observada no runner Python 3.11, não uma certificação de segurança, compatibilidade universal, disponibilidade futura ou integridade criptográfica dos pacotes. Python patch, pip e actions ainda não estão fixados; sua revisão é separada.
- Antes de integrar, confirmar instalação limpa, pip check, testes completos, validação estática e diagnóstico de parser. Não contornar falha de instalação relaxando os limites silenciosamente.
- Revisar versões e avisos de segurança periodicamente em PR próprio. Atualizar o conjunto coerente, homologar e registrar as versões efetivas; não congelar versões indefinidamente.
- Reversão: revert do PR de dependências, sem modificar dados ou histórico financeiro; registrar a resolução efetiva na próxima execução. Não reexecutar um workflow antigo para verificar código novo.

Nenhum pacote foi atualizado em relação às versões efetivamente observadas. Não houve instalação independente local porque a rede do ambiente de trabalho não resolve github.com; a homologação da proposta depende do runner.
