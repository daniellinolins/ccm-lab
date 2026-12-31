# Changelog

## Fase 9.3 — preparação da v1.0.0
- README de entrega, notas de release, página de demonstração e checklist Git/Access.
- Sem alterações a runtime, privilégios ou esquema. Publicação depende da validação do operador.

## Fase 9.2 — instalação independente
- Procedimento de clone limpo em projeto Compose, porta e volumes separados.
- Operador indicou conclusão; logs detalhados não fornecidos nesta revisão.

## Fase 9.1A — preenchimento manual de tokens
- Remove o botão de tokens de demo e o preenchimento automático nas interfaces.
- Atualiza roteiro, documentação e testes; sem alterações de API, configuração ou base de dados.

## Fase 9.1 — auditoria técnica (validação operacional pendente)
- Bloqueia novas contestações pós-guia, preserva retries idempotentes e restringe recuperação de regras a versões publicadas.
- Corrige aceitação do corpus original, restringe HTML do outro modo e acrescenta cabeçalhos e testes de configuração. Sem migração.
- Relatório de achados e gate Cloudflare em README_FASE9_1.md.

## Fase 8.1D — demonstração guiada (percurso administrativo explorado pelo operador; validação integral pendente)
- Roteiro lateral com 15 etapas administrativas e 9 etapas remotas, prefill coerente, navegação e progresso voluntário.
- Sem endpoints, migrações, escrita automática ou novos privilégios. Testes JS e aceitação HTTP.

## Fase 8.1C — biblioteca documental (validada pelo operador)
- Upload fictício, visualização de chunks, geração de embeddings, publicação e versionamento temporal.
- Filtro opcional de documento no RAG; remoto apenas leitura de fontes sintéticas publicadas.
- Migração 009, OpenAPI e documentação atualizados.

## Fase 8.1B — cadastros e OpenAPI (validada pelo operador)
- Dados mestres: cinco entidades, pesquisa/paginação, formulários, autocomplete, controlo de relações e auditoria.
- Migração 008 com flags de serviço/autorização; áreas continuam fixas, documentos e regras financeiras não são alterados por CRUD.
- OpenAPI 3.0.3 e explorador nativo. Acesso remoto de leitura, sem novos privilégios de escrita.

## Fase 8.1A — navegação, catálogo e gráficos (validada pelo operador)
- Menu agrupado, link GitHub, catálogo paginado de faturas com filtros e indicadores de contestações/guias.
- Gráficos de avaliação derivados dos relatórios existentes, sem alterar a avaliação nem as permissões de escrita.
- Testes de UI simulados e nova aceitação HTTP de consulta, sem LLM ou alterações SQL.

## Fase 8 — avaliação (validada pelo operador)
- Benchmark sintético versionado: retrieval textual e semântico, RAG, conflito, abstenção, acesso e Tool Calling.
- Relatórios locais e página de avaliação somente de leitura, com métricas e latências reais; nenhuma alteração no motor financeiro ou nas migrações.
- Atualização da documentação para os hostnames separados. Saúde e abertura das duas URLs reportadas pelo operador; políticas de Access não verificadas independentemente.

## Fase 7.2B — validada pelo operador (inclui correção 7.2B1)
- Fila PostgreSQL, worker único, polling, limites globais e recuperação sem retry automático.
- API remota separada em loopback 8099, token dedicado e role SQL de privilégios mínimos.
- Testes de fila, fronteiras de acesso e probes de inferência.

## Fase 7.2A — túnel configurado pelo operador
- Cloudflare Tunnel no subdomínio ccm-lab.vohuprojects.com.

## Fase 7.1B — validada pelo operador
- Documentação Markdown e página /docs integrada, diagramas SVG e manual.
- Perfil de ingestão synthetic explícito; modo full permanece padrão.
- Bootstrap ordenado, fatura de demonstração e testes sintéticos independentes.
- Acesso opcional psql/DBeaver em loopback, role ccm_reader.
- Sem alterações destrutivas ou exposição remota.

## Fase 7.1A — Git
- Preparação para versionamento Git: exclusões, atributos e documentação inicial.

## Fase 7 — entregue, validação do operador pendente
- Interface local, conferência, RAG, agente e revisão/guias.
- Novas consultas GET de faturas, contestações e auditoria.

## Fase 6 — validada
- Workflow determinístico, contestação e aprovação humana separada.
- Guias simuladas, auditoria, idempotência e bloqueio de guias parciais.

## Fases 5A e 5B — validadas
- Conferência financeira determinística e regras versionadas.
- Agente com Tool Calling nativo, citações e verificação de valores.
- Correção de falsos positivos do guardrail, reproduzidos em regressão.

## Fases 1 a 4 — validadas
- API REST, PostgreSQL, Docker, ingestão, chunking, embeddings, pgvector,
  recuperação documental, RAG, geração estruturada e guardrails.

## Fase 0
- Especificação, esquema inicial e corpus sintético.

O histórico acima documenta o desenvolvimento que precedeu a criação
do Git. Não representa commits ou releases que já existiam no repositório.
