-- Incremental, preserves the existing database and is safe to run again.
BEGIN;
ALTER TABLE document ADD COLUMN IF NOT EXISTS scope_code text;
ALTER TABLE document_version ADD COLUMN IF NOT EXISTS page_count integer;
ALTER TABLE document_version ADD COLUMN IF NOT EXISTS empty_pages integer;
ALTER TABLE document_version ADD COLUMN IF NOT EXISTS chunker_version text;
ALTER TABLE document_version ADD COLUMN IF NOT EXISTS ingested_at timestamptz;
CREATE TABLE IF NOT EXISTS document_chunk (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_version_id bigint NOT NULL REFERENCES document_version(id) ON DELETE CASCADE,
    ordinal integer NOT NULL CHECK (ordinal > 0),
    page integer CHECK (page > 0),
    section text,
    unit_number integer NOT NULL CHECK (unit_number > 0),
    char_start integer NOT NULL CHECK (char_start >= 0),
    char_end integer NOT NULL CHECK (char_end > char_start),
    content text NOT NULL CHECK (length(content) BETWEEN 1 AND 1200),
    CHECK (char_end - char_start = length(content)),
    CHECK ((page IS NOT NULL AND section IS NULL) OR (page IS NULL AND section IS NOT NULL)),
    UNIQUE (document_version_id, ordinal)
);
CREATE INDEX IF NOT EXISTS document_scope_idx ON document(source_type, scope_code);
CREATE INDEX IF NOT EXISTS document_version_access_idx ON document_version(access_role, valid_from, valid_to);
COMMIT;
