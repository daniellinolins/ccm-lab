# Instalação e configuração

## Pré-requisitos

Windows com PowerShell e Docker Desktop em modo Linux containers, ou ambiente compatível com Docker Compose v2 e PowerShell. Git para clonar. Recomenda-se 16 GB de RAM no host, alguns GB livres para containers e modelos e acesso à Internet para descarregar imagens e dependências. No ambiente original, o LLM utilizou cerca de 2,5 GiB e a API cerca de 380 MiB em uma medição; não é uma garantia de dimensionamento. Python, PostgreSQL e Ollama são instalados nos containers.

## Clone limpo (perfil sintético)

O repositório está inicialmente privado. Um avaliador precisa receber autorização antes de clonar. Trabalhe numa pasta nova; não use este procedimento para apagar uma instalação existente.

```powershell
git clone https://github.com/daniellinolins/ccm-lab.git
cd ccm-lab
docker --version
docker compose version
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

O bypass é restrito ao processo invocado; reveja o script antes de executar. O script copia .env.example apenas se .env não existir, inicia serviços, aplica migrações, importa o corpus sintético, instala regras, indexa embeddings, descarrega Qwen e cria uma fatura fictícia. Interrompe ao primeiro erro e não apaga volumes. A opção -SkipModelPull permite saltar o download do LLM, mas não permite RAG/agente sem modelo local. O corpus sintético é suficiente: 11 versões, 47 chunks; não requer PDFs.

O projeto usa LAB_PORT=8097 por padrão. Para outra porta, edite .env antes de iniciar. Se estiver executando um segundo clone, use uma pasta com outro nome (ccm-lab-clean), copie .env.example para .env nessa pasta e configure LAB_PORT=8107 (se livre) e COMPOSE_PROJECT_NAME=ccm-lab-clean antes de executar setup.ps1. Use docker compose -p ccm-lab-clean nas verificações e para parar esse clone, sem afetar a instância original. Não use down -v.

## Ordem manual equivalente (PowerShell)

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
docker compose up -d --build --wait --wait-timeout 180 db api llm
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/003_document_ingestion.sql
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/004_embeddings.sql
docker compose exec -T api python ingestion.py --ingest --profile synthetic
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/005_conference.sql
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/006_workflow.sql
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/007_async_jobs.sql
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/008_master_data.sql
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/009_document_library.sql
docker compose exec -T api python embeddings.py --index
docker compose exec -T llm ollama pull qwen3:4b-instruct
docker compose up -d --build worker
docker compose exec -T api python tests/seed_demo.py
docker compose exec -T api python tests/acceptance_fase7_1b.py
```

Abra http://localhost:8097 e http://localhost:8097/docs. A saúde da API testa a base de dados e a extensão, mas não garante que o LLM e os embeddings já estejam disponíveis.

## Atualizar instalação existente

Extraia o pacote incremental na raiz ou faça git pull após o commit da versão. Preserve .env, docs/original e os volumes. Se o corpus, embeddings e migrações anteriores já estiverem preparados, não execute novamente o instalador de raiz.

```powershell
docker compose up -d db llm
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/007_async_jobs.sql
docker compose up -d --build api worker
docker compose exec -T api python tests/test_ingestion_profile.py
docker compose exec -T api python tests/acceptance_fase7_1b.py
```

O modo full continua a ser o padrão da ingestão e exige os seis PDFs originais exatos do manifest histórico. Para quem possui o material autorizado localmente: docker compose exec -T api python ingestion.py --ingest --profile full. A opção synthetic não apaga entradas históricas previamente ingeridas; num banco novo elas não existem. Se uma versão divergir em hash, não altere o banco para contornar a verificação: confirme os ficheiros originais e finais de linha. Nunca distribua PDFs sem autorização.

## Operação e diagnóstico

```powershell
docker compose ps
docker compose logs --tail=80 api llm
docker compose exec -T api python embeddings.py --status
docker compose exec -T llm ollama list
docker compose stop
docker compose start
```

401: confirmar o token da função e a configuração .env. 503: verificar banco, Ollama e downloads. Se a infraestrutura estiver correta mas a IA responder insufficient, consultar reason e evidências; não desativar guardrails. O primeiro carregamento pode ser lento. Não confundir stop com apagar volumes.


## Atualização de instalação existente — 8.1B
A migração 008_master_data.sql adiciona flags enabled aos serviços e autorizações; os registos existentes ficam ativos. Execute antes de reconstruir as imagens da fase 8.1B.
```powershell
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/008_master_data.sql
docker compose --profile remote up -d --build api worker remote
```
O script setup.ps1 já aplica a migração num clone novo. Não apague volumes. Se já publicou a API remota, o grant de SELECT nas tabelas existentes cobre as novas colunas; não são necessários privilégios de escrita adicionais.

## Atualização — 8.1C
Aplicar a migração 009_document_library.sql antes de reconstruir api, worker e remote. A migração preserva as fontes existentes e adiciona o estado de publicação. Consulte README_FASE8_1C.md para o cenário completo.
