# Fase 7.2B1 — Correção de falso negativo do guardrail

A execução assíncrona foi bem-sucedida (HTTP 202 em 0,06 s), mas o
modelo produziu a variante "regra de cap de 1400 cêntimos".
O validador aceitava apenas "teto fictício de N cêntimos".

A expressão adicional é permitida exclusivamente na resposta gerada.
A citação ainda precisa conter a formulação literal "teto fictício de N
cêntimos", e o número, documento, versão e secção precisam coincidir
com a regra realmente aplicada. Outros montantes e secções desconhecidas
continuam rejeitados. Não foi alterado o prompt (agent-v1.4) nem a fila.

Antes do ajuste, o teste com a resposta real falhou. Após o ajuste,
36 testes do agente e 8 testes da fila passaram offline.
A inferência real continua pendente de validação e pode variar.

Extrair na raiz ccm-lab. Não modificar .env, schema, modelos ou volumes.
Rebuild é obrigatório para atualizar tanto a API quanto o worker.

```powershell
docker compose up -d --build api worker
docker compose exec -T api python tests/test_agent.py
docker compose exec -T api python tests/test_jobs.py
docker compose exec -T api python tests/probe_async.py --kind agent
```

Se o serviço remote já estiver em execução, atualizar também:
```powershell
docker compose --profile remote up -d --build remote
```

Se a nova execução não estiver grounded, enviar os resultados (sem
tokens ou segredos), não alterar os guardrails nem repetir em loop.
