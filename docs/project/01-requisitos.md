# Requisitos e contexto

CCM Lab é um laboratório independente de aprendizagem, inspirado no domínio de conferência de faturação em saúde. Não é um produto da SPMS ou do SNS, não replica o seu sistema interno e não executa pagamentos. Os prestadores, faturas, regras, prazos, valores e ciclos são fictícios.

## Matriz de correspondência com a vaga

A matriz usa a síntese recuperada do descritivo da candidatura SPMS — Especialista em SI (Desenvolvimento). Não é uma transcrição oficial nem certifica a elegibilidade do candidato. A avaliação completa de requisitos formais exige consultar o anúncio original.

| Competência ou responsabilidade | Evidência do laboratório | Como demonstrar |
| --- | --- | --- |
| Desenvolvimento e adaptação de aplicações | Flask, interface JavaScript, PostgreSQL | Receber fatura e consultar resultado |
| Programação e integração de sistemas | API REST, JSON, tokens, SQL parametrizado | GET de catálogo e POST de fatura |
| Dados, documentos, pesquisa e recuperação | Ingestão, metadados, chunking, E5, pgvector | Comparar recuperação lexical e semântica |
| Protótipo GenAI baseado em fontes autorizadas | RAG, filtros de fonte, vigência e perfil, citações | Perguntas FAR de 2026 e 2027 |
| Agentes para normas e procedimentos | Tool Calling nativo, duas ferramentas só de leitura | Explicar discrepância de uma fatura |
| Avaliar o protótipo | Testes de aceitação e de regressão; benchmark quantitativo implementado | Ausência de evidência, conflito e citação inválida |
| Formação superior e experiência mínima de 3 anos | Requisitos pessoais, fora do âmbito da implementação | CV, diplomas e experiência profissional |

## Requisitos funcionais implementados

- RF01: consultar áreas, catálogos, prestadores e autorizações.
- RF02: importar documentos sintéticos ou corpus completo local com versões e origem.
- RF03: pesquisar lexicalmente ou semanticamente com filtros antes da recuperação.
- RF04: responder perguntas com evidência, reconhecer insuficiência e divergência.
- RF05: receber faturas idempotentemente e conferir por ciclo, com valores inteiros em cêntimos.
- RF06: explicar resultados usando ferramentas autorizadas, sem alterar decisões ou montantes.
- RF07: registar contestação, revisão e decisão humana, emitir guia fictícia elegível.
- RF08: consultar auditoria, evidência, estado da fatura e resultado por interface/API.
- RF09: disponibilizar documentação e instalação apenas com documentos sintéticos.
- RF10: gerir cadastros e biblioteca de fontes fictícias, com ciclo de publicação e versões temporais.
- RF11: executar tarefas assíncronas de IA e apresentar avaliação quantitativa.
- RF12: oferecer roteiro guiado, perfil remoto de consulta e acesso à documentação e ao contrato OpenAPI.

## Requisitos não funcionais e limites

- Segurança de demonstração: tokens distintos, validação de payload e consultas parametrizadas. Não é autenticação individual nem RBAC de produção.
- Integridade: chaves, transações, restrições únicas, idempotência e versões documentais imutáveis.
- Auditabilidade: regras referenciam a versão e secção; respostas mostram citações e modelo; alterações de negócio têm eventos.
- Reprodutibilidade: Docker Compose, dependências Python fixadas e modelo de embedding revisionado; o digest LLM é reportado. Imagens com tags e modelo Ollama não são bloqueados por digest.
- Desempenho: corpus pequeno, pesquisa vetorial exata; inferência CPU pode demorar minutos.
- Limites: sem OCR, integração real com SNS, identidade individual, processamento de pagamentos ou garantia de correção normativa. Acessibilidade visual e publicação segura exigem validação operacional. O benchmark quantitativo foi executado num conjunto pequeno e específico; não certifica qualidade de produção.
