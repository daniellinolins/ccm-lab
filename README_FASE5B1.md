# Fase 5B.1 — Prompt de geração separado

Correção incremental sobre a Fase 5B. As duas ferramentas já funcionaram
no teste real, mas o modelo devolveu model_abstained na geração final.

- Mantém as mensagens nativas de ferramentas durante o planeamento.
- A geração final recebe um prompt exclusivamente de explicação em português,
  com os resultados e excertos reais em JSON explícito.
- Conserva a validação de citações, a abstenção, o teste de integração original
  e a proibição de executar ações ou produzir valores financeiros pelo LLM.
- AGENT_DIAGNOSTICS=1 habilita diagnóstico local da geração e da validação.
- Sem migração, sem alteração de modelo ou volumes.

Extrair na raiz ccm-lab substituindo os ficheiros. Executar no PowerShell:

    docker compose up -d --build api
    docker compose exec -T api python tests/test_agent.py
    docker compose exec -T api python tests/acceptance_fase5b.py

Esperado: 14 testes unitários e 4 de integração. O quarto teste inclui
a execução real do LLM e pode demorar minutos.
Se a integração falhar novamente, executar com diagnóstico:

    docker compose exec -T -e AGENT_DIAGNOSTICS=1 -e LLM_DIAGNOSTICS=1 api python agent.py --invoice-id INV-DEMO-TEST-FAR27 --query "Explique a diferença entre o valor reclamado e o apurado, indicando a regra aplicada."

Os testes unitários passam localmente com mocks. Não foi possível confirmar
neste ambiente a execução com o Ollama e PostgreSQL do utilizador.
