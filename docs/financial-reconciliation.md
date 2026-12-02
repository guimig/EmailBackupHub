# E03 — Conciliação financeira independente (primeiro incremento)

## Escopo e evidência inicial (02/12/2026)
Amostra da posição de 28/11/2026: 11 métricas descritivas em seis relatórios (crédito, provisionamentos, GRU, RAP pago/a pagar, três fases da despesa, três saldos de contas contábeis) apresentaram coincidência entre somas dos detalhes, total geral e métricas publicadas. Os relatórios de despesas e saldos possuem 343 chaves únicas NE/ND/ND detalhada equivalentes, mesma data e exercício informado. A comparação aritmética de pago, liquidado a pagar e a liquidar é aplicável a esse recorte; não certifica competência, abrangência institucional ou contabilidade oficial.

## Implementação
- `python financial_audit.py`: inventário somente leitura, com valores inteiros em centavos, colunas descritivas, contagem de detalhes numéricos/vazios/inválidos e estados conciliado, divergente, parcial, indisponível.
- Não selecionar coluna posicional, um mês arbitrário, subtotal ou total ambíguo. Ausência não vira zero.
- Comparação inter-relatórios somente se data, exercício informado, chaves únicas e cobertura coincidem e todas as métricas de base conciliam.
- Validador estático registra avisos; não altera métricas nem bloqueia o processamento por diferença financeira ainda não homologada como regra de negócio. Não publica identificadores documentais.
- Testes sintéticos: centavo, zero, ausência, ambiguidade, dado inválido, metadados sem confiança, cobertura e data divergentes.

## Continuidade
CI e validação após merge pendentes. Próximo incremento E03: inventariar outras métricas e regras por tipo de saldo, competências efetivas, classificação e origem; só então decidir promoção de avisos a barreiras de publicação. Relatórios patrimoniais/contratos têm múltiplos períodos e não devem ser somados como fluxo. Não modificar o parser para criar métricas sem regra validada. E11: tratamento da virada do exercício separado.
