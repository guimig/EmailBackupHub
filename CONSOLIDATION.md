# Programa de Consolidação e Sustentabilidade — ConsultaTesouro

Referência: 02/12/2026; base financeira `4bc1b98488e6dc4274808b4dc1a3d304ed09b2d6`. Coleta recuperada (46924856235: 36 processadas/confirmadas, zero falhas), publicação Pages 46926269799 aprovada. 22 tipos, 16 atualizados e 6 desatualizados; 11 métricas conciliadas e 364 chaves equivalentes, sem exercício demonstrado nos relatórios de despesa/saldos. 8 relatórios com exercício indicado, 14 sem confirmação. A análise é de engenharia, não decisão institucional de custódia.

| Programa | Entregas e prioridade | Critério de passagem |
|---|---|---|
| A — consolidação | #93–#97, CI conjunta, parser, merge coordenado, rebuild, coleta, Pages | Revisão exata homologada, dados preservados e publicação verificada |
| B — ingestão | B1 programação dos seis relatórios; B2 estados; B3 UIDVALIDITY; B4 fila independente de lido; B5 origem/estrutura; B6 retificações; B7 data de fonte; B8 diagnóstico | Nenhuma confirmação indevida; falha/ausência de retorno distintas; versões rastreáveis |
| C — integridade | C1 contrato; C2 identidade/hash/versão; C3 caminhos/duplicidades; C4 ausência inesperada; C5–C9 regras por relatório, precisão e qualidade | Erros estruturais bloqueiam; divergências financeiras são avisos até regra homologada |
| D — privacidade | D1–D3 inventário/classificação/detecção; D4 HTML permitido; D5 caminhos do viewer; D6–D9 custodiante, cópia verificável, perfil público e remediação | Não declarar anonimização; nenhum descarte, migração ou alteração de visibilidade sem decisão |
| E — publicação | E1 repetir inventário/piloto; E2–E8 lista permitida, workflow, revisão, URLs e rollback | Piloto sem deploy; implantação depende de D e autorização específica |
| F — desempenho | F1 medir; F2 resumo; F3/F4 busca; F5/F6 particionar e carregar incrementalmente; F7 séries; F8 catálogo; F9 regressões | Meta inicial proposta: JSON inicial <=500 KB, sem carga integral de busca por metadados, perfil <500 MB, tempo de publicação -50%, precisão intacta |
| G — gestão | G1–G10 posições, RAP, provisionamentos, saldos, variações, fechamentos, patrimônio/contratos, CPGF, avisos e exportação | Evidência explícita, recortes e métricas verificáveis; sem duplicação de outras aplicações |
| H — histórico | H1 cobertura desde 2024; H2/H3 evidência/competência; H4 000/013/014; H5/H6 encerramento/virada; H7/H8 seleção e ampliação controlada | Sem misturar exercícios, manter dados anteriores; priorizar antes de 2027 |
| I — experiência | I1–I8 navegação, legibilidade, tooltips, filtros, paginação, estados, teclado, compartilhamento | Testes desktop/celular, acessibilidade e compatibilidade |
| J — governança | J1–J9 complementaridade, documentação, custódia, saúde, dependências, workflows, matriz e futura conciliação | Observatório mantém integração suspensa; não duplicar bases |

Ordem: A; B/C/D e controles H em paralelo lógico; E/F somente mediante evidência e autorização para alterações de hospedagem; G/I; J contínuo. Preservar o pipeline, links vigentes, dados financeiros, credenciais e histórico. Não executar exclusões, force push, mudança de visibilidade ou deploy de piloto sem autorização específica. Cada incremento deve ter teste de caso normal, falha e limite, revisão e rollback por revert do código. Não reverter commits financeiros posteriores.
