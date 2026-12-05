# E06n — Projeção passiva de tabelas (piloto, sem implantação)

## Ponto de partida

E06m, run 47529454174: 22/22 HTMLs operacionais, 266/266 mensais e 337/337 do perfil mensal + transições examinados com hash e mascaramento conhecido. O perfil ampliado leu 539.216.158 bytes, 13 arquivos modificados pelo mascaramento, zero ocorrências dos indicadores estáticos reconhecidos. Ausência de indicadores não certifica segurança, privacidade ou equivalência de navegador.

## Experimento

O script passive_table_pilot.py reutiliza a seleção e os hashes de E06m, aplica o mascaramento conhecido em memória e reconstrói somente as tabelas: sequência de tabelas, linhas, células, td/th, texto decodificado e spans positivos limitados. Emite HTML novo com marcação fixa, dados escapados, CSS fixo, CSP restritiva, sem URLs, eventos, CSS de origem, scripts, formulários ou recursos importados. A segunda leitura verifica igualdade exata do modelo de células, inclusive valores textuais e espaços. Casos ambíguos (tabelas aninhadas, elementos ativos, spans inválidos ou dependentes de grupos, markup estrutural não encerrado) são recusados e contados por categoria. Texto fora das células, grupos de linhas/colunas, formatação, títulos/captions externos e estilos não são reproduzidos. Fechamentos implícitos são contados; o modelo não certifica comportamento do navegador. Indicadores pessoais conhecidos que surjam na reconstrução do texto também bloqueiam a projeção individual. Não se trata de sanitizador geral nem de anonimização.

CI apenas lê as fontes selecionadas, gera a projeção em memória, reinterpreta o resultado com HTMLParser e descarta; não grava HTML, não executa fonte nem projeção, não carrega URLs, não exporta artefatos ou conteúdo. A saída tem somente contagens fixas. ok significa avaliação completa das identidades e dos casos classificados, não que todos sejam projetáveis; all_sources_projectable distingue compatibilidade. Erro de integridade ou de roundtrip impede ok. Testes sintéticos incluem escapes, valores financeiros textuais, spans, eventos/elementos ativos, links/recursos removidos, HTML malformado e identificador fragmentado por markup.

## Gates posteriores

1. Conferir CI na revisão exata; medir cobertura, bytes, omissões de texto externo e reparos implícitos por perfil. Não disponibilizar HTML passivo enquanto contexto e semântica não forem verificados.
2. Se compatível, testar apenas projeções sintéticas no navegador (desktop/mobile, CSP, ausência de requisições e impressão). Depois comparar com o visualizador JSON e parser financeiro vigente, sem executar HTML de origem, em ambiente privado autorizado. Não substituir arquivo original por projeção nem declarar equivalência de impressão.
3. Custódia independente/restauração real, aprovação de privacidade e acesso, política das URLs legadas, ensaio reversível e autorização explícita continuam necessários. A projeção não é implantação e não modifica retenção, dados, configuração de Pages ou API. Reversão: descartar branch ou reverter somente os quatro arquivos deste piloto.

## Checkpoint de retomada

Base 6bcf8577857dc681504a9adb91f5c054c38418f2; E05c #134 head 5f14fd6586abf622d22b9fc1a3ffab99ca4b8b62, CI 47530247356 aprovada, dois commits à frente e zero atrás, três arquivos de ferramenta/testes/documentação, sem dados. Não integrar enquanto Pages 47530118560 estiver ativo. E06n é independente; exigir Unit Tests e Assess Passive Table Projection; analisar contagens e reconciliar sobre main vigente antes de qualquer integração.

## Resultado real E06n (05/12/2026)

Run 47531792890 / job 145710410748 e Unit Tests 47531792834 aprovados no head d64a7edd07f6f3c11d5b8f193fc894aac3b05f0d. Operacional 22/22, 47 tabelas, 16.260 linhas, 183.255 células, 104.607.066 → 12.587.045 bytes. Mensal 266/266, 610 tabelas, 79.426 linhas, 841.671 células, 476.035.454 → 55.190.202 bytes. Ampliado 337/337, 774 tabelas, 92.493 linhas, 954.124 células, 539.216.158 → 61.696.605 bytes (redução de 88,56% do HTML bruto). Zero erros, incompatibilidades, fechamentos implícitos ou texto não branco fora das células; 2.766 elementos de grupos/colunas não reproduzidos no ampliado. Não certifica layout, agrupamento, semântica financeira, impressão ou anonimização. Projeção do pacote ampliado, se substituídos exatamente os HTMLs medidos e mantidos demais componentes: 762.838.215 - 539.216.158 + 61.696.605 = 285.318.662 bytes; não é artefato construído nem medição de hospedagem. Requer piloto separado com compatibilidade e privacidade; não expandir seleção nem remover originais.

#134 integrado em 37f5c5c7041788eb2d6e71a60b80db1502639573; pai 04f738536133359bcc96dbe2d88b33b45bfcd3b7 inclui atualização experimental CGU. Pages anterior 47530118560 success e HTTP diagnose-main 145710538716 confirmou 7/7 na revisão 6bcf8577; não prova revisão posterior. Pages pós-#134 47567911589 e Unit 47567912260 ainda ativos na consulta. Reconciliação deste PR sobre main atual preserva os dados e ancestrais. Exigir novamente CI na revisão conjunta, confirmar Pages/HTTP e ausência de escritor antes de integrar; depois piloto de browser sintético e comparação com parser financeiro, sem executar HTML original. Não promover perfil sem custódia, acesso e autorização.
