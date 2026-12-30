# Fase 5B.2 — Guardrail de referências documentais

Correção incremental sobre a Fase 5B.1.
O diagnóstico real mostrou que o modelo gerou uma resposta grounded e uma
citação correta, mas o validador rejeitou o algarismo de uma referência §2.

Alterações:
- Exceção estrita para referências §N existentes nos metadados das citações
  verificadas. Outros algarismos continuam proibidos no campo answer.
- Prompt final esclarece a exceção e inclui a secção da evidência.
- Cinco novos testes, incluindo reprodução exata da resposta real do Ollama.
- Sem alterações a ferramentas, cálculos, acesso, base de dados ou embeddings.
- O teste de integração permanece inalterado.

Extrair na raiz ccm-lab substituindo os ficheiros. PowerShell:

    docker compose up -d --build api
    docker compose exec -T api python tests/test_agent.py
    docker compose exec -T api python tests/acceptance_fase5b.py

Esperado: 19 testes unitários, 4 de integração. Os testes unitários passaram
localmente. A integração real ainda precisa de validação no ambiente do operador.

Se falhar, executar:

    docker compose exec -T -e AGENT_DIAGNOSTICS=1 -e LLM_DIAGNOSTICS=1 api python agent.py --invoice-id INV-DEMO-TEST-FAR27 --query "Explique a diferença entre o valor reclamado e o apurado, indicando a regra aplicada."

A validação lexical não constitui garantia de veracidade semântica integral.
