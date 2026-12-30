# CCM Lab — Fase 0 | projeto independente de aprendizagem
Inspirado na estrutura dos manuais públicos de relacionamento disponibilizados pelo candidato. Não é um produto da SPMS, não contém dados pessoais e não reproduz regras reais. Os documentos fictícios não têm validade operacional. Não usar em contexto clínico, financeiro ou legal real.

## Conteúdo
- docs/: 11 documentos fictícios, incluindo duas versões de Farmácias, procedimento interno e fontes deliberadamente conflitantes de teste, com manifesto.
- db/: catálogo fictício e esquema relacional inicial PostgreSQL.
- api/: contratos das APIs de domínio e do futuro agente.
- tests/: 20 critérios de aceitação para implementar e executar.

## Próxima fase
Implementar Flask + PostgreSQL, ingestão PDF/Markdown, chunks com página/secção, pgvector, embeddings e geração por modelo configurável. O agente deverá filtrar área, perfil, tipo de fonte e vigência antes da recuperação, devolver citações verificáveis e manter a fonte histórica distinta da simulada. A aprovação humana e os testes são essenciais.

## Estado
A fase 0 é um pacote de especificação e corpus, não um protótipo executável. O esquema SQL e os contratos ainda não foram implementados ou validados numa base PostgreSQL. Os casos de aceitação não foram executados. Não utilizar este pacote como evidência de construção e avaliação de agente de IA.
