# B3 — Identidade da caixa e confirmação IMAP

A coleta 46924856235 comprovou 36 mensagens processadas e 36 respostas positivas à confirmação. O código anterior abria outra sessão IMAP para confirmar somente o UID, sem comparar UIDVALIDITY. Um UID pertence à identidade persistente da caixa selecionada; a resposta OK a STORE não demonstra por si só a existência do UID solicitado.

O incremento compara UIDVALIDITY retornado por SELECT nas duas sessões; sem valor válido ou com identidade diferente, não envia STORE. Confirma somente quando FETCH (UID FLAGS) posterior a STORE comprova UID exato e flag Seen. A identidade transita em memória, não no catálogo, logs ou registros públicos. Falha não reverte dados já publicados e mantém contagem explícita de confirmações não comprovadas; se STORE ocorreu, a mensagem pode já estar lida mesmo quando a verificação falhar.

Não muda filtros UNSEEN, autenticação, agendamento, retenção, schema financeiro ou credenciais. B4 (fila independente da leitura) requer estratégia privada; mensagens lidas manualmente não são recuperadas por este incremento. O efeito de uma falha de verificação após STORE exige observação na coleta real. Testes de caixa trocada/ausente, resposta OK sem UID e Seen e falha parcial; depois CI e coleta real, com contagens agregadas. Reversão por revert do código, não dos dados.
