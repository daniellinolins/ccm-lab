# Fase 7.2B — Fila PostgreSQL, worker e demonstração remota de consulta

Extrair o pacote na raiz do CCM Lab. Preservar .env, PDFs e volumes. Não usar down -v. Manter o Cloudflare Access restrito ao seu e-mail durante a validação. Duas APIs da mesma aplicação: api local 8097 (operações completas), remote 8099 (consultas e tarefas, token e login PostgreSQL dedicados). O túnel só deve apontar para 8099 após validar a API remota.

## 1. Atualização local

```powershell
docker compose up -d db llm
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/007_async_jobs.sql
docker compose up -d --build api worker
docker compose ps
docker compose logs --tail=40 worker
docker compose exec -T api python tests/test_jobs.py
docker compose exec -T api python tests/acceptance_queue.py
docker compose exec -T api python tests/acceptance_fase72b.py
docker compose exec -T api python tests/acceptance_fase5a.py
docker compose exec -T api python tests/acceptance_fase6.py
docker compose exec -T api python tests/acceptance_fase7.py
```

Esperado: 8 unitários, 4 integração de fila (tabela TEMP), 6 de autorização e DB. Testes anteriores preservados. A API e o worker não precisam de novos modelos; reutilizam o Ollama e cache E5. Teste o RAG assíncrono (inferencia real, potencialmente minutos):

```powershell
docker compose exec -T api python tests/probe_async.py --kind knowledge
docker compose exec -T api python tests/probe_async.py --kind agent
```

O POST retorna HTTP 202 rapidamente; o probe consulta até o estado terminal. Com uma pergunta conhecida, espera-se grounded e citações. A geração não é determinística e pode abster-se. Não repetir automaticamente em caso de falha. A interface local mostra o UUID e o estado durante a espera.

## 2. Ativar remote opcional

Siga [Publicação remota](docs/project/08-publicacao.md) ou http://localhost:8097/docs. Execute primeiro o SQL de privilégios mínimos e defina a senha ccm_remote via psql; configure LAB_REMOTE_DB_PASSWORD e LAB_REMOTE_TOKEN distintos em .env. Não publicar os valores no Git. Não reutilizar tokens locais.

```powershell
docker compose --profile remote up -d --build remote
docker compose --profile remote exec -T remote python tests/acceptance_fase72b.py
docker compose --profile remote exec -T remote python tests/probe_async.py --kind agent
Invoke-RestMethod http://127.0.0.1:8099/health
```

Teste http://localhost:8099, introduza token remoto, confirme que não aparecem controles de escrita. Com Access ativo exclusivamente para si, altere a regra ccm-lab.vohuprojects.com no config.yml para service: http://127.0.0.1:8099. Não alterar outros hostnames, DNS ou UUID. Validar YAML, reiniciar cloudflared e verificar /health (mode=remote) pela sessão autenticada. Em janela sem autenticação, todas as rotas devem ficar protegidas. Não expor a API local 8097. O reinício do túnel pode afetar brevemente os outros sites.

## 3. Git (após aprovação dos testes)

```powershell
git status
git add -- .env.example README.md README_FASE7_2B.md CHANGELOG.md docker-compose.yml api/app.py api/Dockerfile api/jobs.py api/worker.py api/static docs/project scripts/setup.ps1 db/migrations/007_async_jobs.sql db/remote_reader.sql tests/test_jobs.py tests/test_ui_mock.js tests/acceptance_queue.py tests/acceptance_fase72b.py tests/probe_async.py
git diff --cached --stat
git diff --cached --check
git commit -m "feat: add async AI jobs and read-only remote demo"
git push
```

Não inclua .env, credenciais Cloudflare, PDFs originais ou dumps.

## Notas de implementação

Uma fila global de três tarefas ativas, seis submissões remotas por 10 minutos, worker único via lock PostgreSQL. Rejeição HTTP 429. Resultados retidos até 24h, sem reexecução automática. O perfil remoto não permite as rotas síncronas nem operações administrativas. Os testes síncronos locais continuam compatíveis. O token remoto é partilhado, o Access controla as identidades; a proteção por perfil e UUID não é autorização por identidade. A base contém apenas dados fictícios e é partilhada com o operador. Não é arquitetura de produção. Validação real de Docker, banco, LLM e publicação externa a cargo do operador; não foi executada no ambiente de criação do pacote.
