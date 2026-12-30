# CCM Lab — Fase 5B: Tool Calling nativo

Pacote incremental sobre a Fase 5A. Tudo é fictício e local. Não sobrescreve os
documentos, a configuração .env nem o volume PostgreSQL. Não há migração nova.

## Instalar (PowerShell, na raiz ccm-lab)

Extraia o ZIP sobre a raiz, aceitando substituir api/app.py e api/Dockerfile.
Mantenha os outros arquivos das fases anteriores.

```powershell
docker compose up -d --build api
docker compose ps
Invoke-RestMethod http://localhost:8097/health
```

## Validar

```powershell
docker compose exec -T api python tests/test_agent.py
docker compose exec -T api python tests/acceptance_fase5b.py
```

São 13 testes unitários sem Ollama/DB reais e 4 testes HTTP, um dos quais
usa o LLM real. Se a fase 5A já passou, a fatura INV-DEMO-TEST-FAR27
está registada. A chamada real pode demorar minutos em CPU.

## Experimentar

```powershell
$op = @{ Authorization = 'Bearer ccm-lab-operator-demo' }
$body = @{
    invoice_id = 'INV-DEMO-TEST-FAR27'
    question = 'Explique a diferença entre o valor reclamado e o apurado, indicando a regra aplicada.'
} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8097/api/v1/agent/ask -Method Post -Headers $op -ContentType 'application/json' -Body $body -TimeoutSec 1900 | ConvertTo-Json -Depth 15
```

Use o token efetivo do LAB_OPERATOR_TOKEN se foi personalizado no .env.

CLI (alternativa ao HTTP; somente para operador local autorizado):
```powershell
docker compose exec -T api python agent.py --invoice-id INV-DEMO-TEST-FAR27 --query "Explique a diferença entre o valor reclamado e o apurado."
```

Esperado: status grounded; facts.totals.claimed_cents=3200,
approved_cents=2800, difference_cents=400; duas chamadas em tool_trace;
citação de LAB-FAR 2.0 §2; requires_human_review=true.
O texto livre pode variar. Se status insufficient, examine reason e tool_trace;
não ignore o erro. Não se trata de dinheiro real nem de autorização de pagamento.

## Arquitetura

- Pedido HTTP com token exclusivo de operador e ID explícito.
- Ollama /api/chat recebe dois schemas tools, sem format.
- O modelo solicita funções por tool_calls. Python valida a totalidade do lote
  (nomes, argumentos, invoice_id e duplicações) antes de executar qualquer função.
- get_invoice_results reutiliza conference.invoice_results: valores já calculados.
- get_invoice_policy consulta os chunks por regra, versão, área e vigência da
  prestação, apenas synthetic/public_demo. Para anomalias com regra, inclui §3.
  É uma recuperação documental exata, diferente da busca vetorial da Fase 3.
- O mesmo snapshot de fatura é usado por ambas as ferramentas. Resultados são
  devolvidos ao modelo como mensagens de role tool.
- Em até duas rondas de chamadas e uma geração JSON final, o modelo explica
  a regra. Não há ferramenta para gravações, pagamentos ou SQL arbitrário.
- A resposta expõe os valores originais em facts e as citações validadas.
  O texto livre não aceita algarismos; citação deve corresponder a substring
  com normalização de espaços. A validade semântica integral do texto não é provada.
- Se o modelo não coopera, não há resposta inventada nem fallback automático.
- O acesso CLI é local; tokens de laboratório não são RBAC de produção.
- Limite de 8 linhas para proteger contexto num modelo pequeno; ausência de
  regra ou resultados pendentes gera abstenção. Os dois SELECTs são read-only,
  mas não partilham a mesma transação; documentos de laboratório são estáticos.

## Conceitos de entrevista

Tool calling vs RAG; JSON Schema; allowlist e validação de argumentos;
privilégio mínimo de ferramentas; limites de contexto e de iterações;
separação entre decisão determinística e explicação probabilística;
proveniência e vigência; abstenção; testes com mocks vs integração real.
