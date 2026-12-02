# Runbook — operação e recuperação

1. Consultar Actions: Process Emails and Update Repository, Unit Tests e Pages. Verificar revisão, evento, conclusão e etapa; não reexecutar commit antigo para testar correção nova.
2. Na coleta real, confirmar contagens de mensagens encontradas/processadas/ignoradas/falhas e acknowledgement (requested/confirmed/failed) do resultado agregado. O log versionado é anterior ao ack. Um run bem-sucedido com zero mensagens não prova atualidade dos relatórios.
3. Conferir data_iso e hashes do índice/relatórios; generated_at não comprova atualização da fonte. Executar auditoria somente leitura em checkout autorizado: python financial_audit.py. Divergência exige análise do recorte.
4. Se houver falha de publicação concorrente, o financial_runner.py regenera uma vez sobre a main atual; não usar force/rebase de dados. Mensagens só são confirmadas após push ou no-op verificado.
5. Falha parcial/identificador reconhecido: não marcar mensagens não confirmadas, não copiar corpo/assunto/UID para issue ou logs; revisão da caixa em ambiente autorizado. Não inserir credenciais em código.
6. Antes de alterar código, criar branch e PR com testes, conservar caminhos e esquema. Com coleta ativa, evitar avanço desnecessário da main. Após integração, confirmar CI e Pages; rollback por revert do PR de código, nunca reset/force da main ou reversão de commits financeiros posteriores.
7. Não executar main.py apenas para teste. Usar python -m unittest discover -s tests, testes JS da CI, validate_baseline.py, validate_data.py. Para retenção e migração, consultar RETENTION.md.
8. Atualizar STATUS.md com revisão, evidências, bloqueios e próximo passo. Não publicar conteúdo financeiro novo como artefato de diagnóstico.
