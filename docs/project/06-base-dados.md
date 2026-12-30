# Acesso à base de dados

O banco PostgreSQL fica na rede interna do Docker. Existem duas opções locais; a primeira não exige instalar nenhum cliente adicional.

## psql dentro do container

Abra o cliente SQL com o utilizador proprietário do laboratório e comece uma transação somente leitura para inspeção. O proprietário continua privilegiado fora dessa transação.

```powershell
docker compose exec db psql -X -U ccm_lab -d ccm_lab
```

Dentro do psql:

```sql
BEGIN READ ONLY;
\dt
\d invoice
SELECT id, cycle_id, area_code, status FROM invoice ORDER BY id;
SELECT i.id, l.external_line_id, r.claimed_cents, r.approved_cents,
       r.claimed_cents-r.approved_cents AS difference_cents
FROM invoice i JOIN invoice_line l ON l.invoice_id=i.id
JOIN conference_result r ON r.line_id=l.id
WHERE i.id='INV-DEMO-TEST-FAR27';
SELECT d.source_type, count(DISTINCT v.id) AS versions, count(c.id) AS chunks
FROM document d JOIN document_version v ON v.document_id=d.id
JOIN document_chunk c ON c.document_version_id=v.id GROUP BY d.source_type;
SELECT model_id, vector_dims(embedding), count(*) FROM chunk_embedding
GROUP BY model_id, vector_dims(embedding);
SELECT action, actor, entity_id, created_at FROM audit_event ORDER BY id DESC LIMIT 20;
ROLLBACK;
\q
```

## DBeaver (opcional)

Para avaliar visualmente tabelas, chaves e ERD, instale DBeaver Community e utilize a configuração abaixo. Não publique a porta PostgreSQL no Cloudflare Tunnel.

Criar o utilizador de leitura, após as migrações:

```powershell
Get-Content -Raw db/reader.sql | docker compose exec -T db psql -X -U ccm_lab -d ccm_lab -v ON_ERROR_STOP=1
docker compose exec db psql -X -U ccm_lab -d ccm_lab
```

No psql, defina uma senha nova e forte interativamente, sem a escrever em comandos nem no Git. Verifique as permissões e saia:

```sql
\password ccm_reader
SELECT has_table_privilege('ccm_reader','public.invoice','SELECT') AS can_read,
       has_table_privilege('ccm_reader','public.invoice','INSERT') AS can_insert,
       has_table_privilege('ccm_reader','public.invoice','UPDATE') AS can_update,
       has_table_privilege('ccm_reader','public.invoice','DELETE') AS can_delete;
\q
```

Resultado esperado true, false, false, false. A senha não é definida pelo pacote. O script concede SELECT nas tabelas do laboratório e não concede privilégios de escrita; default_transaction_read_only é uma proteção adicional, não substitui os grants. O leitor pode ver dados históricos existentes nesta instância; destina-se somente ao responsável local.

```powershell
docker compose -f docker-compose.yml -f compose.db-access.yml up -d --wait
```

| Campo DBeaver | Valor |
| --- | --- |
| Driver | PostgreSQL |
| Host | 127.0.0.1 |
| Port | 55432 |
| Database | ccm_lab |
| User | ccm_reader |
| Password | A senha definida no psql |

A porta 55432 só é ligada ao loopback. Em DBeaver, testar ligação e abrir Schemas → public → Tables. Não ligar como ccm_lab se apenas pretende consultar.

Para desativar a publicação da porta, feche o DBeaver e reaplique a configuração padrão (sem override):

```powershell
docker compose -f docker-compose.yml up -d --wait
docker compose ps
```

Isso pode recriar o container DB, preservando o volume; não use down -v. Não envie dumps, dados históricos, senhas ou tokens no repositório.

## Biblioteca documental
Consultar sem escrever: SELECT document_id, version, state, valid_from, valid_to, chunks, embeddings FROM library_inventory; A view pública apenas inclui documentos sintéticos publicados acessíveis ao perfil public_demo.
