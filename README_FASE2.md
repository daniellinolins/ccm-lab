# CCM Lab — Fase 2: ingestão, extração, chunking e proveniência

Projeto independente de aprendizagem, sem validade operacional. Os seis PDFs carregados são fontes históricas; não são usados para calcular faturas simuladas. Nenhum PDF é enviado a serviços externos. Nenhum LLM, embedding ou OCR é usado nesta entrega.

## 1. Instalar sobre a Fase 1 aprovada

Extraia o ZIP diretamente na raiz ccm-lab. Autorize a substituição apenas de docker-compose.yml, api/Dockerfile e api/requirements.txt. Os demais ficheiros são novos. Não substitua .env, schema.sql, manifest.json, documentos originais ou dados persistentes.

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

O serviço API precisa agora do pypdf. O Compose monta docs/ no container em modo somente leitura e db/migrations/ no PostgreSQL. O volume de dados permanece o mesmo.

## 2. Migração incremental

```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1 -f /migrations/003_document_ingestion.sql
```

A migração acrescenta metadados nas tabelas document/document_version e cria document_chunk. Pode ser repetida. Não execute down -v: apagaria a base.

## 3. Dry run (sem gravar no banco)

```powershell
docker compose exec -T api python ingestion.py --dry-run
```

Cada versão apresenta id, versão, tipo, páginas, páginas vazias e quantidade de chunks. Teste realizado no ambiente de criação com os originais entregues pelo utilizador, pypdf 6.21.4:
- 17 versões (11 Markdown fictícios e 6 PDFs históricos)
- 16 documentos distintos (Farmácias fictício tem duas versões)
- 490 páginas físicas, zero páginas sem texto
- 860 chunks (47 sintéticos + 813 históricos)

Extrações dependem dos bytes e da versão do parser. Estes totais são expectativas para exatamente o mesmo corpus e parser. A ingestão reporta páginas vazias; não faz OCR. A ausência de página vazia não comprova qualidade semântica de tabelas ou layout.

## 4. Ingestão efetiva

```powershell
docker compose exec -T api python ingestion.py --ingest
```

Na primeira execução, espere {"inserted_versions": 17, "unchanged_versions": 0}. Repita o comando para demonstrar idempotência: {"inserted_versions": 0, "unchanged_versions": 17}. A carga ocorre em uma transação. O SHA-256 identifica os bytes exatos. Uma alteração de conteúdo ou de metadados na mesma identidade/versão provoca erro e rollback, em vez de substituir silenciosamente a fonte. A segunda execução compara identidade, metadados e contagem de chunks; não é uma auditoria criptográfica do conteúdo persistido.

## 5. Inspeção SQL

```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT d.source_type, count(DISTINCT d.id) AS documents, count(DISTINCT v.id) AS versions, count(c.id) AS chunks FROM document d JOIN document_version v ON v.document_id=d.id JOIN document_chunk c ON c.document_version_id=v.id GROUP BY d.source_type ORDER BY d.source_type;"

docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT v.document_id, v.version, c.section, left(c.content, 380) AS preview FROM document_version v JOIN document_chunk c ON c.document_version_id=v.id WHERE v.document_id='LAB-FAR' AND c.section LIKE '§2%' ORDER BY v.version;"
```

A versão fictícia 1.0 contém teto de 1200 cêntimos; a 2.0 contém teto de 1400 cêntimos.

```powershell
docker compose exec -T db psql -U ccm_lab -d ccm_lab -c "SELECT v.document_id, v.version, c.page, c.ordinal, left(c.content, 200) AS preview FROM document_version v JOIN document_chunk c ON c.document_version_id=v.id WHERE v.document_id='HIST-FAR' ORDER BY c.ordinal LIMIT 3;"
```

page é o número físico no PDF (começando em 1), não necessariamente o número impresso na página. Para Markdown, section guarda o título da seção; Cabeçalho e Documento são descrições de fallback. Os offsets são referentes ao texto normalizado da seção/página, não aos bytes brutos do ficheiro.

## 6. Testes automatizados

```powershell
docker compose exec -T api python tests/test_chunking.py
docker compose exec -T api python tests/acceptance_fase2.py
docker compose exec -T api python tests/acceptance_fase1.py
```

Resultados esperados: 6 testes unitários, 8 testes de integração novos, 8 testes de regressão anteriores, todos OK.

Em caso de erro: docker compose logs --tail 100 db api. Envie o resultado e não apague o volume.

## 7. Conceitos para a entrevista

- Ingestion: identificar e carregar fontes controladas por manifesto.
- Parsing: extrair texto por página (PDF) ou seção (Markdown).
- Normalization: corrigir espaços e quebras sem alterar o significado.
- Chunking: janelas de até 1200 caracteres, com overlap de 150, privilegiando limites de espaço; nunca atravessam página ou seção.
- Caracteres versus tokens: nesta versão a simplicidade é didática. Um chunk de 1200 caracteres não equivale a 1200 tokens. Na Fase 3 verificaremos o limite do tokenizer do modelo.
- Metadata: área/escopo (inclusive ALL e TEST), tipo, versão, perfil, vigência presumida apenas nos exemplos, origem e hash.
- Lineage: chunk -> versão -> documento -> ficheiro/página/seção.
- Idempotência: repetir sem duplicar dados; versão de documento imutável.
- Documentos históricos: perfil analyst, vigência desconhecida; não são políticas operacionais.
- Segurança: o perfil armazenado é apenas um metadado; não implementa autenticação individual nem autorização de recuperação. Nesta fase nenhum endpoint publica chunks. A CLI/SQL é para o operador local.
- Limitações: PDFs complexos podem extrair tabelas fora de ordem; qualidade requer revisão amostral. Não há OCR, embeddings, vector search, RAG, agentes ou cálculo de faturas.

## 8. Próxima fase

Depois de validar a persistência, gerar embeddings com um modelo explícito, armazenar os vetores no pgvector e comparar busca por palavras e busca semântica. Não haverá geração de respostas até a Fase 4.
