BEGIN;
ALTER TABLE document_version ADD COLUMN IF NOT EXISTS publication_state text NOT NULL DEFAULT 'published'
 CHECK (publication_state IN ('uploaded','processed','indexed','published','rejected'));
CREATE TABLE IF NOT EXISTS library_upload (
 version_id bigint PRIMARY KEY REFERENCES document_version(id),
 filename text NOT NULL,
 raw_bytes bytea NOT NULL CHECK(octet_length(raw_bytes) BETWEEN 1 AND 524288),
 created_at timestamptz NOT NULL DEFAULT now(),
 published_at timestamptz
);
CREATE OR REPLACE VIEW library_inventory AS
 SELECT v.id AS version_id,d.id AS document_id,d.title,d.scope_code AS area,d.source_type,
 v.version,v.access_role,v.valid_from::text AS valid_from,v.valid_to::text AS valid_to,
 v.publication_state AS state,v.sha256,v.page_count,v.empty_pages,v.source_uri,
 v.ingested_at::text AS ingested_at,u.filename,(u.version_id IS NOT NULL) AS managed,
 (SELECT count(*) FROM document_chunk c WHERE c.document_version_id=v.id) AS chunks,
 (SELECT count(DISTINCT e.chunk_id) FROM document_chunk c JOIN chunk_embedding e ON e.chunk_id=c.id
   WHERE c.document_version_id=v.id AND e.model_id='intfloat/multilingual-e5-small@ccc66d3bcd826f577e26b9a4072cc5fe3a7ad6a3:onnx-fp32:mean-l2:v1') AS embeddings
 FROM document d JOIN document_version v ON v.document_id=d.id
 LEFT JOIN library_upload u ON u.version_id=v.id;
CREATE OR REPLACE VIEW library_public_inventory AS
 SELECT * FROM library_inventory WHERE source_type='synthetic' AND access_role='public_demo'
 AND area<>'TEST' AND state='published';
CREATE OR REPLACE VIEW library_public_chunks AS
 SELECT c.id AS chunk_id,c.document_version_id AS version_id,c.ordinal,c.page,c.section,c.content
 FROM document_chunk c JOIN document_version v ON v.id=c.document_version_id
 JOIN document d ON d.id=v.document_id
 WHERE d.source_type='synthetic' AND v.access_role='public_demo' AND d.scope_code<>'TEST'
 AND v.publication_state='published';
REVOKE ALL ON library_upload,library_inventory,library_public_inventory,library_public_chunks FROM PUBLIC;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM pg_roles WHERE rolname='ccm_remote') THEN
   GRANT SELECT ON library_public_inventory,library_public_chunks TO ccm_remote;
 END IF;
END $$;
COMMIT;
