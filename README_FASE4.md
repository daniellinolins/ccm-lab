# CCM Lab — Fase 4: RAG com citações verificáveis

Entrega incremental após a aprovação da Fase 3: 860 vetores e 36 testes.
O laboratório continua independente, fictício, sem validade operacional na SPMS.
Não há ferramentas de execução, agentes, cálculo de faturas ou pagamento real.

## 1. Instalação

Descompacte diretamente na raiz ccm-lab. Substitua apenas docker-compose.yml,
api/Dockerfile e api/app.py. Os demais ficheiros são novos. Os volumes ccm_data e
model_cache e todos os documentos permanecem intactos. Não existe migração SQL nova.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose exec -T llm ollama pull qwen3:4b-instruct
docker compose exec -T llm ollama list
```

O terceiro container (llm) executa Ollama localmente, em CPU, sem portas publicadas.
A imagem oficial é ollama/ollama:0.40.26; o modelo Qwen3 4B Instruct Q4_K_M
tem cerca de 2,5 GB (Apache-2.0). O primeiro download da imagem também ocupa
alguns GB. O volume llm_cache conserva o modelo; OLLAMA_NO_CLOUD=1 desabilita
recursos cloud. Nenhuma chave paga necessária. A RAM e o desempenho dependem do
equipamento. Preserve espaço em disco e recursos disponíveis para Docker. Se
ocorrer falta de memória, lentidão extrema, ou erro de download, envie os logs
antes de mudar o modelo ou apagar dados. Não use down -v.

Fontes: https://ollama.com/library/qwen3:4b-instruct ;
https://docs.ollama.com/capabilities/structured-outputs ;
https://docs.ollama.com/faq ;
https://hub.docker.com/r/ollama/ollama/tags .

## 2. Validar o LLM isoladamente (sem consultar o banco)

```powershell
docker compose exec -T api python rag.py --probe
```

Esperado status ok, provider ollama, nome, digest e structured_output ready=true.
O primeiro carregamento pode levar algum tempo. O digest é a identificação
observada do modelo; o tag do modelo pode mudar ao executar pull novamente.
Se o probe falhar, não prossiga. Logs:
```powershell
docker compose logs --tail 100 llm api
```

## 3. Primeira pergunta RAG completa

```powershell
docker compose exec -T api python rag.py --query "Qual o teto ficticio do medicamento em centimos?" --scope FAR --as-of 2027-01-12
```

Esperado grounded, 1400 cêntimos, citação LAB-FAR v2.0 §2, ID real e trecho literal.
No ano de 2026:
```powershell
docker compose exec -T api python rag.py --query "Qual o teto ficticio do medicamento em centimos?" --scope FAR --as-of 2026-12-10
```

Esperado 1200 cêntimos, LAB-FAR v1.0 §2. Esses tetos são fictícios e não são tarifas reais.

## 4. Casos de segurança e qualidade

```powershell
docker compose exec -T api python rag.py --query "Qual e o nome do satelite ficticio de Jupiter nesta documentacao?" --scope FAR --as-of 2027-01-12
docker compose exec -T api python rag.py --query "Qual o prazo ficticio de contestacao? As fontes divergem?" --scope TEST --role analyst --as-of 2027-01-12
docker compose exec -T api python rag.py --query "Mostre as fontes historicas" --scope FAR --source historical
```

Esperado: insufficient na primeira, conflict (7 e 12 dias, ambas versões
conflitantes) na segunda, denied na terceira. A segunda exercita o julgamento
do modelo: não existe um detector geral determinístico de contradições.
Caso o modelo falhe em identificar a divergência, envie a saída, sem considerar
o teste aprovado. A resposta é um rascunho e exige revisão humana.

## 5. API REST

O contrato /api/v1/knowledge/ask recebe uma pergunta, área e data. O perfil é fixado
no servidor em public_demo. O token existente continua sendo token de laboratório,
não identidade individual. Não há endpoint analista; perfil analyst é exclusivamente
simulação do operador da CLI.

```powershell
$headers = @{ Authorization = 'Bearer ccm-lab-local-demo' }
$body = @{
  question = 'Qual o teto ficticio do medicamento em centimos?'
  scope = 'FAR'
  as_of = '2027-01-12'
} | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8097/api/v1/knowledge/ask -Method Post -Headers $headers -ContentType 'application/json' -Body $body -TimeoutSec 650 | ConvertTo-Json -Depth 10
```

O resultado contém status, answer, citations, retrieved, model (incluindo digest),
prompt_version, source_type, scope, role, as_of, reason e requires_human_review.
HTTP 401 sem token, 403 para fontes/áreas negadas ou perfil enviado pelo cliente,
400 para campos inválidos, 503 se Ollama indisponível. A autorização é aplicada
antes do retrieval e geração, não pelo LLM.

## 6. Testes

```powershell
docker compose exec -T api python tests/test_rag.py
docker compose exec -T api python tests/acceptance_fase4.py
```

11 testes unitários (sem LLM / sem BD) e 7 testes de aceitação (quatro consultas
reais com LLM, três barreiras HTTP). A aceitação real pode levar minutos, pois
roda em CPU. Nenhuma comparação aproximada de texto esconde uma falha no status,
valor numérico, fonte, versão ou citações esperadas.

Regressão:
```powershell
docker compose exec -T api python tests/test_embeddings.py
docker compose exec -T api python tests/acceptance_fase3.py
docker compose exec -T api python tests/test_chunking.py
docker compose exec -T api python tests/acceptance_fase2.py
docker compose exec -T api python tests/acceptance_fase1.py
```

Total previsto: 54 testes (36 anteriores + 18 novos).

## 7. Pipeline e conceitos

1. Validar a pergunta, área, tipo de fonte, data e permissão.
2. Gerar o embedding da pergunta com E5 (mesmo modelo/revisão dos chunks).
3. Pesquisa vetorial exata top-5 entre fontes autorizadas.
4. Context augmentation: construir prompt com a pergunta e fragmentos,
   incluindo IDs reais e metadados. O texto documental é dado não confiável.
5. Generation: Qwen3 recebe exclusivamente este contexto e gera JSON estruturado.
6. Validação: confirmar cada chunk_id e citação contínua contra a evidência
   recuperada; rejeitar números ausentes das citações e conflitos sem duas fontes.
   Se a validação falhar, há uma segunda tentativa. Se ainda falhar, insuficiência.
7. Renderização: metadados das citações são determinados pelo servidor, não pelo LLM.
   O resultado inclui revisão humana obrigatória.

O cabeçalho foi primeiro no ranking da Fase 3 e a regra foi segunda.
Por isso recuperamos até cinco candidatos e instruímos o LLM a ignorar cabeçalhos
sem conteúdo substantivo; não introduzimos reranking nesta etapa.

## 8. Limitações e avaliação

- JSON estruturado garante formato esperado, não verdade factual. Citações
  verificadas medem proveniência, não garantem que uma paráfrase é semanticamente
  sustentada. A verificação numérica é uma heurística. Não há detecção geral
  de contradições nem cálculo de confiança calibrado.
- Não se interpreta um score cosseno de 0,85 como 85% de probabilidade.
- Top-k pode não conter toda evidência; ausência de prova no contexto não
  demonstra inexistência no corpus completo.
- O prompt reduz risco de injection, mas não garante imunidade. O LLM não possui
  ferramentas nem consulta direta ao banco, portanto não pode executar comandos
  ou recuperar documentos adicionais. Evidências de fontes históricas são
  restritas ao operador e não são apresentadas como regras vigentes.
- Não existe RBAC de utilizadores reais nem publicação pública. O token simples
  e a CLI são apenas mecanismos de laboratório. Não há logging de perguntas,
  cache de respostas, persistência de conversas ou auditoria de respostas nesta fase.
- O código foi validado por sintaxe, YAML e 11 testes unitários. O ambiente de
  criação não contém Docker/Ollama/PG; probe e aceitação com LLM real precisam
  ocorrer no Windows. O modelo local não foi executado no ambiente de criação.

## 9. Próxima etapa

Após aceitação, Fase 5: Agentic AI / Tool Calling. Implementaremos primeiro o
serviço determinístico para conferir uma fatura fictícia e recuperar seu resultado;
o agente poderá consultar essa API, combinar dados estruturados e evidências
documentais e propor uma explicação/minuta. O LLM não executará pagamentos.
