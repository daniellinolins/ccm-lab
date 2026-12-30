# Arquitetura e fluxos

O projeto usa uma aplicação Flask modular (monólito modular) com interface HTML, CSS e JavaScript na mesma origem. PostgreSQL armazena dados relacionais e vetores; Ollama serve o modelo local. Não há necessidade de microserviços adicionais para este laboratório.

![Arquitetura lógica, rede Docker interna e fluxo documental](architecture.svg)

## Componentes

| Componente | Responsabilidade |
| --- | --- |
| api/app.py | Rotas REST, autenticação por token e página web |
| api/ingestion.py | Leitura dos manifests, normalização, fragmentação, SHA-256 e persistência |
| api/embeddings.py | E5 multilingual ONNX, mean pooling com máscara, normalização L2, 384 dimensões |
| api/retrieval.py | PostgreSQL lexical/full-text e pesquisa por similaridade cosseno |
| api/rag.py | Contexto filtrado, prompt, LLM e validação de evidências |
| api/conference.py | Receção idempotente, validação e cálculo determinístico |
| api/agent.py | Orquestração do Tool Calling, ferramentas permitidas e validação |
| api/workflow.py | Contestação, aprovação, guia e auditoria |
| db/ | Esquema, seed, migrações e acesso de leitura opcional |
| docs/ | Corpus fictício, manifest histórico e documentação técnica |
| tests/ | Testes unitários, integração real e mock DOM |

## Fluxo documental e RAG

- Ingestão: manifest → Markdown por secção ou PDF por página → normalização NFC → chunks até 1200 caracteres, sobreposição 150 quando necessário.
- Persistência: metadados, SHA-256 dos bytes de origem, versão, área, perfil e intervalo de vigência. Uma mesma versão modificada é rejeitada.
- Indexação: o modelo intfloat/multilingual-e5-small codifica passagens e perguntas com prefixos distintos, vetores de dimensão 384 e norma L2 unitária.
- Recuperação: aplicar filtros de fonte, perfil, área e vigência; ordenar por relevância lexical ou similaridade cosseno. O score não é probabilidade de verdade.
- Geração: excluir cabeçalhos sem conteúdo substantivo, enviar contexto autorizado ao Qwen via Ollama, exigir JSON; validar IDs, excertos e números conforme guardrails.
- Resposta: grounded, insufficient, conflict ou denied. Erros de infraestrutura são distintos de insuficiência documental.

## Conferência e agente

![Fluxo operacional desde receção até revisão e emissão simulada](flow.svg)

O valor aprovado é calculado no backend com a quantidade multiplicada pelo menor entre valor unitário reclamado e teto versionado, se a autorização e suporte forem válidos. O agente não calcula nem decide; usa get_invoice_results e get_invoice_policy para explicar os factos e a regra. O servidor valida argumentos, ID da fatura, citações e valores; falhas resultam em abstinência.

Exemplo FAR v2.0: quantidade 2, unitário reclamado 1600, teto 1400. Reclamado 3200, apurado 2800 e diferença 400 cêntimos. A mesma data de serviço em dezembro de 2026 usa v1.0, teto 1200.

## Segurança e decisões técnicas

- A API pública permite apenas public_demo e não recebe perfil do cliente; analyst é restrito à CLI local.
- O agente tem ferramentas de leitura e não tem funções de aprovação ou alteração.
- A guia exige decisão humana explícita, total confirmado, ausência de bloqueios e validação novamente pelo servidor.
- A API está ligada a 127.0.0.1:8097 por padrão. O banco e Ollama não publicam portas por padrão.
- O ambiente atual não deve ser exposto por túnel sem a Fase 7.2. Tokens padrão estão no código da interface para demo local. Chamadas síncronas de LLM podem ultrapassar o timeout de um proxy remoto.
- O laboratório não envia documentos a serviços de LLM externos; o primeiro setup descarrega dependências e pesos de modelos.
