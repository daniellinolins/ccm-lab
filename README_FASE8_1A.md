# Fase 8.1A — Interface, navegação e avaliação
Atualização incremental para a Fase 8 já validada. Mantém o Docker Compose existente, as credenciais, os dados, documentos, modelos, motor financeiro, fila e relatórios JSON. Não contém migrações nem novas dependências. Preserve .env, volumes e PDFs; nunca execute docker compose down -v.

## Instalar (PowerShell)
Extraia o ZIP diretamente na raiz do projeto, substituindo os arquivos correspondentes.
```powershell
docker compose --profile remote up -d --build api worker remote
docker compose --profile remote ps
docker compose exec -T api python tests/acceptance_fase81a.py
docker compose --profile remote exec -T remote python tests/acceptance_fase81a.py
docker compose exec -T api python tests/acceptance_fase8.py
docker compose --profile remote exec -T remote python tests/acceptance_fase8.py
```
São seis novos testes de aceitação por ambiente. Os testes da fase 8 são regressões rápidas (quatro por ambiente). Não executam o modelo nem modificam faturas.

Se Node.js estiver instalado no host, também pode executar:
```powershell
node tests/test_ui_mock.js
node tests/test_ui_mock.js --remote
node tests/test_evaluation_ui.js
```

## Cenário visual
1. Abra http://localhost:8097 ou o domínio administrativo protegido; informe o token de operador.
2. Em Operações > Faturas e filtros, pesquise com todos os filtros vazios.
3. Selecione FAR e o ciclo 2027-01, depois Pesquisar. Combine com estado Validada.
4. Filtre Com contestação; confira total e número de contestações ativas. Em seguida escolha Abertas/em revisão ou Todas concluídas. Um resultado vazio é válido se a base não tiver casos compatíveis.
5. Selecione uma fatura e clique Workflow. Verifique a lista de contestações e a situação da guia. Clique Consultar no catálogo para abrir linhas e totais.
6. Filtre Guia emitida para encontrar guias já geradas. Não emitida apenas indica ausência de emissão; elegibilidade é apresentada no detalhe.
7. Teste Anterior/Seguinte se houver mais de 25 resultados e Limpar filtros.
8. Abra Qualidade e projeto > Avaliação da IA; verifique gráficos e tabelas com os dados da Fase 8. Não há necessidade de repetir o benchmark. Se relatórios não existirem, a página informa isso.
9. Abra Documentação e GitHub. Se o repositório for privado, o avaliador precisará de permissão.
10. Repita no hostname de avaliação; confirme que não há operações de escrita disponíveis. Nenhuma permissão remota de escrita foi adicionada. Access deve continuar restrito a identidades autorizadas em cada hostname.

## Commit
```bash
git status
git add .
git diff --cached --stat
git commit -m "feat: add invoice catalog filters and evaluation charts"
git push
```
Confira antes que .env, PDFs e relatórios locais não estão incluídos.

## Limites e próximos passos
A entrega implementa navegação das atuais funcionalidades e catálogo de leitura. CRUDs de dados mestres, OpenAPI/Swagger, biblioteca e upload documental, versionamento pela interface, assistente e sandbox de escrita serão entregues incrementalmente nas próximas fases. Não há menus vazios ou atalhos fictícios para funcionalidades ainda não implementadas.
