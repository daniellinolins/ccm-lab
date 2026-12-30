# CCM Lab — Fase 6: Workflow, guias e revisão humana

Fase 5B.4 aprovada: Tool Calling real, 32 testes unitários e 4 de integração.
Tudo neste laboratório é fictício: a guia não é um pagamento ou ordem bancária.

## Instalar

Extrair o pacote na raiz existente. Substituir docker-compose.yml,
api/app.py e api/Dockerfile. Não sobrescreve agent.py, rag.py, os modelos,
.env, documentos nem volumes. A migração incremental preserva faturas e
resultados existentes.

```powershell
docker compose config --quiet
docker compose exec -T db psql -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/006_workflow.sql
docker compose up -d --build api
docker compose ps
Invoke-RestMethod http://localhost:8097/health
```

O novo LAB_APPROVER_TOKEN tem valor default ccm-lab-approver-demo. Os três
tokens devem ser diferentes; se personalizados, usar os próprios valores.
Esta é uma separação de capacidades simulada, não identidade humana real,
RBAC ou autenticação de produção.

## Testes

```powershell
docker compose exec -T api python tests/test_workflow.py
docker compose exec -T api python tests/acceptance_fase6.py
docker compose exec -T api python tests/acceptance_fase5a.py
```

Esperado: 12 unitários, 6 integração novos; 12 regressão da fase 5A.
Sem chamadas ao LLM. A integração usa faturas e contestações dedicadas com
IDs fixos; pode ser repetida sem duplicar guias ou decisões.

## Demonstração funcional

```powershell
$op = @{ Authorization = 'Bearer ccm-lab-operator-demo' }
$ap = @{ Authorization = 'Bearer ccm-lab-approver-demo' }
$base = 'http://localhost:8097/api/v1'
$invoice = Get-Content examples\invoice_workflow_demo.json -Raw

Invoke-RestMethod -Uri "$base/invoices" -Method Post -Headers $op -ContentType 'application/json' -Body $invoice
Invoke-RestMethod -Uri "$base/cycles/2027-01/conference" -Method Post -Headers $op
$inv = "$base/invoices/INV-DEMO-WF-001"
Invoke-RestMethod -Uri "$inv/results" -Headers $op | ConvertTo-Json -Depth 10
Invoke-RestMethod -Uri "$inv/guide" -Headers $op | ConvertTo-Json -Depth 10

# Contestacao da linha
$dispute = @{ id = 'DSP-DEMO-WF-001'; line_id = 'L1'; reason = 'Revisao do teto ficticio' } | ConvertTo-Json
Invoke-RestMethod -Uri "$inv/disputes" -Method Post -Headers $op -ContentType 'application/json' -Body $dispute
$dp = "$base/disputes/DSP-DEMO-WF-001"
Invoke-RestMethod -Uri "$inv/guide" -Headers $op
Invoke-RestMethod -Uri "$dp" -Headers $op | ConvertTo-Json -Depth 10
Invoke-RestMethod -Uri "$dp/review" -Method Post -Headers $op

# Decisao humana explicita (outro token)
$decision = @{ confirm = $true; decision = 'maintain_result'; note = 'Regra ficticia e evidencia conferidas' } | ConvertTo-Json
Invoke-RestMethod -Uri "$dp/decision" -Method Post -Headers $ap -ContentType 'application/json' -Body $decision
Invoke-RestMethod -Uri "$inv/guide" -Headers $op

# Guia somente simulada
$guide = @{ confirm = $true; expected_total_cents = 2800; note = 'Valores de demonstracao conferidos' } | ConvertTo-Json
Invoke-RestMethod -Uri "$inv/guide/approve" -Method Post -Headers $ap -ContentType 'application/json' -Body $guide | ConvertTo-Json -Depth 10
Invoke-RestMethod -Uri "$inv/guide" -Headers $op | ConvertTo-Json -Depth 10
```

A demonstração manual deve ser executada uma vez na sequência acima.
Repetir a emissão com o mesmo corpo é idempotente; uma contestação já
encerrada não regressa a revisão. Os testes automatizados são rerun-safe.

### Auditoria

```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT actor,action,entity_id,created_at FROM audit_event WHERE entity_id IN ('INV-DEMO-WF-001','DSP-DEMO-WF-001','GUIDE-INV-DEMO-WF-001') ORDER BY id;"
```

## Decisões e limites

- Guia por fatura, todas as linhas validadas; valores em cêntimos obtidos da
  base de dados. O valor informado na aprovação é apenas confirmação do
  total, não fonte de cálculo. A guia é imutável, sem integração bancária.
- Uma contestação por resultado/linha na demonstração. Aberta -> revisão ->
  concluída. A decisão maintain_result mantém o cálculo; review_required
  bloqueia a guia mesmo após concluir a contestação. Não há retificação ou
  recálculo automático. Contestações depois de uma guia são registadas sem
  alteração retroativa da guia.
- Minuta determinística, não gerada pelo LLM nem enviada. O agente 5B
  continua disponível para explicações e citações em modo somente leitura.
- Aprovação explícita com nota e token separado; auditoria transacional.
  Transações concorrentes da mesma competência usam bloqueio da linha cycle,
  unicidade e idempotência. Não se alteram estados dos ciclos nesta fase,
  para preservar os cenários das fases anteriores.
- A migração acrescenta colunas e índices UNIQUE, incluindo um por resultado
  contestado. Na base de laboratório atual não existem guias ou disputas
  anteriores a esta fase. Se houver dados manuais incompatíveis, a migração
  aborta sem apagar dados.
- Não altera a API/guardrails da geração. Testes unitários executados
  localmente; os seis testes de integração PostgreSQL dependem do Docker
  do operador e ainda não foram executados aqui.
