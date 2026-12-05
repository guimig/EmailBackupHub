# E05c — Verificação independente de restauração (ambiente privado)

O procedimento anterior (archive_manifest.py) verifica bytes rastreados e exige a existência do checkout de origem ao comparar destino. A nova ferramenta complementa esse controle: confere o checkout restaurado, o manifesto privado e um bundle Git integral, mesmo se a origem não estiver mais disponível. Os testes usam exclusivamente histórico sintético; **não houve backup ou restauração real do acervo EmailBackupHub**.

## Preparação autorizada (não executar em Actions públicos)

- Custodiante e destino privado independente aprovados, capacidade para bundle e checkout, acesso, criptografia e retenção definidos. Usar ambiente confiável, sem variáveis GIT_* de override, repositório completo/standalone, sem alternates, clone parcial, grafts ou replace refs. Não executar coleta nesse checkout. Fixar a revisão e referências que devem ser preservadas. Coordenar pausa de alterações na cópia de origem; não criar artefatos no repositório.
- Gerar manifesto conforme ARCHIVE_PRESERVATION.md e registrar privadamente revisão, SHA-256 do manifesto e quantidade de bytes/arquivos.
- Executar `python archive_restore_check.py record-refs --source /checkout/privado` e registrar de forma independente revisão, número de refs e SHA-256 do mapa canônico de nomes/objetos. Repetir após a criação do bundle e conferir que os dois registros coincidem.
- Criar bundle integral no destino privado com `git -C /checkout/privado bundle create /backup/arquivo.bundle --all HEAD`. Registrar SHA-256 do bundle em registro protegido e independente dos arquivos de backup. Não usar bundle incremental; conferir refs e HEAD. O escopo é refs Git e seus objetos alcançáveis, não toda possível informação local ou remota.
- Em **novo diretório vazio** independente, sem repositório anterior, sem remotes e sem hooks/filtros não confiáveis, preparar recuperação offline: `git init -b restore /restaurado`, definir core.autocrlf=false, `git -C /restaurado fetch --no-tags /backup/arquivo.bundle 'refs/*:refs/*' HEAD`, `git -C /restaurado checkout --detach REVISAO_REGISTRADA`. Para repositório SHA-256, inicializar com formato correspondente. Não executar código vindo do acervo restaurado: usar ferramenta de revisão confiável, separada do backup.

## Verificação

```sh
python archive_restore_check.py verify-restored --destination /restaurado \
  --manifest /privado/manifest.json --bundle /backup/arquivo.bundle \
  --revision REVISAO_REGISTRADA --manifest-sha256 HASH_MANIFESTO \
  --bundle-sha256 HASH_BUNDLE --refs-sha256 HASH_REFS
```

O verificador exige digest independente de cada entrada, revisão restaurada exata, identidade dos refs comparada ao registro da origem e ao bundle, bundle verificável em repositório vazio (sem pré-requisitos externos), Git fsck completo/strict, e manifesto reconstruído byte a byte a partir dos arquivos rastreados e dos objetos Git. Recusa entradas alteradas durante a verificação, checkout parcial/shallow, objeto externo e referências de substituição. Não busca fontes remotas: o helper de Git da nova ferramenta limita protocolos a file e desativa lazy fetch e replacements; o gerador existente de manifesto é chamado somente após as verificações locais de completude e sem overrides GIT_*. Executar somente sobre checkout e configurações confiáveis; não é sandbox de Git nem auditoria de segurança de repositório hostil.

Sucesso requer valid=true, bundle_verified_in_empty_repository, refs_match_independent_digest, git_fsck_passed e tracked_manifest_exact. Resultado agregado fica em ambiente privado. Não demonstra custódia, criptografia, isolamento físico, reflogs, objetos inalcançáveis, alvos simbólicos dos refs, permissões do filesystem, arquivos não rastreados ou dados ausentes da origem. A completude do escopo depende das refs da origem que o custodiante efetivamente registrou. Sem promoção automática, cópia pelo verificador, exclusão ou alteração de Pages.

## Teste e retomada

`python -m unittest discover -s tests -p 'test_archive_restore_check.py'` cria dois commits, branch, tag e bundle sintéticos, restaura em repo independente, remove somente a origem sintética e verifica arquivos e histórico. Casos negativos: ref/revisão, manifesto e bundle alterados, checkout divergente, bundle fino e alternates. CI geral executa os testes, sem arquivo real ou artefato de backup. Reversão do incremento: revert dos arquivos de ferramenta/teste/documentação; sem efeito em dados. O gate real de custódia e recuperação continua pendente até a execução autorizada deste procedimento.
