# E06w — Ensaio de cobertura integral do plano de retenção

## Evidência de partida (E06s/E06t homologadas)

PR #139 integrada em 5776a3e; PR #140 integrada em bfee1d9. Execuções 47836265484 e 47836777059 aprovaram três perfis sobre 1.106 posições selecionadas, com 22 relatórios atuais, 92 verificações de navegador por perfil e zero ocorrências dos padrões reconhecidos. E06u #141 integrada em 0e6f4e3e, Unit Tests pós-merge 47837554924 aprovado.

| Perfil | Snapshots | Bytes passivos | Gzip simulado | Intersticiais | Links verificados |
|---|---:|---:|---:|---:|---:|
| Mensal | 249 | 259500244 | 13999435 | 266 | 837 |
| Mensal e transições | 321 | 285978893 | 15883048 | 337 | 1053 |
| Mensal, transições e semanal | 583 | 509903973 | 27903787 | 599 | 1839 |

O perfil semanal tem folga de 490096027 bytes; ainda omite 523 posições. É a referência experimental mais abrangente já aprovada, não a escolha definitiva de publicação. O acervo da revisão inclui 3756 fontes HTML e 212899 snapshots JSON rastreados; o semanal mantém 599 rotas de fonte como intersticiais e somente 583 snapshots (0,27% do acervo JSON). Não mantém HTML original disponível nem API histórica integral. Nenhuma custódia real comprovada.

## Quarto perfil experimental

all_retained_positions inclui todas as posições do plano, inclusive motivos recent_daily e latest, sem alterar seleção, retenção ou origem. A seleção exige reconhecimento explícito de todos os motivos e igualdade da quantidade com o plano e o índice. A montagem e transformação exigem cobertura exata, inclusive das fontes atuais e snapshots correspondentes. Os comandos existentes preservam os defaults; a flag --include-all-retained habilita o quarto perfil, implica a seleção semanal e inclui auditoria de rotas quando solicitada. O workflow de pacote passivo materializa somente pares selecionados; mantém uma árvore histórica por vez e timeout de 75 min para quatro montagens, não para Pages.

Não estimar tamanho do quarto perfil por extrapolação. A árvore intermediária pode exceder o orçamento de 1 GB, exclusivamente no ensaio; o resultado final mede a folga (inclusive negativa), os links, as identidades sobrepostas, a cobertura e a auditoria reconhecível de identificadores. Falha do gate de tamanho passivo não é autorização para afrouxar o limite. Falha de identidade, conteúdo incompatível ou navegador impede homologação. Nenhum HTML real executado, nenhum artefato de pacote persistido, nenhum deploy. Cobertura integral do plano continua distinta do acervo Git integral.

Gate: Unit Tests, Assess Disposable Passive Package e demais workflows acionados na revisão exata. Se o quarto perfil não couber, registrar a medição negativa e manter o semanal como referência; avaliar alternativas seletivas apenas com evidência, sem alterar a retenção. Se couber, avaliar margem para crescimento e compatibilidade antes de escolher candidato. E06v segue bloqueada por custódia/restauração real, revisão residual de privacidade e decisão expressa de publicação, política de URLs e rollback homologado. Reversão por revert do commit de código, sem tocar documentos originais. Checkpoint: quarto perfil implementado para homologação, tamanho real pendente.
