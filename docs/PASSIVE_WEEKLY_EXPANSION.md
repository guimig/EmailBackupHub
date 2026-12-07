# E06s — Expansão semanal experimental

Base: E06r integrada em 741ff562 (PR #138); Unit Tests pós-merge 47835208975 aprovado. E06r mediu mensal (249 de 1.110 posições; 259.533.863 bytes) e mensal + transições (321 de 1.110; 286.012.512 bytes). Na revisão de integração, o plano tem 1.122 posições, 249 mensais, 321 com transições e 583 na união com semanais (51,96%); conferir novamente na mesma revisão do ensaio. Esses números são seleção, não recuperação efetiva ou previsão de tamanho.

Terceiro perfil exclusivamente experimental: monthly_year_boundaries_and_weekly. Inclui registros que já têm motivo weekly, além dos dois perfis anteriores, sem mudar os motivos, regras ou arquivos do plano de retenção. Os comandos anteriores conservam os dois perfis por padrão. Com --include-weekly, a materialização esparsa e a comparação incluem o terceiro. O workflow monta e descarta uma árvore por vez, verifica os pares, identidades, catálogo, hashes comuns, representação passiva, padrões conhecidos de identificadores e navegador. Não executa HTML real, não exporta pacote e não autoriza publicação.

O baseline mascarado da expansão pode ultrapassar o orçamento de 1 GB; para medir a transformação, somente o terceiro perfil pode concluir o ensaio acima desse orçamento. A comparação informa a folga negativa, se houver, e falha o gate final se o pacote passivo ultrapassar 1 GB. Nenhuma exceção às verificações de identidade, auditoria ou navegador; os dois perfis legados mantêm seus gates. O orçamento é de planejamento, não garantia de Pages.

Gates: Unit Tests e Assess Disposable Passive Package na revisão exata; conferir adicionalmente os workflows históricos e de migração acionados. Não promover o candidato. Reversão por revert do commit de implementação. Próxima etapa E06t: verificar cobertura de URLs e compatibilidade histórica por perfil, distinguir intersticial/representação derivada, ausência e origem efetivamente recuperável; E06u: custódia e restauração verificável; E06v: critérios de promoção e reversão.

Checkpoint: implementação preparada para homologação no branch E06s; nenhum tamanho semanal medido até execução real.
