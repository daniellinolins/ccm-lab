BEGIN;
CREATE TABLE IF NOT EXISTS chunk_embedding (
    chunk_id bigint NOT NULL REFERENCES document_chunk(id) ON DELETE CASCADE,
    model_id text NOT NULL,
    content_sha256 text NOT NULL,
    token_count integer NOT NULL CHECK (token_count > 0),
    window_count integer NOT NULL CHECK (window_count > 0),
    embedding vector(384) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (chunk_id, model_id),
    CHECK (length(content_sha256) = 64)
);
-- Exact search for this small corpus. No ANN index needed yet.
COMMIT;
