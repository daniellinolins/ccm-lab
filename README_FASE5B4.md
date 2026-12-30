# Fase 5B.4 — Validação de citações e quebras de linha

Correção incremental da Fase 5B.3.

O terceiro diagnóstico real mostrou uma resposta e um teto corretos, porém
a citação continha 309 caracteres (limite anterior de 300) e uma sequência
literal de barra invertida + n no lugar da quebra de linha.

A validação agora aceita um excerto ou chunk inteiro até 1200 caracteres
(limite do próprio document_chunk), normaliza exclusivamente as quebras de
linha escapadas quando necessário e exige correspondência textual com a fonte.
Não utiliza fuzzy matching nem corrige palavras ou números. O texto ou
equivalente normalizado é devolvido somente após verificação.
O prompt de geração continua a pedir citações curtas e permanece byte a byte
igual, assim como o prompt de planeamento. Não altera regras financeiras
ou controlos de acesso; não prova a validade semântica integral da explicação.

Extrair na raiz ccm-lab substituindo os ficheiros. PowerShell:

    docker compose up -d --build api
    docker compose exec -T api python tests/test_agent.py
    docker compose exec -T api python tests/acceptance_fase5b.py

Esperado: 32 unitários (incluindo os três casos reais reproduzidos) e quatro
de integração. Os unitários foram validados localmente; o Ollama real ainda
precisa de ser validado no ambiente do operador.

Somente se a integração falhar novamente, executar o diagnóstico da 5B.3:

    docker compose exec -T -e LLM_DIAGNOSTICS=1 api python tests/probe_agent_generation.py

Sem migração, alterações de modelo ou alterações no teste de integração.
