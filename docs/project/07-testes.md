# Testes, rastreabilidade e entrevista

## Testes sem LLM

```powershell
docker compose exec -T api python tests/test_ingestion_profile.py
docker compose exec -T api python tests/acceptance_fase7_1b.py
docker compose exec -T api python tests/test_chunking.py
docker compose exec -T api python tests/test_embeddings.py
docker compose exec -T api python tests/test_rag.py
docker compose exec -T api python tests/test_agent.py
docker compose exec -T api python tests/test_workflow.py
docker compose exec -T api python tests/acceptance_fase1.py
docker compose exec -T api python tests/acceptance_fase5a.py
docker compose exec -T api python tests/acceptance_fase6.py
docker compose exec -T api python tests/acceptance_fase7.py
```

A fase 7 utiliza fixtures de aceitação 5A e 6; execute-as antes. O mock DOM pode ser executado com Node instalado no host: node tests/test_ui_mock.js. Não substitui teste visual no navegador.

## Fila de IA (7.2B)

Executar test_jobs.py, acceptance_queue.py e acceptance_fase72b.py no container api. O teste acceptance_queue.py usa uma tabela temporária e não altera as tarefas reais. Executar acceptance_fase72b.py também no container remote quando estiver ativo. Para inferência real, usar probe_async.py --kind knowledge ou --kind agent.

## Testes com LLM ou corpus histórico

```powershell
docker compose exec -T api python tests/acceptance_fase4.py
docker compose exec -T api python tests/acceptance_fase5b.py
```

Os testes de aceitação originais das fases 2 e 3 assumem corpus completo de 17 versões, 860 chunks, incluindo 490 páginas PDF. Execute-os apenas no ambiente full original. O novo teste 7.1B verifica especificamente o inventário sintético, embeddings, regras e a documentação, independentemente da presença de documentos históricos. Um clone limpo precisa mostrar zero documentos históricos. Os testes com LLM podem demorar vários minutos e resultados gerados podem variar.

## Tópicos de entrevista e demonstração

| Conceito | Explicação no projeto |
| --- | --- |
| RAG versus fine-tuning | Recuperar fontes no momento da pergunta, sem retreinar o LLM |
| Chunking versus tokenização | Dividir texto por secção/página e caracteres; tokenizer traduz texto em tokens para o modelo |
| Embedding e similaridade | Vetor denso, norma L2 e ordenação por cosseno; score não certifica verdade |
| Tool Calling | LLM propõe ferramentas; backend valida e executa, envia resultados |
| Grounding | Resposta apoiada em evidências; validações reduzem mas não eliminam alucinações |
| Data lineage | Documento → versão → chunk → citação e regras com referência |
| Idempotência | Repetir receção com mesmo payload ou conferência não duplica efeitos |
| Human-in-the-loop | Decisão humana separada do agente, confirmação explícita, registo de auditoria |
| Testes | Unitário com mocks vs integração real com banco e modelo; regressão a partir de falhas observadas |
| Git, Docker e entrega | Commit versiona código; Compose reproduz serviços; volumes preservam dados |

## Estado e próximos passos

As fases 1 a 6 e os testes subsequentes de interface, publicação, cadastros, documentos e avaliação tiveram resultados reportados pelo operador. A Fase 9.1 efetuou a auditoria técnica e corrigiu fronteiras de acesso; 9.1A removeu o preenchimento automático de tokens. O operador indicou conclusão da Fase 9.2 de clone limpo, sem anexar os logs pormenorizados. A Fase 9.3 prepara a release v1.0.0, condicionada ao gate de publicação em README_FASE9_3.md. A avaliação não demonstra qualidade universal nem que as políticas Cloudflare foram verificadas independentemente.

## Testes do roteiro 8.1D
```powershell
docker compose exec -T api python tests/acceptance_fase81d.py
docker compose --profile remote exec -T remote python tests/acceptance_fase81d.py
node tests/test_tour_ui.js
node tests/test_tour_ui.js --remote
```
As verificações HTTP validam os assets e as fronteiras de autorização, sem escrita ou chamadas ao LLM. Os testes JavaScript simulam os percursos, verificam a reutilização dos IDs, prefill e o progresso voluntário, sem chamar a API real. A validação integral no navegador e a execução real do cenário são realizadas pelo operador.
