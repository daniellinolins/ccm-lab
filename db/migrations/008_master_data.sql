-- Additive, idempotent; all existing services and authorisations remain enabled.
BEGIN;
ALTER TABLE service_catalog ADD COLUMN IF NOT EXISTS enabled boolean NOT NULL DEFAULT true;
ALTER TABLE authorisation ADD COLUMN IF NOT EXISTS enabled boolean NOT NULL DEFAULT true;
COMMIT;
