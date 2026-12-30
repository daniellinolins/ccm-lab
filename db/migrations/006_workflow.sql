-- Fictional workflow only. Incremental, preserves all earlier results.
BEGIN;
ALTER TABLE payment_guide ADD COLUMN IF NOT EXISTS invoice_id text REFERENCES invoice(id);
ALTER TABLE payment_guide ADD COLUMN IF NOT EXISTS approval_note text;
CREATE UNIQUE INDEX IF NOT EXISTS payment_guide_invoice_uk ON payment_guide(invoice_id);
ALTER TABLE dispute ADD COLUMN IF NOT EXISTS decision_note text;
ALTER TABLE dispute ADD COLUMN IF NOT EXISTS created_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE dispute ADD COLUMN IF NOT EXISTS reviewed_at timestamptz;
ALTER TABLE dispute ADD COLUMN IF NOT EXISTS decided_at timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS dispute_result_uk ON dispute(result_id);
COMMIT;
