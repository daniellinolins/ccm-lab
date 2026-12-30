-- Optional dedicated login for remote API; set password interactively after running.
BEGIN;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='ccm_remote') THEN
        CREATE ROLE ccm_remote LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    ELSIF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='ccm_remote'
                    AND (rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls))
       OR EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member WHERE r.rolname='ccm_remote') THEN
        RAISE EXCEPTION 'Existing ccm_remote has elevated privileges; inspect manually';
    END IF;
END $$;
GRANT CONNECT ON DATABASE ccm_lab TO ccm_remote;
GRANT USAGE ON SCHEMA public TO ccm_remote;
GRANT SELECT ON area,provider,provider_area,cycle,service_catalog,authorisation,
    invoice,invoice_line,conference_result,policy_rule,document_version,
    payment_guide,guide_result,dispute,audit_event TO ccm_remote;
-- Queue admission and polling only. Worker (owner) claims, completes and cleans up.
GRANT SELECT,INSERT ON ai_job TO ccm_remote;
DO $$ BEGIN
 IF to_regclass('public.library_public_inventory') IS NOT NULL THEN
   GRANT SELECT ON library_public_inventory,library_public_chunks TO ccm_remote;
 END IF;
END $$;
COMMIT;
