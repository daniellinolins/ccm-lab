# Fase 5B.3 — Validação de teto documental

Correção incremental da Fase 5B.2. A segunda resposta real do Ollama
continha a expressão correta "teto fictício de 1400 cêntimos" e a referência
§2, mas a validação rejeitava o montante.

A expressão de teto pode ser aceite apenas se o mesmo valor constar da
citação validada e da regra da fatura, com documento, versão e secção
correspondentes. Outros números no texto continuam rejeitados, salvo
referências de secção verificadas da fase anterior. Valores financeiros
oficiais do laboratório permanecem no campo facts, calculado pelo Python/SQL.
Isto é uma validação lexical/contextual limitada, não uma prova semântica.

Extrair na raiz ccm-lab substituindo os ficheiros. PowerShell:

    docker compose up -d --build api
    docker compose exec -T api python tests/test_agent.py

Esperado: 25 testes unitários. Os dois casos reais foram reproduzidos
com sucesso em testes de regressão.

Antes do teste completo, é possível validar somente a geração real, sem
repetir o planeamento:

    docker compose exec -T -e LLM_DIAGNOSTICS=1 api python tests/probe_agent_generation.py

Esperado: VALIDATION RESULT: grounded. Se falhar, enviar a saída completa.
Se passar, executar o teste de integração original:

    docker compose exec -T api python tests/acceptance_fase5b.py

Esperado: 4 testes aprovados. Nenhuma migração, alteração de modelo,
de dados, nem alteração do teste de integração. O LLM real ainda necessita
de validação no ambiente do operador.
