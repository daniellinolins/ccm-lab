# CCM Lab — Conferência financeira simulada e agentes de IA

**Versão de entrega proposta: v1.0.0** · Autor: Daniel Lino Lins

Laboratório independente de desenvolvimento de sistemas, engenharia de dados, integração de APIs e IA generativa, inspirado no domínio da conferência de faturação em saúde. Desenvolvido como demonstração técnica para a candidatura a Especialista em SI (Desenvolvimento).

Não é um produto da SPMS ou do SNS, nem reproduz um sistema interno. Os dados operacionais, regras, valores e documentos normativos da demonstração são fictícios. Não há pagamentos reais.

## Experimentar

- [Demonstração de consulta](https://ccm-lab.vohuprojects.com/) — acesso mediante autorização do responsável e token dedicado.
- [Documentação técnica](https://ccm-lab.vohuprojects.com/docs) · [API](https://ccm-lab.vohuprojects.com/api-reference) · [Avaliação](https://ccm-lab.vohuprojects.com/evaluation) — mesmos requisitos de acesso.
- [Repositório GitHub](https://github.com/daniellinolins/ccm-lab) — enquanto privado, requer uma conta autorizada.

A opção **Demonstração guiada** na interface apresenta o percurso adequado ao perfil. O modo remoto permite consultas e submissão de tarefas de IA, mas não permite alterações de negócio. O modo administrativo local permite cadastros, gestão documental, conferência, contestação e aprovação explícita.

## O que demonstra

| Capacidade | Implementação |
| --- | --- |
| Desenvolvimento e integração | Python/Flask, REST, OpenAPI, interface JavaScript, PostgreSQL, validação e idempotência |
| Engenharia de dados | Ingestão de Markdown/PDF, versões, metadados, chunking, E5/pgvector |
| IA generativa com fontes | RAG local, pesquisa lexical e semântica, filtros de acesso e vigência, citações verificadas, abstenção e conflito |
| Agentes | Tool Calling nativo com ferramentas de leitura, validação de argumentos e resultados |
| Processo de negócio | Conferência determinística em cêntimos, contestação, decisão humana, guia fictícia e auditoria |
| Operação | Docker Compose, fila assíncrona PostgreSQL, worker, perfis de acesso, testes e avaliação |

## Arquitetura

![Arquitetura do laboratório](docs/project/architecture.svg)

A aplicação não delega decisões financeiras ao modelo generativo. O PostgreSQL e o motor de regras calculam os montantes; o LLM explica os resultados com fontes. A API valida a autorização, o worker processa tarefas assíncronas e o Ollama executa o Qwen3 localmente. Atualizar a base documental significa ingerir, fragmentar, gerar embeddings e publicar uma nova versão — não treinar novamente o LLM.

## Instalação autónoma (Windows PowerShell)

Pré-requisitos: Git, Docker Desktop em modo Linux containers, Docker Compose v2, PowerShell, internet para os downloads e espaço em disco. Recomenda-se 16 GB de RAM no host. Não é necessário instalar Python, PostgreSQL ou Ollama no host.

Numa pasta nova:

```powershell
git clone https://github.com/daniellinolins/ccm-lab.git
cd ccm-lab
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\setup.ps1
```

O script copia .env.example se necessário, prepara a base e as migrações 003–009, importa o corpus sintético, indexa embeddings, descarrega o modelo local, inicia o worker, cria a fatura fictícia e executa verificações. Não remove volumes. Reveja o script antes de o executar.

- Interface: http://localhost:8097
- Documentação: http://localhost:8097/docs
- API: http://localhost:8097/api-reference
- Saúde da API: http://localhost:8097/health

Introduza manualmente os tokens do próprio .env nos campos correspondentes. Os valores padrão são exclusivos da instalação local não exposta. Para executar em paralelo com outra instância, siga o procedimento de isolamento na [instalação](docs/project/04-instalacao.md). Para atualizar uma instalação existente, não execute novamente o bootstrap sem necessidade: preserve a configuração e os volumes.

O clone não necessita dos PDFs históricos: usa os 11 manuais/versões sintéticos (47 chunks, embeddings de 384 dimensões). Os seis PDFs históricos foram ingeridos e indexados na instalação original para testes locais autorizados de recuperação; não fundamentam as regras financeiras fictícias nem as respostas públicas da demonstração. Não são distribuídos no Git.

## Percurso rápido

1. Abra a demonstração guiada e consulte o catálogo de faturas.
2. Escolha INV-DEMO-TEST-FAR27 e confira os valores: 32,00 € reclamados, 28,00 € apurados e 4,00 € de diferença.
3. No RAG, pergunte pelo teto fictício do medicamento em FAR com data 2026-12-10; repita com 2027-01-12. As referências esperadas são LAB-FAR v1.0 (1200 cêntimos) e v2.0 (1400 cêntimos).
4. No agente, peça uma explicação sobre a diferença da fatura e examine as duas ferramentas e as citações.
5. Na biblioteca, compare as versões publicadas. No modo local, explore upload de documentos fictícios, processamento, indexação, publicação e consulta da versão nova.
6. Abra a avaliação e compare o desempenho da recuperação lexical e semântica.

A geração é local e pode demorar minutos em CPU; a interface acompanha a fila. O estado técnico de tarefa concluída não garante que a resposta seja fundamentada.

## Evidências de avaliação

Resultados reportados pelo operador na Fase 8, com dataset sintético pequeno (sete casos de recuperação e seis integrados):

| Métrica | Lexical | Semântica |
| --- | ---: | ---: |
| Precision@3 | 0,000 | 0,381 |
| Recall@3 | 0,000 | 1,000 |
| MRR@3 | 0,000 | 0,786 |

Na execução integrada, 6/6 casos passaram nos critérios automáticos, com latência média de 178,85 s (execução local, sem espera na fila). Houve casos de conflito, abstenção e proteção de acesso. Não representa uma garantia de correção semântica, capacidade geral ou SLA. A avaliação textual é uma baseline simples e teve desempenho nulo neste conjunto.

Para reproduzir os relatórios (não incluídos no Git):

```powershell
docker compose exec -T api python evaluate.py --stage retrieval
docker compose exec -T api python evaluate.py --stage live
```

Execute a etapa live sem outros pedidos de IA concorrentes. Consulte [avaliação da IA](docs/project/09-avaliacao.md).

## Documentação

| Secção | Conteúdo |
| --- | --- |
| [Requisitos e contexto](docs/project/01-requisitos.md) | Matriz da vaga e requisitos funcionais |
| [Arquitetura e fluxos](docs/project/02-arquitetura.md) | Componentes, RAG, agente e workflow |
| [Modelo de dados](docs/project/03-modelo-dados.md) | MER, chaves e integridade |
| [Instalação](docs/project/04-instalacao.md) | Clone, dependências, configuração, bootstrap e diagnóstico |
| [Manual](docs/project/05-manual.md) | UI, API REST e CLI |
| [Base de dados](docs/project/06-base-dados.md) | psql e DBeaver opcional com utilizador leitor |
| [Testes](docs/project/07-testes.md) | Aceitação, regressões e conceitos |
| [Publicação remota](docs/project/08-publicacao.md) | Cloudflare Access, perfil de consulta, jobs e worker |
| [Avaliação da IA](docs/project/09-avaliacao.md) | Benchmark, métricas e limitações |
| [Entrega e demonstração](docs/project/10-entrega.md) | Percurso do avaliador, evidências e limites |

A documentação Markdown gera /docs através de `python scripts/build_docs.py`. Consulte [histórico das fases](CHANGELOG.md), [auditoria](README_FASE9_1.md) e [procedimento da release](README_FASE9_3.md).

## Segurança e limites

Laboratório de demonstração, não uma aplicação de produção. Não inserir dados pessoais, documentos privados ou segredos. Não expor diretamente os serviços internos. A demonstração remota exige Cloudflare Access e token dedicado; a publicação administrativa, se necessária, exige Access restrito, MFA e tokens fortes distintos. Não distribuir PDFs históricos, dumps, pesos de modelos ou credenciais. O perfil remoto partilha a base fictícia do laboratório, não possui isolamento multitenant, e os tokens não representam contas individuais. Não há OCR, integração real com o SNS nem aprovação autónoma pela IA. Imagens Docker e o modelo generativo usam tags; não há garantia de reprodução bit a bit.

A Fase 9.2 foi indicada como concluída pelo operador; o relatório detalhado da execução não foi fornecido nesta conversa. A versão v1.0.0 deve ser publicada apenas após revisão do histórico Git, verificação de acessos e checklist da Fase 9.3.
