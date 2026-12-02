# E01b — Recuperação de concorrência de publicação

O run 46906051541 reconstruiu e validou os dados mas falhou em push non-fast-forward (main avançou durante a execução). A publicação de relatórios não deve rebasear resultados gerados a partir de uma versão anterior nem usar force push.

- Checkout da main no início do job, mesmo após fila de concorrência. Jobs de escrita somente na main; coleta e rebuild continuam no grupo financial-data-main.
- Verificação da revisão remota imediatamente antes do commit, inclusive no-op antes de marcar e-mails. Push normal, sem force; falha é classificada como corrida apenas se revisão remota avançou. Resposta perdida de push com HEAD confirmado na main é tratada como sucesso.
- Código de saída 75 exclusivo de corrida de main. financial_runner repete no máximo uma vez, com fetch e reset somente em workspace descartável GitHub Actions, limpa apenas dados não rastreados no runner e executa testes e toda a geração novamente. Sem reuso de arquivos gerados na revisão obsoleta, sem alteração de histórico remoto. Outros erros falham.
- IMAP só confirma mensagens depois de publicação bem-sucedida ou no-op com main verificada. Se não houver sucesso após duas tentativas, mensagens não confirmadas seguem disponíveis para novo run.
- Não altera credenciais, não cria novo gatilho da coleta, não modifica dados contábeis. Testes simulam corrida, erro genuíno, resposta ambígua, no-op e isolamento do runner.

Homologação: CI na PR, depois execução real de rebuild. A próxima coleta depende do agendamento/dispatch existente. Reverter os commits de código se houver regressão; não forçar push nem reexecutar workflows obsoletos.
