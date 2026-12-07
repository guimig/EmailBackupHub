# E06u — Protocolo de custódia e verificação de restauração

A integridade do pacote de publicação não comprova a guarda dos originais. Este verificador offline não transfere, copia ou exclui arquivos; não acessa IMAP, rede, armazenamento remoto ou Pages. Os testes de CI usam somente um repositório Git sintético e árvore restaurada sintética. PR independente das E06s/E06t: integrações podem avançar separadamente.

## Escopo e âncora

Uma revisão Git explícita, checkout integral e limpo. Inventário de TODOS os arquivos rastreados sob emails/ e data/ e dos HTMLs na raiz dessa revisão, inclusive versões fora do plano de retenção e metadados necessários à interpretação. Não cobre histórico completo do Git, mensagens IMAP, anexos não armazenados, objetos externos, código/assets ou arquivos não rastreados. Preservar separadamente o código/revisão e as fontes autorizadas; os limites precisam ser aceitos formalmente antes de qualquer promoção. O verificador rejeita checkout esparso/incompleto, arquivos a mais no escopo, alterações de bytes (inclusive conversão de fim de linha), links simbólicos e caminhos inseguros. Verifica o identificador do blob Git e SHA-256 integral dos bytes, sem interpretar o conteúdo.

**Distinção E06u2:** este é um controle documental de escopo limitado. Para verificar a restauração de todos os arquivos rastreados da revisão, inclusive código e assets, sem depender da disponibilidade do checkout original, usar o manifesto integral e o modo verify-standalone de [ARCHIVE_PRESERVATION.md](ARCHIVE_PRESERVATION.md). Os manifestos são distintos. Nenhum dos dois verifica o histórico Git completo nem prova custódia independente por si só.

## Procedimento operacional futuro (NÃO executado com dados reais)

1. Definir responsável, base autorizada, destino privado e independente da publicação, permissões mínimas, criptografia, prazo de guarda, cópias, monitoramento e procedimento de restauração. Não usar novo repositório público, artefato de Actions ou pasta sincronizada sem autorização.
2. Fixar o SHA completo da revisão de origem. Usar checkout integral em ambiente aprovado, sem filtros que alterem bytes. Gerar manifesto fora do checkout, em área privada (o manifesto contém nomes, tamanhos e hashes; não publicar, anexar ao repositório ou enviar ao chat).
3. Executar: python custody_restore_verifier.py manifest --root /checkout --manifest /area-privada/manifest.json --expected-revision SHA_COMPLETO
4. Registrar o SHA-256 do manifesto e SHA da revisão em registro independente, controlado pelo responsável. O arquivo manifesto não deve ser a única fonte de sua própria âncora.
5. Somente após autorização, obter backup no destino de custódia e restaurar em árvore separada sob controle de acesso. Este script NÃO faz a cópia nem a restauração.
6. Executar: python custody_restore_verifier.py verify --root /restauracao --manifest /area-privada/manifest.json --expected-revision SHA_COMPLETO --expected-manifest-sha256 HASH_REGISTRADO
7. Guardar resultado agregado, data, revisão, digest do manifesto, destino aprovado, evidência do procedimento e responsável. Repetir para revisão de corte atualizada antes de qualquer promoção; não confundir teste sintético com restauração real.

O retorno ok demonstra igualdade exata dos bytes e conjunto de caminhos com o manifesto ancorado, não comprova por si só independência do meio, autorização, recuperabilidade futura, completude externa ou semântica financeira. independent_custody_verified e deployment_authorized permanecem false. Um arquivo ausente, adicional, alterado ou manifesto não ancorado impede verificação. A criação do manifesto não sobrescreve arquivo existente; solicita modo 0600 em sistemas POSIX; ACL/criptografia são responsabilidade do ambiente.

Checkpoint E06u: ferramenta e testes preparados, sem custódia real demonstrada. Gate Unit Tests na revisão exata. Bloqueio para operação real: destino e responsável autorizados, cópia/restauração e evidência independente. Reversão: revert do commit (três arquivos de código, testes e documentação; não altera dados). E06v só pode consolidar um gate de promoção negativo até existir evidência suficiente.
