# Entrega e demonstração

## Sobre o CCM Lab

Versão de entrega proposta: v1.0.0. Autor: Daniel Lino Lins. Protótipo independente para demonstrar competências de desenvolvimento de sistemas, engenharia de dados e IA generativa, no contexto da candidatura a Especialista em SI (Desenvolvimento). Não é uma aplicação institucional nem implementa regras oficiais de remuneração.

## Percurso do avaliador

Aceder à interface de consulta através de https://ccm-lab.vohuprojects.com/ após autorização do responsável. Introduzir apenas o token remoto dedicado, fornecido por canal separado. A demonstração guiada no menu lateral descreve os passos disponíveis; não são necessários privilégios administrativos.

| Etapa | Ação | Evidência esperada |
| --- | --- | --- |
| 1 — Catálogo | Consultar INV-DEMO-TEST-FAR27 | 32,00 euros reclamados; 28,00 apurados; 4,00 de diferença |
| 2 — Biblioteca | Consultar LAB-FAR e as suas versões | Origem sintética, versão, datas de vigência, secção e estado |
| 3 — RAG | Perguntar pelo teto fictício em FAR, com data 2026-12-10 | 1200 cêntimos, LAB-FAR v1.0, secção 2 |
| 4 — RAG temporal | Repetir com data 2027-01-12 | 1400 cêntimos, LAB-FAR v2.0, secção 2 |
| 5 — Agente | Explicar a diferença da fatura | Ferramentas de leitura, factos determinísticos e referência documental |
| 6 — Segurança | Perguntar por algo ausente do corpus | Abstenção em vez de invenção; verificação humana continua necessária |
| 7 — Avaliação | Abrir /evaluation | Métricas do benchmark real e limitações |

Os resultados previstos provêm do corpus fictício inicial. O modelo pode abster-se ou falhar a validação de uma resposta; a interface não deve apresentar uma resposta não fundamentada como válida. O processamento local pode demorar minutos. Aguarde o resultado do job sem repetir submissões.

## Percurso administrativo local

Com a instalação própria e tokens locais, o roteiro permite cadastrar prestador, serviço, autorização e ciclo; receber e conferir faturas; gerir contestações e emitir guias simuladas; criar documentos fictícios, processar, indexar e publicar versões; realizar novas perguntas à base de conhecimento.

A documentação histórica local é separada da base fictícia publicada e não está incluída no clone. A IA não substitui a aprovação humana, e a criação de uma fonte documental não altera automaticamente regras financeiras.

## Evidência e alcance

Na Fase 8, o operador reportou Recall@3 semântico de 1,000, Precision@3 de 0,381 e MRR@3 de 0,786 em sete casos; a baseline lexical teve zero nas três métricas. A execução integrada passou 6/6 casos nos critérios automáticos, em média 178,85 segundos. Os resultados são específicos do conjunto e ambiente testados e não certificam qualidade em produção.

A instalação limpa da Fase 9.2 foi indicada como concluída pelo operador, sem registo detalhado dos testes nesta revisão. A publicação final requer a confirmação dos controlos de acesso e revisão de ficheiros e histórico Git. Não partilhar credenciais administrativas. Não inserir dados reais. O código é disponibilizado no GitHub conforme as permissões definidas pelo autor.
