BEGIN;
CREATE TABLE IF NOT EXISTS ai_job (
    id uuid PRIMARY KEY,
    owner_scope text NOT NULL CHECK (owner_scope IN ('local_knowledge','local_agent','remote')),
    kind text NOT NULL CHECK (kind IN ('knowledge','agent')),
    status text NOT NULL CHECK (status IN ('queued','running','succeeded','failed')),
    payload jsonb,
    result jsonb,
    error_code text,
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    finished_at timestamptz,
    CHECK ((status IN ('queued','running') AND payload IS NOT NULL AND finished_at IS NULL AND result IS NULL AND error_code IS NULL)
        OR (status='succeeded' AND payload IS NULL AND finished_at IS NOT NULL AND result IS NOT NULL AND error_code IS NULL)
        OR (status='failed' AND payload IS NULL AND finished_at IS NOT NULL AND result IS NULL AND error_code IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS ai_job_queue_idx ON ai_job(status,created_at,id);
CREATE INDEX IF NOT EXISTS ai_job_scope_idx ON ai_job(owner_scope,created_at);
COMMIT;
