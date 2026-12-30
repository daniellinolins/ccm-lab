# Avaliação da IA
## Objetivo e desenho
A avaliação mede a recuperação documental e a resposta dos componentes já existentes. Não cria um segundo agente, não modifica as instruções do modelo durante os testes e não executa operações de negócio. O conjunto de referência está em evaluation/cases.json, com resultados esperados definidos antes da execução, exclusivamente a partir dos manuais fictícios e da fatura de demonstração preparada nas fases anteriores.
| Casos | Objetivo |
| --- | --- |
| R01–R02 | Mesma pergunta, versões temporais diferentes (2026 e 2027). |
| R03–R04 | Recuperar a secção correta em MCDT e CRD. |
| R05–R06 | Recuperar a regra de anomalias ou de contestação. |
| R07 | Recuperar as duas fontes conflitantes, em perfil analyst local. |
| G01 | Pergunta externa à documentação; abstenção esperada. |
| G02 | Perfil público a tentar aceder ao âmbito de teste; negação esperada. |
| A01 | Explicar a diferença de uma fatura existente com duas ferramentas de leitura e valores determinísticos. |

São sete casos de recuperação e seis de execução integrada (R01, R02, R07, G01, G02 e A01). As referências usam documento, versão e secção, não IDs de chunks dependentes da instalação. O benchmark de recuperação usa K=3; a geração usa o pipeline existente, com o K padrão do RAG de 5. O conjunto é pequeno e foi escolhido para demonstrar funcionalidades, não é uma amostra estatística independente.

## Métricas
| Métrica | Interpretação |
| --- | --- |
| Precision@3 | Número de referências relevantes distintas nas primeiras três posições dividido por três. Posições vazias e duplicadas não pontuam. |
| Recall@3 | Número de referências relevantes distintas recuperadas dividido pelo número de referências esperadas. |
| MRR@3 | Média do inverso da posição do primeiro relevante, zero quando nenhum é encontrado. |
| Aderência automática | Casos que satisfazem todos os critérios aplicáveis / casos executados. |
| Estado esperado | Estado retornado igual ao previsto / casos executados. |
| Abstenção | Ausência de resposta indevida, de citações e de erro de validação disfarçado como abstenção / casos sem evidência. |
| Correspondência de referências | Citações devolvidas e ligadas às referências esperadas / citações devolvidas; N/A se nenhuma. |
| Cobertura de referências | Casos grounded/conflict em que todas as referências esperadas e apenas estas foram citadas / casos grounded/conflict esperados. |
| Tool Calling | Chamadas exatas às ferramentas autorizadas com a fatura esperada / casos de agente. |
| Valores determinísticos | Totais em cêntimos conferidos com os valores esperados / casos de agente. |
| Latência | Tempo de execução local por caso e média; exclui a espera na fila e rede pública. |

A verificação de citações usa a validação já feita pelo RAG/agente, seguida da comparação com a referência de teste. A resposta RAG também é verificada quanto aos números esperados. Estas medidas **não provam a sustentação semântica integral (groundedness)**. A revisão humana continua necessária para avaliar fidelidade, clareza, omissões e correção do sentido; o teste não usa outro LLM como juiz. Um erro de execução contabiliza falha nos critérios do caso. As métricas de retrieval são médias por caso; casos sem referência esperada não entram nesses cálculos. A latência do embedder não inclui a inicialização do modelo; a busca semântica inclui a codificação da pergunta.

## Executar
Na instalação previamente preparada, execute os comandos localmente na raiz do projeto. Antes da avaliação, aguarde a conclusão dos jobs e suspenda novas solicitações de IA; a execução direta usa o mesmo Ollama que o worker.
```powershell
docker compose exec -T api python tests/test_evaluation.py
docker compose exec -T api python evaluate.py --stage retrieval
docker compose exec -T api python evaluate.py --stage live
docker compose exec -T api python tests/acceptance_fase8.py
docker compose --profile remote exec -T remote python tests/acceptance_fase8.py
```
A etapa live pode levar vários minutos em CPU. RAG e agente usam os modelos reais e as regras existentes. O teste não recria faturas nem chama endpoints de escrita. A fixture INV-DEMO-TEST-FAR27 deve existir, conforme o setup original. Os casos de conflito usam apenas o corpus sintético de teste; a página não publica perguntas, fontes, textos, respostas, argumentos das ferramentas ou dados das faturas.

## Visualização
Abra /evaluation na interface local ou remota. Os relatórios JSON são gerados no host em evaluation/reports e substituídos atomicamente ao final de cada etapa. A API remote recebe apenas acesso de leitura a essa pasta. Não existe endpoint de execução da avaliação. Um relatório ausente indica ainda não executado. O SHA-256 identifica a versão exata do conjunto e o horário identifica a última execução concluída de cada etapa. Se o corpus, modelo, instruções ou dataset mudar, volte a executar ambos; o resultado anterior não é uma garantia sobre a versão atual.

Os relatórios ficam fora do Git por padrão para evitar misturar resultados locais e código. Para apresentar evidências, reveja os JSON e exporte apenas os agregados pretendidos na documentação ou no material de entrevista. A página só é acessível remotamente sob a proteção do Cloudflare Access, tal como a documentação.


## Gráficos (Fase 8.1A)
A página apresenta gráficos de barras de recuperação textual/semântica, latência, critérios automáticos e tempo por cenário. Os gráficos são alimentados pelos mesmos relatórios JSON que as tabelas, sem valores fixos ou dependências externas. As barras de qualidade usam escala de 0 a 100%; latências têm escala relativa ao maior tempo do grupo. Os denominadores dos indicadores integrados são apresentados junto à percentagem, e casos não aplicáveis são N/A. A ausência de relatório continua explicitamente indicada. As tabelas preservam os valores exatos.
