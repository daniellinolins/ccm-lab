# Manual de utilização

## Interface web

- Aceder a http://localhost:8097. Em ambiente local com .env.example, clicar Usar tokens de demo. Se alterou tokens, introduzir os três valores próprios nos campos correspondentes. A página guarda-os em memória, não em storage persistente.
- Conferência: consultar INV-DEMO-TEST-FAR27 (criada no setup) ou receber novo JSON, alterando o ID para um identificador fictício único. Executar a competência 2027-01, selecionar a fatura e clicar Consultar.
- Verificar os totais: para duas unidades a 1600 cêntimos e teto de 1400, os valores são 32,00 € reclamados, 28,00 € apurados e 4,00 € de diferença. O código é DEMO-TETO.
- Conhecimento RAG: escolher FAR, perguntar Qual o teto fictício do medicamento? e comparar datas 2026-12-10 e 2027-01-12. Conferir v1.0/1200 e v2.0/1400 nas fontes. Perguntar pelo satélite fictício de Júpiter; esperar insufficient.
- Agente financeiro: selecionar a fatura e pedir explicação da diferença. Verificar tool_trace, factos, versão e citação. Os valores vêm do motor SQL/Python. O LLM pode abster-se ou falhar na validação.
- Revisão e guias: para uma fatura nova validada, abrir contestação sobre L1, iniciar revisão, selecionar Manter resultado, inserir nota e confirmar decisão humana. A guia fica elegível quando não há bloqueios. Introduzir nota, confirmar total e autorizar guia simulada. Consultar auditoria. Para testar bloqueio, escolher Revisão necessária numa fatura diferente.
- A página Documentação abre noutra aba, para preservar os campos da operação na aba original. Limpar tokens após uso.

## API REST

A interface da fase 7.2B utiliza tarefas assíncronas. As chamadas síncronas abaixo destinam-se somente ao ambiente local e mantêm compatibilidade. Para publicação externa, consulte a secção Publicação remota e fila de IA.

Todos os paths abaixo começam em /api/v1, exceto /health. O token Bearer é obrigatório nas rotas /api/v1. Público, operador e aprovador são tokens de demonstração distintos; não representam contas individuais.

| Método e path | Token | Função |
| --- | --- | --- |
| GET /health | Nenhum | Estado da API e PostgreSQL |
| GET /areas | Público | Listar áreas |
| GET /areas/{code}/services | Público | Catálogo |
| GET /providers/{provider_id} | Público | Prestador |
| GET /authorisations/{ref} | Público | Autorização |
| POST /knowledge/ask | Público | RAG |
| GET /invoices | Operador | Listar até 100 faturas |
| POST /invoices | Operador | Receber fatura JSON |
| POST /cycles/{cycle_id}/conference | Operador | Conferir ciclo |
| GET /invoices/{invoice_id}/results | Operador | Resultados e regra |
| POST /agent/ask | Operador | Explicação fundamentada |
| GET /invoices/{invoice_id}/guide | Operador | Prévia da guia |
| POST /invoices/{invoice_id}/guide/approve | Aprovador | Aprovar guia fictícia |
| GET /invoices/{invoice_id}/disputes | Operador | Contestações |
| POST /invoices/{invoice_id}/disputes | Operador | Abrir contestação |
| GET /disputes/{dispute_id} | Operador | Consultar |
| POST /disputes/{dispute_id}/review | Operador | Iniciar revisão |
| POST /disputes/{dispute_id}/decision | Aprovador | Decisão humana |
| GET /invoices/{invoice_id}/audit | Operador | Eventos relacionados |

Códigos comuns: 200 sucesso, 201 criação, 400 entrada inválida, 401 token inválido/ausente, 403 tentativa de acesso negado ao corpus, 404 recurso ausente, 409 conflito de estado ou payload, 503 indisponibilidade de serviço. Respostas RAG insufficient e conflict são resultados válidos da consulta, não erros HTTP.

## Exemplos API PowerShell

Os tokens abaixo são os padrões públicos de DEMONSTRAÇÃO LOCAL e não devem ser usados em exposição remota.

```powershell
$base = 'http://localhost:8097/api/v1'
$pub = @{Authorization='Bearer ccm-lab-local-demo'}
$op = @{Authorization='Bearer ccm-lab-operator-demo'}
$ap = @{Authorization='Bearer ccm-lab-approver-demo'}
Invoke-RestMethod "$base/areas" -Headers $pub
$body = Get-Content examples/invoice_demo.json -Raw | ConvertFrom-Json
$body.id = 'INV-DEMO-API-001'
Invoke-RestMethod "$base/invoices" -Headers $op -Method Post -ContentType 'application/json' -Body ($body | ConvertTo-Json -Depth 10)
Invoke-RestMethod "$base/cycles/2027-01/conference" -Headers $op -Method Post
$id = $body.id
Invoke-RestMethod "$base/invoices/$id/results" -Headers $op | ConvertTo-Json -Depth 12
```

```powershell
$q = @{question='Qual o teto ficticio do medicamento?';scope='FAR';as_of='2027-01-12'} | ConvertTo-Json
Invoke-RestMethod "$base/knowledge/ask" -Headers $pub -Method Post -ContentType 'application/json' -Body $q | ConvertTo-Json -Depth 12
$a = @{invoice_id=$id;question='Explique a diferenca e indique a regra aplicada.'} | ConvertTo-Json
Invoke-RestMethod "$base/agent/ask" -Headers $op -Method Post -ContentType 'application/json' -Body $a | ConvertTo-Json -Depth 12
```

```powershell
$did = 'DSP-DEMO-API-001'
$d = @{id=$did;line_id='L1';reason='Revisao ficticia do teto'} | ConvertTo-Json
Invoke-RestMethod "$base/invoices/$id/disputes" -Headers $op -Method Post -ContentType 'application/json' -Body $d
Invoke-RestMethod "$base/disputes/$did/review" -Headers $op -Method Post
$decision = @{decision='maintain_result';confirm=$true;note='Confirmacao humana ficticia'} | ConvertTo-Json
Invoke-RestMethod "$base/disputes/$did/decision" -Headers $ap -Method Post -ContentType 'application/json' -Body $decision
Invoke-RestMethod "$base/invoices/$id/guide" -Headers $op
# Executar somente se ready e total_cents=2800:
$guide = @{confirm=$true;expected_total_cents=2800;note='Aprovacao humana ficticia'} | ConvertTo-Json
Invoke-RestMethod "$base/invoices/$id/guide/approve" -Headers $ap -Method Post -ContentType 'application/json' -Body $guide
Invoke-RestMethod "$base/invoices/$id/audit" -Headers $op
```

Use IDs novos para repetir o fluxo com estados novos; reutilizar ID com payload diferente é conflito. A aprovação revalida o resultado e pode ser recusada. Não enviar informações reais.

## CLI (dentro dos containers)

```powershell
docker compose exec -T api python ingestion.py --dry-run --profile synthetic
docker compose exec -T api python embeddings.py --probe
docker compose exec -T api python retrieval.py --query "1400" --scope FAR --as-of 2027-01-12 --mode compare --top-k 3
docker compose exec -T api python rag.py --query "Qual o teto ficticio?" --scope FAR --as-of 2027-01-12
docker compose exec -T api python rag.py --query "Qual o prazo ficticio de contestacao? As fontes divergem?" --scope TEST --role analyst --as-of 2027-01-12
docker compose exec -T api python agent.py --invoice-id INV-DEMO-TEST-FAR27 --query "Explique a diferenca e a regra."
```

Analyst é uma capacidade do operador local, não uma função que possa ser solicitada pela API pública. As instruções de CLI não são uma forma de acesso de visitantes remotos.


## Catálogo de faturas e navegação (Fase 8.1A)
O menu lateral agrupa operações, inteligência artificial e qualidade/projeto. Em Faturas e filtros, informe o token de operador (local) ou de consulta (remoto), filtre por identificação da fatura/prestador, área, ciclo, estado, contestação e guia emitida. Os filtros são combinados e executados no servidor; a listagem apresenta 25 resultados por página. Os atalhos Consultar e Workflow abrem a fatura selecionada no painel correspondente.

O contador de contestações apresenta o total e o número de contestações abertas ou em revisão. Todas concluídas significa que existe pelo menos uma contestação e nenhuma está aberta/em revisão. Guia não emitida não significa que a fatura seja elegível; a avaliação de elegibilidade permanece no workflow. Nenhuma operação de escrita foi adicionada ao modo remoto.

A API GET /api/v1/invoices/catalog aceita q, area, cycle, status, dispute, guide e page, todos opcionais; combina critérios por AND e devolve items, page, page_size e has_next. A autenticação usa os mesmos tokens e privilégios de leitura que a listagem anterior. Os valores de dispute são any, active, closed, none; os de guide são issued, none. A rota anterior GET /api/v1/invoices permanece compatível com os clientes existentes.

## Representação monetária
Valores financeiros do protótipo são armazenados em cêntimos inteiros para evitar erros de arredondamento de ponto flutuante. A interface de consulta apresenta euros. Regras com percentagens ou frações monetárias adicionais exigiriam NUMERIC/Decimal e arredondamento explícito.

O menu Qualidade e projeto liga à documentação, avaliação da IA e ao repositório GitHub (requer acesso ao repositório, se privado).


## Dados mestres (Fase 8.1B)
O menu Dados mestres apresenta as cinco entidades. Utilize o token de operador no ambiente administrativo ou o token de consulta no ambiente remoto. Pesquise pelo código/nome, escolha Editar ou Novo registo. O formulário de autorização sugere áreas, prestadores e serviços através de autocomplete ligado à API, filtrando os relacionamentos pela área selecionada. Selecione os códigos sugeridos; o backend valida os dados novamente. A associação de um prestador a uma ou mais das seis áreas usa uma lista de seleção curta.

| Cadastro | Operações permitidas |
| --- | --- |
| Áreas | Consultar e editar descrição dos seis domínios existentes. |
| Prestadores | Criar, alterar nome, ativar/desativar, adicionar áreas. Não remover associações existentes. |
| Serviços | Criar, editar unidade quando não usada, ativar/desativar. Não alterar código/área. |
| Autorizações | Criar, alterar vínculos/vigência quando não usada, ativar/desativar. |
| Ciclos | Criar competência aberta e alterar estado somente em ciclo sem faturas; fechamento definitivo. |

Não existe exclusão física. As alterações são auditadas na mesma transação. Não inclua dados pessoais ou dados reais. O serviço desativado não é aceito em novas faturas; uma fatura anteriormente recebida mantém o serviço aceito. A autorização desativada é considerada inválida na futura conferência de linhas pendentes. Resultados já calculados não são refeitos. Serviços novos sem regra executável ficam em revisão manual mesmo que exista documentação RAG.

## Referência da API
Abra Qualidade e projeto > Referência da API. O explorador local usa a especificação OpenAPI 3.0.3 em /openapi.json e permite selecionar método/rota, preencher parâmetros, corpo JSON e token, e visualizar resposta HTTP. A execução de escrita exige confirmação explícita, além das permissões no servidor. No modo remoto a interface só oferece operações autorizadas (consulta e envio de tarefas de IA). A especificação pode ser importada em Swagger UI/Postman; não incluímos a biblioteca Swagger UI nem dependências externas. Os contratos de resposta de fluxos antigos são apresentados de forma resumida; os de dados mestres têm schemas explícitos.

## Biblioteca documental (Fase 8.1C)
No ambiente local, use o token operador para listar documentos e criar versões fictícias. Carregue um texto ou ficheiro Markdown, TXT ou PDF textual autorizado; processe, gere embeddings e publique. Consulte os fragmentos e use Consultar no RAG para selecionar o documento e a data de vigência. A nova versão fecha automaticamente a vigência anterior aberta. O remoto só lista versões sintéticas publicadas e permite consultas, nunca upload. Sem exclusão de documentos. Consulte README_FASE8_1C.md para o exercício Aurora.

## Demonstração guiada — Fase 8.1D
No menu lateral, escolha Iniciar demonstração. O percurso administrativo tem 15 etapas: acesso, cadastro, autorização, ciclo, upload, processamento, embeddings, publicação, RAG, nova versão, comparação temporal, conferência, agente, workflow e avaliação. Os identificadores fictícios são gerados por sessão e reutilizados nos formulários. Os botões de preparação não efetuam escritas; utilize os botões originais da aplicação e confirme as operações exigidas. O progresso é marcado pelo visitante e fica apenas em memória.
No ambiente remoto, o roteiro tem 9 etapas com exemplos iniciais de consulta. Não autoriza cadastros, upload, publicação, conferência ou decisão humana. Pode consultar o RAG ou agente através da fila assíncrona. A aplicação continua a aplicar os perfis e a auditoria existentes.
Para o roteiro administrativo, escolha uma competência aberta ou ainda inexistente (por defeito 2028-07). A conferência processa todas as linhas pendentes da competência. O manual fictício Aurora é independente das regras financeiras; o cenário utiliza a política FAR inicial. Consulte README_FASE8_1D.md para os passos e resultados esperados.
