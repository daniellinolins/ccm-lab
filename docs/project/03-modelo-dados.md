# Modelo entidade-relacionamento (MER)

O modelo físico usa PostgreSQL 16 e pgvector. A decomposição abaixo reflete o schema.sql e as migrações 003 a 007. Os dois diagramas são vistas do mesmo banco, separadas para facilitar a leitura. A seta aponta da tabela filha para a tabela pai (FK); as cardinalidades estão indicadas nas relações principais.

## Domínio financeiro

![MER financeiro: prestadores, faturas, resultados, contestação e guias](erd-business.svg)

| Entidade | Chaves e finalidade |
| --- | --- |
| area | PK code; seis áreas fictícias |
| provider | PK id; prestador |
| provider_area | PK composta provider_id + area_code; associação N:M |
| cycle | PK id; competência mensal única |
| service_catalog | PK composta area_code + service_code |
| authorisation | PK id; prestador, serviço e período de validade |
| invoice | PK id; FK prestador/área e ciclo; payload_sha256 |
| invoice_line | PK id; FK fatura/área e serviço; external_line_id único por fatura |
| conference_result | PK id; FK line_id única; FK rule_id opcional; valores e estado |
| policy_rule | PK id; FK catálogo e versão documental; teto e secção |
| dispute | PK id; FK result_id única; estado, minuta e decisão humana |
| payment_guide | PK id; FK ciclo/prestador; FK invoice_id única quando preenchida |
| guide_result | PK guide_id + result_id; resultado só pode pertencer a uma guia |
| audit_event | PK id; ação, ator, entity_id textual e detalhe JSONB |

authorisation_ref na linha é referência textual validada pela regra de negócio, não FK física. audit_event.entity_id também é textual: pode referenciar diferentes entidades. A migração 006 permite invoice_id nulo para compatibilidade, mas a emissão da aplicação associa uma fatura.

## Domínio documental e vetorial

![MER documental: documentos, versões, chunks, embeddings e regras](erd-docs.svg)

| Entidade | Chaves e finalidade |
| --- | --- |
| document | PK id; FK area_code opcional; source_type e scope_code |
| document_version | PK id; UNIQUE document_id + version; URI, perfil, validade, hash |
| document_chunk | PK id; FK versão, ordinal único por versão; página ou secção, offsets e conteúdo |
| chunk_embedding | PK chunk_id + model_id; FK chunk; vector(384), hash e contagem de tokens |
| policy_rule | Liga catálogo e versão documental, com UNIQUE área + serviço + versão |

Uma área pode ter muitos documentos. Um documento tem várias versões; cada versão pode ter vários chunks e cada chunk pode ter embeddings de diferentes modelos. Documento histórico tem vigência desconhecida e perfil analyst. Uma regra aponta para uma versão sintética e guarda a secção, não uma FK direta ao chunk.

## Integridade e decisões

- Chaves compostas impedem a associação de prestadores e serviços a áreas incorretas.
- Datas e quantidades possuem checks; cêntimos inteiros evitam erros de arredondamento.
- A chave única por linha evita duplicar resultados e a chave de faturação permite deteção de payload conflitante.
- O armazenamento dos vetores no mesmo banco simplifica a consistência com os chunks.
- ai_job (migração 007) é uma entidade independente, sem FK de negócio: PK UUID, tipo, perfil, estado, payload JSONB temporário, resultado JSONB, código de erro e timestamps. A fila não altera decisões financeiras.
- Não existem tabelas de utilizadores, sessões ou pagamentos reais nesta versão.

## Extensão documental 8.1C
| Entidade | Relação |
|---|---|
| library_upload | PK/FK version_id, relação opcional 1:1 com document_version; filename, bytes originais, timestamps |
| document_version | publication_state: uploaded, processed, indexed, published, rejected |
As views library_inventory e library_public_inventory servem a UI; library_public_chunks restringe os fragmentos para o remoto. As versões instaladas originalmente são publicadas por defeito.
