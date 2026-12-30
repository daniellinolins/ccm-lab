# CCM Lab — Fase 5A: conferência determinística de faturas fictícias

Fase 4A aprovada: 58 testes acumulados, abstenção e conflito validados.
Esta etapa prepara ferramentas reais para o futuro agente. Nenhuma IA participa
da receção ou do cálculo de faturas. Não é um sistema da SPMS, não é aplicável
a faturas reais e não executa pagamentos.

## 1. Instalação incremental

Extraia CCM-Lab-Fase5A.zip na raiz existente. Substitua docker-compose.yml,
api/Dockerfile e api/app.py. Os demais ficheiros são novos. Mantém rag.py,
embeddings, documentos, .env e volumes intactos. Não execute down -v.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose exec -T db psql -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/005_conference.sql
```

A migração acrescenta hash de payload e ID externo da linha, unicidade de
regra e resultado, e 7 regras fictícias explicitamente cadastradas (6 áreas,
Farmácias com duas versões). Valida a existência de fragmentos §2 com os
valores esperados em fontes sintéticas previamente ingeridas. Não extrai
regras automaticamente dos PDFs ou via LLM. Acrescenta autorizações fictícias
para dezembro de 2026 e janeiro de 2027, preservando AUTH-DEMO-1.

O token LAB_OPERATOR_TOKEN, com valor default local ccm-lab-operator-demo,
é distinto do LAB_API_TOKEN anterior. Configure outro valor no .env se desejar.
É uma separação de capacidades de laboratório, não identidade/RBAC real.

## 2. Receber fatura de demonstração

```powershell
$op = @{ Authorization = 'Bearer ccm-lab-operator-demo' }
$invoice = Get-Content examples\invoice_demo.json -Raw
Invoke-RestMethod -Uri http://localhost:8097/api/v1/invoices -Method Post -Headers $op -ContentType 'application/json' -Body $invoice
```

Esperado HTTP 201 com status received, duplicate false e simulated true.
Se reexecutar exatamente a mesma fatura, HTTP 200, duplicate true.
Se alterar quantidades ou outros dados mantendo o mesmo ID, HTTP 409
(invoice_id_conflict). A ordenação das linhas é normalizada.

Antes de conferir, consulte:
```powershell
Invoke-RestMethod -Uri http://localhost:8097/api/v1/invoices/INV-DEMO-1/results -Headers $op | ConvertTo-Json -Depth 10
```
A linha está pending, aprovado null, até a conferência.

## 3. Executar conferência do ciclo

```powershell
Invoke-RestMethod -Uri http://localhost:8097/api/v1/cycles/2027-01/conference -Method Post -Headers $op
Invoke-RestMethod -Uri http://localhost:8097/api/v1/invoices/INV-DEMO-1/results -Headers $op | ConvertTo-Json -Depth 10
```

Quantidade 2, reclamado unitário 1600 cêntimos, teto fictício 1400 cêntimos:
- Total reclamado = 3200 cêntimos
- Total apurado = 2800 cêntimos
- Diferença = 400 cêntimos
- Status validated (apenas cálculo simulado), razão DEMO-TETO
- Fonte LAB-FAR v2.0 §2, válida na data de prestação
- requires_human_review=true; nenhuma guia ou pagamento criado.

Repita a conferência: processed_lines=0 se não houver outras linhas pendentes.
O resultado anterior é preservado. Uma regra ausente ou ambígua, prestador
inativo, autorização inexistente/incompatível/fora de validade ou suporte
ausente deixa o valor aprovado nulo. Se uma fatura tem qualquer linha
pendente/revisão, seu total final aprovado é null; o subtotal validado é
informativo, não valor autorizado para pagamento.

## 4. Testes automatizados (sem LLM)

```powershell
docker compose exec -T api python tests/test_conference.py
docker compose exec -T api python tests/acceptance_fase5a.py
docker compose exec -T api python tests/acceptance_fase1.py
```

12 unitários e 12 integração novos, incluindo cinco subtestes para as demais
áreas. Os testes usam IDs INV-DEMO-TEST-* fixos e podem ser reexecutados de
maneira idempotente. Preservam os dados dos exemplos. A Fase 1 continua com 8
testes. Não precisamos invocar o modelo para testar a conferência.
O total planejado é 82 testes (58 anteriormente aprovados + 24 novos).

Para verificar as regras carregadas:
```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT r.area_code,r.service_code,v.document_id,v.version,r.cap_cents,r.section_ref FROM policy_rule r JOIN document_version v ON v.id=r.document_version_id ORDER BY r.area_code,v.version;"
```

Para conferir a auditoria:
```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT actor,action,entity_id,detail,created_at FROM audit_event ORDER BY id DESC LIMIT 10;"
```

## 5. Endpoints e limites

- POST /api/v1/invoices: receção transacional, IDs fictícios, fingerprint,
  FK do catálogo, validação de ciclo/área/prestador.
- POST /api/v1/cycles/{id}/conference: processamento determinístico de linhas
  ainda não conferidas; lock do ciclo serializa receção/conferência.
- GET /api/v1/invoices/{id}/results: consulta imutável do cálculo e proveniência,
  com snapshot consistente. Todos exigem token distinto do público.
- O suporte DOC-DEMO-* representa documentação simulada presente; não existe
  validação de um comprovativo real. Autorização é validada na tabela própria.
- Uma linha tem no máximo um resultado; sem revisões/reabertura ou reprocessamento
  versionado. A precedência das anomalias é prestador, autorização, suporte,
  regra. Valor capado com autorização e suporte válidos é DEMO-TETO.
- Não se implementou guia de pagamento, contestação, apuração real, aprovação
  humana persistida, autenticação individual nem idempotência distribuída em
  sistemas externos. Esses itens são separados da construção do agente.
- Os resultados de conferência são fictícios e não são uma ordem de pagamento.

## 6. Conceitos e próxima fase

A diferença entre RAG (conhecimento não estruturado) e uma ferramenta de negócio
(API com dados estruturados e regras determinísticas) é a principal lição.
A Fase 5B acrescentará um agente com ferramentas de leitura: consultar resultado
de fatura e recuperar evidência documental. O modelo poderá escolher a ferramenta
e explicar o resultado, mas nunca escrever, recalcular ou executar pagamentos.
Não será necessário LangChain ou LangGraph para demonstrar o ciclo de Tool Calling.

Validação na entrega: 12 testes unitários, verificação de correspondência das 7
regras aos documentos Markdown, sintaxe Python, YAML e integridade do ZIP.
Não há PostgreSQL/Docker disponível neste ambiente: migração e testes HTTP
devem ser validados no Windows. Não considerar Fase 5A concluída antes disso.
