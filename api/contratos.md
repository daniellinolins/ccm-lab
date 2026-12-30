# Contratos REST iniciais (histórico; consulte OpenAPI para rotas atuais)

Prefixo /api/v1. O servidor deverá autenticar e autorizar por recurso; nunca confiar num perfil fornecido pelo cliente. Valores monetários em cêntimos, datas ISO 8601. Os identificadores e códigos são fictícios.

| Método | Rota | Objetivo |
|---|---|---|
| GET | /areas | Listar seis áreas |
| GET | /areas/{code}/services | Catálogo de serviços por área |
| GET | /providers/{id} | Cadastro e áreas do prestador |
| GET | /authorisations/{id} | Enriquecimento autorizado |
| POST | /invoices | Receção idempotente por identificador de fatura |
| POST | /cycles/{id}/conference | Executar regras determinísticas |
| GET | /invoices/{id}/results | Valores e anomalias com referência de regra |
| POST | /cycles/{id}/guides | Gerar guias simuladas somente após validação humana |
| GET | /cycles/{id}/metrics | Indicadores agregados |
| POST | /disputes | Registar contestação |
| GET | /documents | Listar fontes permitidas |
| POST | /knowledge/ask | Recuperar evidência e responder com citações |
| POST | /disputes/{id}/draft | Criar minuta para revisão, sem envio |

## Exemplo de receção
```json
{"id":"INV-DEMO-1","provider_id":"DEMO-FAR-01","area_code":"FAR","cycle_id":"2027-01","channel":"api","lines":[{"id":"L1","service_code":"DEMO-MED-01","service_date":"2027-01-12","authorisation_ref":"AUTH-DEMO-1","support_ref":"DOC-DEMO-1","quantity":2,"claimed_unit_cents":1600}]}
```
Na versão fictícia 2.0 de LAB-FAR, se as validações estiverem satisfeitas, o montante apurado será 2800 cêntimos, com diferença de 400 cêntimos.

## Contrato de resposta do agente
```json
{"status":"grounded|insufficient|conflict|denied","answer":"Texto fundamentado ou indicação de limitação","citations":[{"document_id":"LAB-FAR","version":"2.0","section":"§2","page":null}],"requires_human_review":true}
```
PDFs devem conservar a página física ou secção verificável. Fontes históricas não são usadas para executar regras da simulação. O servidor verifica citações contra os fragmentos autorizados recuperados.


## Contrato ativo — dados mestres
A especificação atual de todas as rotas está em /openapi.json (api/static/openapi.json), com explorador em /api-reference. Para dados mestres:
- GET /api/v1/master/{entity} com q, page e filtros específicos de área, prestador, enabled; página de 25 registos.
- GET /api/v1/master/{entity}/{key} para detalhe.
- POST /api/v1/master/{entity} para criar (exceto áreas fixas).
- PUT /api/v1/master/{entity}/{key} para editar; corpo completo, chave imutável. Serviços usam chave area~service_code.
- DELETE não é suportado. Local: token de operador. Remote: token dedicado, apenas GET.
