# Fase 8.1D — Demonstração guiada

Percurso integrado na barra lateral da aplicação, sem bibliotecas externas, novas APIs, nova migração, novo modelo ou reindexação. Reutiliza os formulários e a autenticação de 8.1B e 8.1C. Não é um agente de IA adicional: o guia é um roteiro determinístico; as consultas RAG e o agente financeiro continuam a usar o LLM real.

## 1. Atualização
Extraia o ZIP sobre a raiz do projeto existente depois de validar a 8.1C. Não substitua .env, não apague volumes e não execute down -v.
```powershell
docker compose --profile remote up -d --build api worker remote
docker compose --profile remote ps
docker compose exec -T api python tests/acceptance_fase81d.py
docker compose --profile remote exec -T remote python tests/acceptance_fase81d.py
```
Se não usar o perfil remote, execute docker compose up -d --build api worker. Os testes HTTP não alteram dados nem chamam o LLM. Testes do roteiro com Node.js no Windows (se instalado):
```powershell
node tests/test_tour_ui.js
node tests/test_tour_ui.js --remote
node tests/test_ui_mock.js
node tests/test_ui_mock.js --remote
```
Atualize a página com Ctrl+F5 se aparecer a interface antiga.

## 2. Percurso completo — localhost:8097
1. Abra Demonstração guiada na barra lateral. Escolha uma competência mensal aberta ou ainda inexistente (por defeito 2028-07). Inicie.
2. Introduza os tokens correspondentes ao .env. O botão de tokens de demo apenas funciona com os valores padrão.
3. Use o botão de preparação em cada passo. O guia preenche os formulários ou consulta as entidades; não submete alterações nem pedidos ao LLM. Continue pelo botão original de cada funcionalidade.
4. Ao concluir uma etapa, clique Marcar como explorada e Seguinte. Pode desmarcar, voltar, saltar ou selecionar diretamente uma etapa. Explore mesmo se o modelo se abstiver; a marcação é declaração do visitante, não teste de aceitação.

| Etapa | Ação e evidência |
|---|---|
| 1 — Acesso | Tokens e segregação de funções |
| 2 — Prestador | Criar prestador FAR fictício; serviço existente DEMO-MED-01 |
| 3 — Autorização | Associar o novo prestador ao serviço e inserir vigência |
| 4 — Ciclo | Criar ou reutilizar a competência aberta selecionada |
| 5 — Upload | Carregar Aurora 1.0 com o código AURORA-VERDE |
| 6 — Processamento | Visualizar fragmentos, secções e estado Processado |
| 7 — Embeddings | Gerar vetores E5 de 384 dimensões; estado Indexado |
| 8 — Publicação | Confirmar explicitamente e observar estado Publicado |
| 9 — RAG | Consultar o documento específico na vigência de 2028 |
| 10 — Versionamento | Criar versão 2.0 com AURORA-AZUL, processar, indexar, publicar |
| 11 — Comparação | Executar a mesma pergunta em 2028 e 2029 |
| 12 — Fatura | Receber JSON com os novos prestador e autorização; conferir ciclo |
| 13 — Agente | Verificar Tool Calling, valores determinísticos e citação LAB-FAR |
| 14 — Workflow | Contestação, revisão, decisão humana, guia simulada e auditoria |
| 15 — Avaliação | Explorar relatórios, documentação e OpenAPI |

O roteiro gera um sufixo único por sessão e mantém os mesmos IDs ao preparar prestador, autorização, documento e fatura. A versão 2.0 usa o ID da v1. A competência escolhida rege a data da prestação e autorização. As versões Aurora têm datas fixas 2028/2029 independentes da competência financeira. O prestador e autorização novos usam o serviço e a política FAR inicial (1400 cêntimos); o documento Aurora não cria nem altera política de remuneração. Se o ciclo escolhido estiver fechado ou em revisão, selecione outro ao iniciar novo roteiro; não tente reabrir um ciclo encerrado. Conferir ciclo processa **todas** as linhas pendentes desse ciclo, não apenas a fatura do roteiro.

Resultados esperados: AURORA-VERDE na versão 1.0 e AURORA-AZUL na versão 2.0, se as respostas forem fundamentadas. Fatura: 3200 cêntimos reclamados, 2800 apurados e 400 de diferença se as condições estiverem satisfeitas. Se houver abstenção, conflito, falta de autorização ou revisão necessária, o guia não mascara o estado nem desbloqueia a guia.

## 3. Percurso remoto — localhost:8099 ou ccm-lab.vohuprojects.com
O guia oferece 9 etapas de consulta. Usa o token remoto dedicado, dados mestres existentes, LAB-FAR 1.0 e 2.0, fatura inicial INV-DEMO-TEST-FAR27 e filtro de contestações. O visitante pode executar consultas RAG e agente, mas não cadastrar, carregar, publicar, conferir, contestar ou aprovar. Para demonstrar os novos dados preparados no modo administrativo, navegue pelos menus Biblioteca documental e Faturas e filtros e procure os IDs copiados antes de sair do roteiro. Não partilhe tokens administrativos com avaliadores. A separação continua a ser imposta pela API, não apenas pela UI.

Na demonstração remota, o LLM local pode demorar minutos; as tarefas mantêm o fluxo assíncrono existente. Se não houver faturas com contestação, consulte a situação da fatura inicial. A avaliação é a última execução do benchmark, não mede automaticamente os documentos acabados de carregar.

## 4. Progresso e segurança
- A lista de etapas, os identificadores temporários e as marcações são apenas em memória da página. Atualizar a página ou sair apaga o progresso, mas não elimina os dados já gravados. Anote os IDs no painel Identificadores do cenário antes de sair.
- Limpar tokens também encerra o roteiro. O assistente não guarda tokens, não cria endpoints nem contorna a confirmação de publicação ou aprovação.
- Ao regressar a uma etapa na mesma sessão, um ID já existente é consultado, não recriado automaticamente. Se repetir a receção com o mesmo payload, a API aplica a idempotência original.
- Use localhost para as operações administrativas potencialmente demoradas. Apenas conteúdo fictício autorizado. Documentos publicados ficam acessíveis a avaliadores com token remoto.
- Marcar como explorada não é evidência automática; verifique os resultados e cite o que realmente observou.

## 5. Git
```powershell
git status
git add .
git commit -m "feat: assistente de demonstracao guiada (fase 8.1D)"
git push
```
