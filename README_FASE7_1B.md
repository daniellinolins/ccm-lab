# Fase 7.1B — Atualização incremental

Extrair o ZIP na raiz ccm-lab. Não substituir .env nem remover os PDFs ou volumes locais.

Na instalação existente das fases anteriores:
```powershell
docker compose up -d --build api
docker compose exec -T api python tests/test_ingestion_profile.py
docker compose exec -T api python tests/acceptance_fase7_1b.py
docker compose exec -T api python tests/acceptance_fase5a.py
docker compose exec -T api python tests/acceptance_fase6.py
docker compose exec -T api python tests/acceptance_fase7.py
```
Aceder a http://localhost:8097/docs e testar a navegação a partir da interface. Revisar a documentação e diagramas. Se INV-DEMO-TEST-FAR27 ainda não existir, executar docker compose exec -T api python tests/seed_demo.py antes da aceitação 7.1B.

A etapa de DBeaver é opcional: seguir docs/project/06-base-dados.md. O instalador scripts/setup.ps1 destina-se ao clone limpo; não é necessário no ambiente completo já preparado.

## Commit após validação

```powershell
git status --short
git add -- .env.example README.md README_GIT.md CHANGELOG.md README_FASE7_1B.md api/app.py api/ingestion.py api/static/index.html api/static/style.css docs/project scripts db/reader.sql compose.db-access.yml tests/test_ingestion_profile.py tests/acceptance_fase7_1b.py tests/seed_demo.py
git diff --cached --stat
git diff --cached --check
git commit -m "docs: add project documentation and synthetic setup"
git push
```

Rever conteúdo e novos ficheiros antes de commit, sem .env, segredos ou documentos originais. O gitignore não retira ficheiros já rastreados.

## Clone de validação

Em pasta distinta, mantendo a instalação original:
```powershell
cd ..
git clone https://github.com/daniellinolins/ccm-lab.git ccm-lab-clean
cd ccm-lab-clean
# Este nome separa os volumes dos do projeto original.
$env:COMPOSE_PROJECT_NAME = 'ccm-lab-clean'
Copy-Item .env.example .env
(Get-Content .env) -replace '^LAB_PORT=8097$', 'LAB_PORT=8098' | Set-Content -Encoding ascii .env
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
docker compose exec -T api python embeddings.py --status
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT source_type,count(*) FROM document GROUP BY source_type;"
```

Esperado: 47 chunks indexados, 10 documentos sintéticos (11 versões), zero históricos. Abra http://localhost:8098/docs. Faça stop no clone depois do teste, mantendo COMPOSE_PROJECT_NAME no terminal do clone. Antes de regressar ao projeto original, remova essa variável (Remove-Item Env:COMPOSE_PROJECT_NAME). Não utilize down -v. A validação de clone exige descarregar pesos e poderá ser demorada; se recursos estiverem apertados, pare a instalação original antes do teste.

## Limites
Foi mantida a separação original dos perfis API/CLI. Não há mudança na lógica financeira, no agente ou no RAG. O novo perfil synthetic é seleção de corpus de ingestão, não controlo de acesso. Não foi feita publicação remota nem exposição do banco. A validação completa Docker e PowerShell depende do ambiente do operador.
