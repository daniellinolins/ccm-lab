# Publicação remota e fila de IA

## Arquitetura

![Publicação: API local e API remota separadas, fila PostgreSQL e worker](remote-queue.svg)

O serviço api (administração) utiliza a porta 8097 em loopback. O serviço remote (perfil Compose opcional) tem porta 8099 em loopback, modo LAB_MODE=remote fixo, token dedicado e login PostgreSQL ccm_remote. O hostname de avaliação ccm-lab.vohuprojects.com deve encaminhar exclusivamente para 8099. O hostname administrativo separado ccm-lab-admin.vohuprojects.com pode encaminhar para 8097 somente com Cloudflare Access restrito ao responsável, MFA e tokens locais fortes e distintos; se não estiver protegido, mantenha-o apenas local. A publicação pressupõe Cloudflare Access em cada hostname, autorização por e-mail e HTTPS. Não expor PostgreSQL, Ollama ou worker.

O operador local mantém as funcionalidades antigas, incluindo rotas síncronas /knowledge/ask e /agent/ask usadas nos testes anteriores. A interface local e remota usa as novas rotas de tarefas. As rotas síncronas são negadas na API remota. Não executar chamadas síncronas/CLI concorrentes com o worker se a máquina tiver poucos recursos.

## Segurança e limitações

- A API remota aceita apenas token aleatório dedicado com 32 ou mais caracteres ASCII, não os tokens de demonstração local. A interface não contém o segredo; o avaliador introduz o token fornecido pelo responsável.
- A autorização usa uma lista explícita de endpoints e métodos em LAB_MODE=remote, independente de Host, Origin ou cabeçalhos fornecidos pelo cliente. Consultas de faturas, regras, auditoria, guias e contestações são possíveis; mutações de negócio são negadas.
- O utilizador ccm_remote tem SELECT nas tabelas necessárias e SELECT/INSERT em ai_job. Não tem INSERT/UPDATE/DELETE de negócio, nem UPDATE/DELETE na fila nem SELECT nos chunks/vetores. Os workers usam a conta local existente para ler as fontes e concluir as tarefas.
- O token é partilhado pelo grupo de avaliadores; não representa identidades individuais. A autenticação individual é do Cloudflare Access. Tarefas são protegidas por um UUID aleatório não enumerável e pelo perfil/token; não há listagem remota de tarefas. Não partilhe IDs de tarefa entre utilizadores.
- A base de negócio é partilhada com o laboratório local e contém somente dados e regras fictícios. Não inserir nomes reais, dados pessoais, segredos ou documentos privados em perguntas/observações. O perfil remoto não é uma instância multi-tenant isolada.
- O worker limita a fila a três tarefas ativas, incluindo a que está em execução, e admite no máximo seis submissões remotas numa janela móvel de 10 minutos (limite global, não por visitante). A limitação não abrange chamadas síncronas locais.
- A fila guarda o payload durante o processamento e elimina-o após conclusão ou falha. Resultado e metadados são retidos até 24 horas, com limpeza pelo worker quando disponível. UUIDs e tempos podem aparecer nos logs, nunca tokens ou perguntas nos logs do worker.
- Um lock de sessão PostgreSQL mantém um único worker. FOR UPDATE SKIP LOCKED reivindica uma tarefa em transação curta. O worker marca tarefas interrompidas como failed quando reinicia; não executa novamente automaticamente. Um job na fila por mais de 60 minutos expira no próximo ciclo de manutenção. A saúde HTTP não comprova disponibilidade do worker ou LLM.
- Este é um laboratório, não uma arquitetura de produção. Para produção, seria necessário identidade por tarefa, isolamento de dados, auditoria de acessos, validação do JWT do Access no origin, quotas por identidade e supervisão de workers com failover.

## Contrato assíncrono

| Método | Endpoint | Resposta |
| --- | --- | --- |
| POST | /api/v1/jobs/knowledge | 202, id e status queued |
| POST | /api/v1/jobs/agent | 202, id e status queued |
| GET | /api/v1/jobs/{id} | 200, queued/running/succeeded/failed |
| POST | fila cheia ou limite global remoto | 429, Retry-After: 30 |

O payload usa os mesmos campos das rotas síncronas. A resposta final, em result, é a saída original do RAG ou agente, incluindo status grounded/insufficient/conflict e citações. Não confundir o estado técnico succeeded com a qualidade grounded. Erro de infraestrutura usa failed e error_code estável. Uma resposta HTTP 202 não significa trabalho concluído.

## Ativar a demonstração remota

Na instalação existente, mantenha o Access restrito ao seu e-mail durante as alterações. Primeiro aplique a migração 007 e atualize api/worker. O script setup.ps1 atualizado aplica 007 para clones novos.

```powershell
docker compose up -d db llm
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/007_async_jobs.sql
docker compose up -d --build api worker
docker compose exec -T api python tests/test_jobs.py
docker compose exec -T api python tests/acceptance_queue.py
docker compose exec -T api python tests/acceptance_fase72b.py
docker compose exec -T api python tests/probe_async.py --kind knowledge
```

Criar a conta PostgreSQL com privilégios mínimos e definir a senha interativamente. Gere segredos distintos, guarde exclusivamente em .env (ignorado no Git) e não envie o seu valor em logs ou mensagens.

```powershell
Get-Content -Raw db/remote_reader.sql | docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1
docker compose exec db psql -X -U ccm_lab -d ccm_lab
```

No psql, execute:

```sql
\password ccm_remote
\q
```

Para gerar dois valores aleatórios, execute duas vezes:

```powershell
docker compose exec -T api python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Use um valor como senha ccm_remote definida no psql e em LAB_REMOTE_DB_PASSWORD; outro como LAB_REMOTE_TOKEN. No .env, acrescente sem duplicar variáveis:

```dotenv
LAB_REMOTE_PORT=8099
LAB_REMOTE_DB_PASSWORD=SEU_SEGREDO_POSTGRESQL
LAB_REMOTE_TOKEN=SEU_TOKEN_ALEATORIO_DISTINTO
```

Substitua os placeholders. Não modifique as credenciais locais já existentes.

```powershell
docker compose --profile remote up -d --build remote
docker compose --profile remote ps
docker compose --profile remote exec -T remote python tests/acceptance_fase72b.py
docker compose --profile remote exec -T remote python tests/probe_async.py --kind agent
Invoke-RestMethod http://127.0.0.1:8099/health
```

O resultado da saúde remota deve mostrar mode=remote. Teste a interface http://localhost:8099 introduzindo o token de consulta. Os campos administrativos e controlos de edição estão ocultos; os tokens são sempre introduzidos manualmente.

Após validar, configure as regras específicas do CCM Lab no config.yml do túnel (admin opcional e protegido):

```yaml
  - hostname: ccm-lab.vohuprojects.com
    service: http://127.0.0.1:8099
  - hostname: ccm-lab-admin.vohuprojects.com
    service: http://127.0.0.1:8097
```

Valide ingress e reinicie o serviço cloudflared conforme instalação atual. A regra final http_status:404 permanece por último; as demais regras e DNS não mudam. Reiniciar o túnel poderá interromper brevemente os outros sites.

Verifique em janela privada que o Access bloqueia /, /docs, /evaluation, /health e /api/v1/invoices sem sessão em ambos os hostnames. Confirme que uma identidade de avaliador não acede ao hostname administrativo. Autentique-se, confira mode=remote em /health, introduza o token remoto e teste uma consulta RAG e uma do agente. Não convide avaliadores antes dessa validação. Caso precise retirar a demo, pare o serviço remote e mantenha Access; não encaminhe avaliadores para a porta 8097. Para retirar também o acesso administrativo externo, remova ou desative a regra correspondente.

```powershell
docker compose --profile remote stop remote
```

## Inspeção administrativa e diagnóstico

```powershell
docker compose logs --tail=80 worker
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -c "SELECT id,kind,status,created_at,started_at,finished_at,error_code FROM ai_job ORDER BY created_at DESC LIMIT 20;"
```

O intervalo started_at - created_at mede espera na fila, finished_at - started_at mede processamento. A avaliação de recuperação e respostas é descrita na secção 09; os tempos apresentados nela não incluem a fila. Não envie outputs que contenham segredos. Se o worker falhar, examine os logs e reinicie; não remova volumes e não execute UPDATE manual nos jobs.
