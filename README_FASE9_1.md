# Fase 9.1 — Auditoria técnica e correções de pré-entrega

Data: 31/12/2026. Base: ZIP consolidado enviado pelo operador (Fase 8.1D), não reconstrução de entregas anteriores. Escopo: inspeção de código, configuração, testes, documentação e integridade do pacote. Não é um pentest, certificação de segurança, validação clínica ou auditoria de produção.

SHA-256 do ZIP recebido: d2c445a707c445a9d09b11b3ebf8d0bb2b9c4ca56a19f8b9d497ccb81d881259

## 1. Parecer executivo

**Apto para prosseguir à validação final como laboratório fictício, condicionado à validação de exposição e testes de integração.** A separação da IA e do motor financeiro, a recuperação documental autorizada, as confirmações humanas, a fila e os testes são pontos fortes. Não usar em produção ou com dados reais. Não presumir que o hostname administrativo está protegido apenas porque existe um túnel.

No ZIP original: 122 testes Python e sete execuções de suites JavaScript passaram. Na versão ajustada: 125 testes Python e sete execuções de suites JavaScript passaram; Python e JavaScript compilam. A integração Docker/PostgreSQL/pgvector/LLM, versões efetivamente instaladas e Cloudflare não puderam ser executadas ou verificadas neste ambiente. Testes anteriores do operador são evidência histórica, não uma nova execução desta auditoria.

### Achados priorizados

| ID | Prioridade | Achado e evidência | Estado |
|---|---|---|---|
| A01 | Alta | docker-compose.yml e app.py admitem valores de demo conhecidos; app.js também os contém intencionalmente. O hostname admin foi configurado anteriormente, mas o Access, MFA e os tokens efetivos não foram verificados. Se admin estiver público com defaults, um visitante pode usar as operações de escrita. | Validação operacional obrigatória; check_release_config.py |
| A02 | Média | workflow.create_dispute anteriormente não impedia nova contestação quando a linha já estava associada a uma guia emitida. Isso contradiz o fluxo sem reversão. | Corrigido em código; regressão HTTP por executar |
| A03 | Média | Verificador rag.verify comprova ID e texto da citação e números presentes, mas não se a afirmação decorre da citação. Reproduzido com código fictício VERDE citado e resposta AZUL: status grounded. A expressão grounded significa verificações de proveniência, não verdade nem correção semântica integral. Inclui limitação semelhante em agent.verify. | Risco residual explícito; avaliação humana obrigatória; não falsear garantia |
| A04 | Média | tests/acceptance_fase7_1b.py contava todos os sintéticos; a biblioteca gera novos sintéticos e tornava a aceitação de referência inválida após uploads. | Corrigido: exclui versões geridas por library_upload apenas nas contagens de referência |
| A05 | Média | As consultas específicas de regra em conference.py e agent.py não verificavam publication_state. Hoje rules apontam apenas ao corpus original e não há API para criar regras; defesa adicional torna o filtro coerente. | Corrigido, sem alterar regras existentes |
| A06 | Média | remote_reader.sql concede SELECT e INSERT de tabela em ai_job. A aplicação limita owner_scope e estado, mas login SQL comprometido permite acesso a linhas de outros perfis e inserir estados/payload fora do fluxo. Não se demonstrou alcance desse login por HTTP. | Risco residual no modelo de confiança; RLS e funções de admissão/quotas restritas seriam melhoria pré-produção |
| A07 | Média | Todos os avaliadores compartilham um token, base fictícia e quota de fila; um UUID não é autorização individual. A fila de três tarefas e seis submissões remotas por dez minutos pode atrasar toda a demo. As rotas síncronas locais não passam pela fila. | Limitação documentada; limitar convidados e não executar benchmarks pesados em simultâneo |
| A08 | Baixa | O Flask servia ambas as páginas HTML por /static; isto permitia abrir a UI do outro modo, embora as rotas continuassem protegidas pelo backend. | Bloqueada página estática do outro modo; adicionados Referrer-Policy e X-Frame-Options |
| A09 | Baixa | exec.ps1 está versionado, apesar de /exec.ps1 no .gitignore. O conteúdo inspecionado é um diagnóstico, não contém valores de credenciais, mas não é funcionalidade necessária. | Recomenda-se git rm --cached -- exec.ps1 (preserva cópia local) |
| A10 | Média | Requirements fixa versões diretas, mas não todo o ambiente transitivo; imagens Python/pgvector com tags móveis, modelo LLM por tag, sem scanner de dependências executado nesta auditoria. | Fase 9.2: validar clone, versão/digest e inventário de dependências; sem afirmação de ausência de CVEs |
| A11 | Média | Upload PDF tem limites de tamanho/páginas/chunks, mas parser não é sandbox, sem antivírus/OCR. Um marker de ficção não demonstra autorização jurídica nem ausência de dados pessoais. | Somente documentos confiáveis e fictícios, administração local |
| A12 | Baixa | Consulta /health mede banco, pgvector e áreas, não disponibilidade real do modelo ou worker. Relatórios de avaliação são snapshots do benchmark, não monitorização contínua. | Validar worker e filas antes da demonstração; sem alterar health contratado |
| A13 | Baixa | O cadastro pode desativar serviço após receção; conferência verifica prestador/autorização atuais e existência da regra, mas não revalida o estado enabled do serviço. Política de vigência/desativação não definida para este caso. | Não alterar arbitrariamente regra de negócio; evitar desativar serviços durante demo |
| A14 | Baixa | Conta ccm_lab é proprietário/superutilizador inicial do container PostgreSQL, API local e worker compartilham-na; logs de auditoria são modificáveis pelo dono. | Aceitável apenas no laboratório; em produção papéis separados, auditoria append-only, backups e segregação |
| A15 | Baixa | Não há CI, teste real de carga, scanner de segurança, nem teste integral automatizado no navegador. | Não atribuir cobertura que não foi medida; validação operacional em 9.2 |

### Evidências positivas

- API remota: lista explícita de endpoints/métodos, autenticação por token dedicado, sem escrita de negócio; login sem acesso direto a chunks, vetores e bytes originais. A biblioteca remota utiliza views limitadas a fontes sintéticas publicadas. Sem exposição de DB/Ollama nas portas do compose padrão. SQL parametrizado nas consultas revisadas e nomes dinâmicos de tabelas/colunas limitados por mapeamentos.
- RAG: filtro de área, perfil, fonte, publicação, data e documento no retrieval; E5 pinado por revisão, 384 dimensões, normalização L2, embeddings com hash, referências recuperadas da DB. O modelo não consulta fontes externas.
- Agente: duas ferramentas de leitura, validação de toda a chamada antes de executar, ID de fatura fixo, limite de rondas, citações de regras registadas. Fatos financeiros devolvidos pela API. A validação textual é guardrail, não prova semântica.
- Negócio: centavos inteiros, cálculo determinístico, FKs, unicidade de resultados, idempotência via hash, bloqueios transacionais, guias com confirmação do total e revisão explícita, auditoria. Não há conectividade de pagamento.
- UI: textContent na renderização de dados revisada; sem innerHTML/eval/localStorage observados nos JS. CSP, tokens em memória, separação de perfis. O roteiro não executa escrita automaticamente.
- ZIP: .env real, PDFs, dumps, pesos de modelos e relatórios locais não encontrados no arquivo enviado. .env.example e tokens de demo são exemplos conhecidos intencionais. Não se inspecionou histórico Git, nem ficheiros fora do ZIP.

## 2. Atualização corretiva (sem migração)

Extraia o pacote incremental na raiz do CCM Lab. Preserve .env, bancos e caches. As alterações não modificam registros existentes ou regras legais.
```powershell
docker compose --profile remote up -d --build api worker remote
docker compose --profile remote ps
docker compose exec -T api python tests/acceptance_fase91.py
docker compose --profile remote exec -T remote python tests/acceptance_fase91.py
docker compose exec -T api python tests/acceptance_fase7_1b.py
docker compose exec -T api python tests/acceptance_fase6.py
docker compose exec -T api python tests/test_release_config.py
docker compose --profile remote exec -T remote python tests/check_release_config.py
```
A aceitação 9.1 local tem um skip (teste específico do remoto); remoto executa quatro testes. Aceitação 7.1B verifica corpus original mesmo após uploads. Aceitação 6 utiliza fixtures de teste e persiste faturas/guias fictícias; não invoca LLM. Não execute se o ciclo 2027-01 estiver fechado. Teste 9.1 e verificador de configuração são leitura/diagnóstico, não alteram dados.
Caso o hostname administrativo esteja exposto, execute:
```powershell
docker compose exec -T api python tests/check_release_config.py --exposed-admin
```
Se indicar REVER, não use/administre a partir do hostname externo até corrigir. O verificador avalia propriedades mínimas de configuração e não imprime segredos, mas não mede entropia nem confirma Access. Para administração exclusivamente local, faça o teste sem --exposed-admin.

## 3. Gate obrigatório antes de enviar o endereço

- Recomendação mais simples: desligar apenas o hostname administrativo no túnel (mantendo 8097 local e os outros projetos intactos). Não desligar o túnel inteiro. Se precisar administração remota, Access separado com allow exclusivo do responsável, MFA via política/IdP e tokens fortes gerados localmente. Nunca entregar token admin ao avaliador.
- Se já expôs o admin com valores de demo, rodar os tokens públicos/operador/aprovador para segredos distintos (32+ caracteres aleatórios), atualizar .env e recriar api. A partir da Fase 9.1A, o botão foi removido; preencher manualmente. Não colar os valores no chat/Git. Não trocar DB_PASSWORD do volume existente só editando .env; a senha original deve ser alterada pelo PostgreSQL se necessário, em procedimento separado.
- No Cloudflare, confirmar aplicações Access distintas por hostname, sem política Bypass não intencional. Validar numa janela anónima (sem sessão) que /, /docs, /health e /api-reference exigem autenticação. Autenticar uma identidade avaliadora e verificar que o hostname admin continua negado. Validar o JWT no cloudflared através de Protect with Access para aplicações protegidas, com AUD apropriado, ou no origin; não confiar apenas em estar atrás do tunnel.
- Confirmar que /health no host do avaliador indica mode=remote após acesso autorizado e que o token remoto funciona; não encaminhar para 8097.
- Verificar que não há outra regra de tunnel que exponha PostgreSQL, Ollama ou porta administrativa.
- Não ativar configuração de Access de toda a conta só para este projeto, pois impactaria os outros hostnames.
- Confirmar worker ativo, modelo presente, fila sem tarefas antigas e respostas assíncronas reais. A latência medida na etapa 8 foi média ~179 s em seis casos, não SLA.
- Usar git status e verificar ausência de .env, PDFs e secrets; considerar revogar segredos se houve commit anterior.

Referências oficiais consultadas:
- https://developers.cloudflare.com/tunnel/reference/origin-parameters/ (Access settings / Protect with Access).
- https://developers.cloudflare.com/cloudflare-one/access-controls/access-settings/require-access-protection/ (deny-by-default e impacto de configuração de conta).
- https://developers.cloudflare.com/cloudflare-one/access-controls/applications/http-apps/authorization-cookie/application-token/ (validação do JWT no origin ou cloudflared).

Para identificar guias anteriormente emitidas com contestação ainda aberta, apenas leitura:
```powershell
docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -c "SELECT g.guide_id,d.id,d.status FROM guide_result g JOIN dispute d ON d.result_id=g.result_id WHERE d.status IN ('open','review') OR d.human_decision='review_required';"
```
Se houver linhas, não apague nem altere automaticamente. Envie apenas IDs fictícios e estados para avaliarmos. A correção previne novas ocorrências; não reescreve históricos.

## 4. Atualizar Git

```powershell
git status
git rm --cached -- exec.ps1
git add .
git diff --cached --stat
git diff --cached --check
git commit -m "fix: auditoria tecnica e protecoes de pre-entrega (fase 9.1)"
git push
```
git rm --cached mantém o ficheiro local. Se já não estiver versionado, ignore o comando. Não executar down -v. Após validação, fase 9.2: clone limpo com nome de projeto/portas/volumes isolados, sem afetar a instância publicada.

## 5. Como explicar a decisão na entrevista

O objetivo foi apresentar um protótipo simples e verificável: LLM para explicações e referência documental; nenhuma autoridade financeira. A segurança em produção exigiria autenticação individual, isolamento por utilizador/tenant, RLS, serviços não privilegiados, verificação semântica/avaliação contínua, testes de carga, observabilidade e revisão formal. A execução real da avaliação anterior obteve 6/6 casos automáticos aprovados, recall semântico 1,0 nos sete casos de retrieval; amostra muito pequena e específica, não generaliza para todo o universo de perguntas.

Nota posterior (Fase 9.1A): o preenchimento automático de tokens referido no achado A01 foi removido do JavaScript. Os exemplos de configuração local permanecem; as recomendações de tokens fortes e Cloudflare Access continuam válidas.
