# CCM Lab — Conferência financeira simulada e agentes de IA

Laboratório independente de aprendizagem e demonstração técnica, desenvolvido para explorar competências de desenvolvimento de sistemas, engenharia de dados, pesquisa documental, integração e inteligência artificial generativa. Não é um produto da SPMS ou do SNS. Todos os dados e regras de negócio são fictícios; não há pagamentos reais.

## Tecnologias

Python/Flask, PostgreSQL/pgvector, embeddings multilingual-e5-small, Ollama/Qwen3, JavaScript/HTML/CSS e Docker Compose.

## Instalação autónoma (Windows PowerShell)

O repositório inicialmente privado requer autorização para clonar. Numa pasta nova, com Git e Docker Desktop/Linux containers:

```powershell
git clone https://github.com/daniellinolins/ccm-lab.git
cd ccm-lab
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

O script usa somente o corpus sintético, copia .env.example se necessário, aplica as migrações na ordem correta, indexa embeddings, descarrega o modelo local e prepara a fatura fictícia. Não apaga volumes. Consulte [instalação e diagnóstico](docs/project/04-instalacao.md) para detalhes, procedimento manual e utilização de outra porta. A validação Docker em clone limpo ainda deve ser executada pelo operador.

- Interface: http://localhost:8097
- Documentação: http://localhost:8097/docs
- Saúde da API: http://localhost:8097/health

Na instalação **já preparada**, aplique a migração 007 e atualize api e worker conforme [Fase 7.2B](README_FASE7_2B.md). Preserve .env, volumes e PDFs locais autorizados. Perfil synthetic não remove documentos históricos.

## Documentação técnica e manual

| Secção | Conteúdo |
| --- | --- |
| [Requisitos e contexto](docs/project/01-requisitos.md) | Matriz com a síntese da vaga SPMS e requisitos funcionais |
| [Arquitetura e fluxos](docs/project/02-arquitetura.md) | Componentes, RAG, agente e workflow |
| [Modelo de dados](docs/project/03-modelo-dados.md) | MER, chaves primárias, estrangeiras e integridade |
| [Instalação](docs/project/04-instalacao.md) | Clone, dependências, configuração, bootstrap e diagnóstico |
| [Manual](docs/project/05-manual.md) | UI, API REST e CLI |
| [Base de dados](docs/project/06-base-dados.md) | psql e DBeaver opcional com utilizador leitor |
| [Publicação remota e fila de IA](docs/project/08-publicacao.md) | Access, serviço de consulta, jobs e worker |
| [Avaliação da IA](docs/project/09-avaliacao.md) | Benchmark de recuperação, RAG, agente e latência |
| [Testes e entrevista](docs/project/07-testes.md) | Aceitação, regressões e conceitos fundamentais |

A documentação Markdown é a fonte editável. A página web estática é gerada com `python scripts/build_docs.py` (Python 3 stdlib, apenas para manutenção da documentação; não necessário para executar a aplicação). Os diagramas SVG são gerados a partir dos DOT em docs/project/diagrams com Graphviz (opcional para manutenção).

Consulte também [histórico das fases](CHANGELOG.md) e [Git](README_GIT.md). O historial de Git começa na versão consolidada, sem commits retroativos.

## Estado

Fases 1 a 6 passaram nos testes reportados pelo operador. Fase 7 entregue, validação visual no ambiente do operador pendente. Fase 7.1B entregue e testada pelo operador. Fase 7.2A: túnel configurado pelo operador. Fase 7.2B: fila assíncrona e API remota de consulta testadas pelo operador; hostnames e health checks reportados OK. Fase 8: benchmark validado com execução real pelo operador. Consulte README_FASE8.md.

## Segurança

Não inclua credenciais reais, PDFs originais, dumps ou modelos no repositório. Os valores padrão são exclusivos da demo local e não devem ser ativados em publicação remota. Não exponha a API, PostgreSQL ou Ollama diretamente na Internet. O hostname de avaliação aponta exclusivamente para 8099 e permanece protegido por Cloudflare Access. O hostname administrativo separado, se necessário, aponta para 8097 apenas com Access restrito ao responsável, MFA e tokens fortes distintos. Caso contrário mantenha 8097 apenas local. A API remota aceita exclusivamente o token dedicado.

## Avaliação da IA

Após instalar a Fase 8, execute `docker compose exec -T api python evaluate.py --stage retrieval` e, sem jobs de IA concorrentes, `docker compose exec -T api python evaluate.py --stage live`. Consulte os resultados em http://localhost:8097/evaluation ou no hostname de avaliação protegido.


## Navegação e catálogo de faturas (Fase 8.1A)
A interface agrupa as operações existentes num menu hierárquico e inclui o catálogo paginado de faturas com filtros, indicadores de contestação e guia, link ao GitHub e gráficos na avaliação da IA. Não é necessário reindexar documentos, repetir os testes do LLM ou aplicar migrações para esta fase. Consulte README_FASE8_1A.md.


## Fase 8.1B — Gestão de dados mestres
Cadastros de áreas fixas, prestadores, serviços, autorizações e ciclos com autocomplete e API REST, auditoria, ativação/desativação onde aplicável. Migração 008 obrigatória para instalações existentes; consulte README_FASE8_1B.md. Explorador OpenAPI em /api-reference e contrato em /openapi.json, sem serviços externos. Nenhuma escrita de dados mestres é permitida em modo remote.

## Fase 8.1C — Biblioteca documental
Upload de fontes fictícias, processamento, embeddings, publicação, histórico de versões e RAG direcionado. Migração 009 obrigatória. Consulte [README_FASE8_1C.md](README_FASE8_1C.md).

## Fase 8.1D — Demonstração guiada
Percurso integrado de 15 etapas no ambiente administrativo e 9 no remoto de consulta. O guia utiliza as operações existentes, prepara dados fictícios relacionados, explica os conceitos e mantém as confirmações humanas. Progresso em memória e marcado pelo visitante. Sem migração adicional. Consulte [README_FASE8_1D.md](README_FASE8_1D.md).

## Fase 9.1 — Auditoria técnica
Consulte [README_FASE9_1.md](README_FASE9_1.md) para os achados, as correções, os testes e o gate de publicação. Sem migração de dados.
