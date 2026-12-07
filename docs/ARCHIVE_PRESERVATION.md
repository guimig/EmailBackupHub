# E04c/E05b — Preservação verificável antes de qualquer intervenção no acervo

**Estado:** ferramenta local de verificação, não uma migração nem um backup efetuado.

## Procedimento de decisão

1. Definir custodiante, destino privado independente, controle de acesso, retenção, capacidade e política institucional de preservação. Não usar repositório público, Pages, artefatos públicos de Actions ou compartilhamento aberto.
2. Registrar a revisão de origem. Fazer checkout completo (sem filtros, conversões de finais de linha ou arquivos ausentes); não executar coleta nesse checkout.
3. Em ambiente local controlado, gerar o manifesto em diretório privado, fora do repositório:

```sh
python archive_manifest.py create --source /caminho/checkout --manifest /privado/manifest.json --expected-revision REVISAO_REGISTRADA
```

A ferramenta compara cada arquivo rastreado com seu objeto Git na revisão fixada, calcula SHA-256 e tamanho, recusa arquivos ausentes, diferentes ou simbólicos. O manifesto contém caminhos; mantenha-o privado. Registre a revisão, o total de arquivos e bytes e o SHA-256 do manifesto em registro independente protegido.

4. Efetuar uma cópia independente por procedimento autorizado, sem apagar a origem. Verificar o destino:

```sh
python archive_manifest.py verify --source /caminho/checkout --destination /backup/checkout --manifest /privado/manifest.json --revision REVISAO_REGISTRADA --sha256 HASH_REGISTRADO
```

O resultado agregado deve ter `valid=true`, `failed=0` e contagem igual à origem. Não há cópia, remoção, rede, upload ou alteração de configurações pela ferramenta. Não utilize manifestos reais como artefatos CI.

5. A verificação cobre bytes dos arquivos rastreados de uma revisão; não prova isolamento físico do destino, permissões, criptografia, integridade do histórico Git, metadados de filesystem, referências, arquivos não rastreados ou ausência de dados pessoais. Preservar também o histórico e referências necessárias em backup privado autorizado, por exemplo bundle Git completo, verificar o bundle e testar restauração independente. A origem pode ter históricos e objetos que não sejam alcançáveis por refs: avaliar separadamente sua necessidade. Não realizar reescrita pública antes de decisão explícita, análise de impacto, confirmação do backup/restauração e definição das URLs históricas.

6. Após aprovação do custodiante e validação do arquivo e da restauração, revisar um plano específico de despublicação, acesso autorizado, tratamento do histórico e eventual migração de Pages. Os resultados da auditoria E04 não equivalem à anonimização integral do acervo.

## E06u2 — restauração integral sem dependência do checkout original

O comando anterior de verificação exige um caminho de origem existente, embora a identidade dos arquivos restaurados seja conferida pelo manifesto ancorado. Para um teste de recuperação em caso de perda da origem, usar uma árvore de arquivos comum isolada (sem .git) que contenha todos e somente os arquivos rastreados da revisão registrada, não apenas emails/ e data/. O modo standalone preserva o formato de manifesto e não exige Git nem acesso ao checkout original durante a verificação:

```sh
python archive_manifest.py verify-standalone --destination /restauracao/arquivos --manifest /privado/manifest.json --revision REVISAO_REGISTRADA --sha256 HASH_REGISTRADO
```

Exigir valid=true, exact_file_set=true, failed=0, missing_paths=0 e extra_files=0, com contagem correspondente ao manifesto. Arquivo extra, ausente, modificado, link simbólico, metadados .git ou alteração de conjunto durante a leitura impedem aprovação. O comando verify original permanece compatível e não reprova arquivos extras por padrão. A flag opcional --expected-revision também permite recusar a geração do manifesto em checkout de revisão divergente. Nenhum arquivo é copiado ou restaurado pela ferramenta; a restauração real deverá ser obtida do destino de custódia autorizado. A verificação não comprova modos/ACL, histórico Git, refs, disponibilidade futura, segregação física, privacidade ou autorização. O histórico Git necessário precisa ser preservado e restaurado separadamente. Não guardar manifestos reais em artifacts ou no repositório.

Comparação: [CUSTODY_RESTORATION_VERIFICATION.md](CUSTODY_RESTORATION_VERIFICATION.md) (E06u) verifica exclusivamente emails/, data/ e HTMLs na raiz, inclusive identidade de blob, e não substitui o manifesto integral deste protocolo. Usar o modo standalone integral para o gate de recuperação da revisão de arquivos e E06u como controle complementar de escopo documental, se necessário. Os formatos de manifesto não são intercambiáveis. Ainda não há evidência real de custódia ou restauração; os testes são sintéticos.

## Testes

`python -m unittest discover -s tests -p 'test_archive_manifest.py'` usa apenas árvores Git e arquivos sintéticos.
