# Fase 8 — Avaliação de RAG, recuperação documental e agente
## Aplicação sobre a Fase 7.2B1
Extraia na raiz do projeto, substituindo os arquivos do pacote. Preserve .env, PDFs originais, volumes, configurações do túnel e sua configuração Git. O pacote atualiza .gitignore; se realizou personalizações, preserve-as ao integrar as novas duas regras. Não há migração SQL nesta fase. Não use docker compose down -v.

Execute em PowerShell:
```powershell
docker compose --profile remote up -d --build api worker remote
docker compose --profile remote ps
docker compose exec -T api python tests/test_evaluation.py
docker compose exec -T api python evaluate.py --stage retrieval
docker compose exec -T api python tests/acceptance_fase8.py
docker compose --profile remote exec -T remote python tests/acceptance_fase8.py
```
Se não usa serviço remote, omita o perfil e o serviço remote e execute apenas os testes api. A página /evaluation deverá mostrar sete casos de recuperação e dois métodos (ou uma mensagem de ausência no relatório live).

## Execução real de RAG e agente
Antes de executar, aguarde a conclusão de jobs da IA e evite novas chamadas pela interface. Não interrompa trabalhos ativos. Pode verificar os jobs com:
```powershell
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -c "SELECT status, count(*) FROM ai_job WHERE status IN ('queued','running') GROUP BY status;"
```
Quando não houver trabalhos ativos, suspenda temporariamente o acesso de terceiros à demo ou peça que não façam consultas. O worker pode ficar ocioso.
```powershell
docker compose exec -T api python evaluate.py --stage live
docker compose exec -T api python tests/acceptance_fase8.py
docker compose --profile remote exec -T remote python tests/acceptance_fase8.py
```
A etapa live contém seis casos (cinco podem usar IA; G02 é negado antes de consultar o modelo). A execução depende da CPU, pode levar vários minutos e não sintetiza resultados. Se houver FAIL, não altere os critérios para obter verde: envie o output para diagnóstico. A aceitação HTTP verifica publicação e estrutura, não exige que a qualidade medida seja 100%.

## Validação visual
- Abra http://localhost:8097/evaluation e o menu Avaliação da IA.
- Abra https://ccm-lab.vohuprojects.com/evaluation com sessão de avaliador autorizada; espere os mesmos relatórios e nenhuma operação de escrita.
- Abra https://ccm-lab-admin.vohuprojects.com/evaluation apenas com a sua identidade administrativa. Confirme a negação do acesso administrativo ao avaliador e o bloqueio de ambos sem uma sessão Access autorizada.
- Confirme os health checks; compare o horário e SHA-256 dos relatórios.
- Reabra os cenários anteriores para confirmar ausência de regressão.
- Guarde o resultado de forma local; os relatórios gerados estão excluídos do Git por padrão.

```bash
git status --short
git diff --stat
git add .
git diff --cached --stat
git commit -m "feat: add reproducible AI evaluation benchmark"
git push
```
Antes de git add confirme que .env, PDFs e relatórios não estão listados. Confira também as regras existentes de segurança.

Mais detalhes em docs/project/09-avaliacao.md. Relatórios contêm apenas agregados, IDs dos testes, estados, tempos, versões de modelo/prompt e verificações booleanas; não há respostas ou citações brutas.
