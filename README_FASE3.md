# CCM Lab — Fase 3: embeddings e pesquisa semântica

Entrega incremental para a Fase 2 aprovada. Não há LLM gerador, agentes nem infraestrutura adicional. Os dois containers persistem; o cache do modelo é um novo volume. Os documentos e consultas são processados localmente pelo CPU; o único acesso externo desta etapa é o download de dependências e dos artefactos públicos do modelo.

## 1. Instalação

Descompacte na raiz ccm-lab. Substitua docker-compose.yml, api/Dockerfile e api/requirements.txt; os restantes são ficheiros novos. Mantenha .env, documentos, schema, migrações anteriores e volume ccm_data.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
docker compose exec -T db psql -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/004_embeddings.sql
```

Não execute down -v. A migração incremental cria chunk_embedding, sem modificar os 860 fragmentos existentes.

## 2. Modelo e verificação antes da indexação

```powershell
docker compose exec -T api python embeddings.py --probe
```

Modelo público intfloat/multilingual-e5-small (384 dimensões), artefactos ONNX FP32 e tokenizer na revisão ccc66d3bcd826f577e26b9a4072cc5fe3a7ad6a3. CPU, 2 threads, batches de 8. O primeiro probe descarrega aproximadamente 487 MB (modelo 470 MB e tokenizer 17 MB), além de dependências na construção da imagem. O cache model_cache é persistente. O download requer acesso a huggingface.co e à CDN indicada pelo Hugging Face; não requer chave de API para este modelo público. Depois de descarregar ambos, o código tenta o cache local antes de aceder à rede novamente.

O probe deve mostrar dimensions=384, norm próxima de 1, tokens/windows e os cinco primeiros números do vetor. Os números não são probabilidades nem têm significado individual óbvio.

Referências:
- https://huggingface.co/intfloat/multilingual-e5-small
- https://huggingface.co/intfloat/multilingual-e5-small/tree/ccc66d3bcd826f577e26b9a4072cc5fe3a7ad6a3/onnx

## 3. Gerar embeddings

```powershell
docker compose exec -T api python embeddings.py --index
docker compose exec -T api python embeddings.py --status
```

O primeiro processamento pode levar minutos ou mais conforme CPU/RAM. A gravação é por lotes de oito, com atualização de progresso. Se interromper, execute --index novamente; apenas os chunks sem embedding atual são processados. Não apague a base. Esperado total_chunks=860, embedded=860 e missing=0.

Repita --index e espere pending=0, unchanged=860. O modelo e sua revisão, hash do conteúdo, número de tokens e janelas são registados por chunk. A tokenização considera o limite de 512 tokens incluindo prefixo e marcadores especiais. Quando um chunk é maior, divide em janelas de tokens sem eliminar conteúdo, normaliza vetores de cada janela e agrega por quantidade de tokens. Este é um compromisso didático para manter os chunks da Fase 2; o ideal em aplicações reais é calibrar chunking por tokenizer e testar qualidade. O número efetivo de janelas é reportado.

## 4. Comparar pesquisa lexical e semântica

```powershell
docker compose exec -T api python retrieval.py --query "qual o teto ficticio do medicamento" --scope FAR --as-of 2027-01-12 --mode compare --top-k 3
```

Keyword: PostgreSQL full-text search com stemming português, AND entre termos de plainto_tsquery. Semantic: vetor da pergunta, mesma família/revisão; ranking por similaridade cosseno. Scores lexicais e semânticos têm escalas diferentes e não devem ser comparados numericamente. Não são probabilidades de uma resposta correta.

Experimente também:
```powershell
docker compose exec -T api python retrieval.py --query "1400" --scope FAR --as-of 2027-01-12 --mode keyword --top-k 3
docker compose exec -T api python retrieval.py --query "qual o teto ficticio do medicamento" --scope FAR --as-of 2026-12-10 --mode semantic --top-k 3
docker compose exec -T api python retrieval.py --query "quais os documentos necessarios para faturacao" --scope FAR --source historical --role analyst --mode semantic --top-k 3
```

A versão fictícia 2026 deve ser 1.0; a versão fictícia 2027 deve ser 2.0. No histórico, a vigência é desconhecida; só é consultado com seleção histórica explícita e perfil analista. A pesquisa por área é exata por padrão (use --include-common para acrescentar ALL). O perfil é um parâmetro de SIMULAÇÃO do operador local, não uma autenticação de utilizador. Não foi exposto endpoint HTTP para recuperação. TEST e LAB-REV nunca são devolvidos no perfil público.

Cada resultado inclui chunk_id, documento, versão, área, perfil, tipo de fonte, localização (página física ou seção), conteúdo e score. Nenhuma resposta é gerada pelo modelo E5.

## 5. Consultar SQL e testar

```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT model_id, count(*), min(vector_dims(embedding)) AS dim, max(token_count) AS max_tokens, count(*) FILTER (WHERE window_count>1) AS multiwindow FROM chunk_embedding GROUP BY model_id;"
docker compose exec -T api python tests/test_embeddings.py
docker compose exec -T api python tests/acceptance_fase3.py
docker compose exec -T api python tests/test_chunking.py
docker compose exec -T api python tests/acceptance_fase2.py
docker compose exec -T api python tests/acceptance_fase1.py
```

Esperado: 6 unitários novos + 8 integração novos + 22 regressão = 36 testes. Os de integração testam inferência real, dimensões, cobertura, hashes, similaridade de um vetor com ele próprio, filtros de área, vigência, origem, perfil, e pesquisa lexical. Estes testes não comprovam relevância semântica generalizada; a inspeção manual permite começar uma avaliação com perguntas representativas.

## 6. Conceitos e decisões

- Embedding: representação numérica densa de texto baseada num modelo pré-treinado.
- Tokenizer: transforma texto em IDs de tokens; caracteres não são tokens.
- E5: prefixos query: e passage: para recuperação assimétrica, mesmo em português.
- Mean pooling: média das representações de tokens, excluindo padding; L2 normalization: transforma o vetor em norma 1.
- Similaridade cosseno = 1 - distância cosseno; operador pgvector <=>. Pontuações mais altas indicam maior proximidade no espaço vetorial, não certeza.
- Exact nearest-neighbor search (KNN): ordena por similaridade; 860 chunks dispensam índices aproximados nesta fase. HNSW e IVFFlat são opções de escala que requerem avaliação de desempenho e recall. Não confundir armazenamento pgvector com uso de ANN.
- Filtragem por metadados: fonte, área, perfil e vigência restringem candidatos antes do ranking. Histórico não confunde fontes fictícias.
- Idempotência e versionamento: modelo + chunk + hash do conteúdo.
- Pesquisa híbrida: a comparação mostra dois rankings separados; não é ainda uma fusão híbrida (RRF, reranking etc.).
- Recuperação não é geração. A fase seguinte reúne evidências, prompt e LLM para gerar respostas fundamentadas com citações.

## 7. Validação e limites

A sintaxe, YAML e seis testes unitários (pooling, norma, dimensão, janelas, filtros) foram verificados no ambiente de criação. Não há ONNX Runtime, Docker nem PostgreSQL disponíveis nesse ambiente para executar o download e inferência real ou testes de integração; o --probe será a primeira validação no Windows. Se falhar, envie o erro exato e não avance para a indexação. Se o computador tiver pouca RAM, reduza EMBEDDING_THREADS para 1; não substitua o modelo sem nova estratégia de versionamento.
