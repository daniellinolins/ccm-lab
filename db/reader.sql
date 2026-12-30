-- Optional local inspection. Dedicated role, no owner or write permissions.
-- Execute through psql as ccm_lab. Set password separately with \password.
BEGIN;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'ccm_reader') THEN
        CREATE ROLE ccm_reader LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    ELSIF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='ccm_reader'
        AND (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls))
        OR EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
            WHERE r.rolname='ccm_reader') THEN
        RAISE EXCEPTION 'Existing ccm_reader has elevated privileges or membership; inspect manually';
    END IF;
END $$;
ALTER ROLE ccm_reader SET default_transaction_read_only = on;
GRANT CONNECT ON DATABASE ccm_lab TO ccm_reader;
GRANT USAGE ON SCHEMA public TO ccm_reader;
GRANT SELECT ON area, provider, provider_area, cycle, document,
    document_version, document_chunk, chunk_embedding, service_catalog, policy_rule,
    authorisation, invoice, invoice_line, conference_result, payment_guide,
    guide_result, dispute, audit_event TO ccm_reader;
COMMIT;
