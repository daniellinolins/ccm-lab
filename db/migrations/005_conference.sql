-- Fictitious sandbox rules only. Incremental and repeatable.
BEGIN;
ALTER TABLE invoice ADD COLUMN IF NOT EXISTS payload_sha256 text;
ALTER TABLE invoice_line ADD COLUMN IF NOT EXISTS external_line_id text;
CREATE UNIQUE INDEX IF NOT EXISTS invoice_line_external_uk ON invoice_line(invoice_id,external_line_id);
CREATE UNIQUE INDEX IF NOT EXISTS policy_rule_version_uk ON policy_rule(area_code,service_code,document_version_id);
CREATE UNIQUE INDEX IF NOT EXISTS conference_result_line_uk ON conference_result(line_id);

CREATE TEMP TABLE seed_rules (
    area_code text, service_code text, document_id text, version text, cap_cents integer
) ON COMMIT DROP;
INSERT INTO seed_rules VALUES
('FAR','DEMO-MED-01','LAB-FAR','1.0',1200),
('FAR','DEMO-MED-01','LAB-FAR','2.0',1400),
('MCDT','DEMO-EXA-01','LAB-MCDT','1.0',2500),
('CRD','DEMO-CRD-01','LAB-CRD','1.0',800),
('TER','DEMO-TER-01','LAB-TER','1.0',1500),
('DIA','DEMO-DIA-01','LAB-DIA','1.0',5000),
('CCI','DEMO-CCI-01','LAB-CCI','1.0',3500);

-- Require the exact seed source and evidence to exist; never ingest historical PDF rules.
INSERT INTO policy_rule(area_code,service_code,document_version_id,section_ref,cap_cents)
SELECT s.area_code,s.service_code,v.id,c.section,s.cap_cents
FROM seed_rules s JOIN document_version v ON v.document_id=s.document_id AND v.version=s.version
JOIN document d ON d.id=v.document_id AND d.source_type='synthetic' AND d.scope_code=s.area_code
JOIN document_chunk c ON c.document_version_id=v.id AND c.section LIKE '§2%'
    AND position('teto fictício de ' || s.cap_cents || ' cêntimos' IN c.content)>0
ON CONFLICT (area_code,service_code,document_version_id) DO NOTHING;
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM seed_rules s WHERE NOT EXISTS (
            SELECT 1 FROM policy_rule r JOIN document_version v ON v.id=r.document_version_id
            JOIN document d ON d.id=v.document_id AND d.source_type='synthetic'
            JOIN document_chunk c ON c.document_version_id=v.id AND c.section=r.section_ref
            WHERE r.area_code=s.area_code AND r.service_code=s.service_code
            AND d.id=s.document_id AND d.scope_code=s.area_code
            AND v.version=s.version AND r.cap_cents=s.cap_cents
            AND position('teto fictício de ' || s.cap_cents || ' cêntimos' IN c.content)>0
        )
    ) THEN
        RAISE EXCEPTION 'Missing or inconsistent synthetic policy evidence; check phase 2';
    END IF;
END $$;

INSERT INTO authorisation(id,provider_id,area_code,service_code,valid_from,valid_to)
SELECT 'AUTH-DEMO-'||area_code||'-2026','DEMO-'||area_code||'-01',area_code,service_code,
       DATE '2026-12-01',DATE '2026-12-31'
FROM service_catalog WHERE true
ON CONFLICT (id) DO NOTHING;
INSERT INTO authorisation(id,provider_id,area_code,service_code,valid_from,valid_to)
SELECT 'AUTH-DEMO-'||area_code||'-2027','DEMO-'||area_code||'-01',area_code,service_code,
       DATE '2027-01-01',DATE '2027-01-31'
FROM service_catalog WHERE true
ON CONFLICT (id) DO NOTHING;
COMMIT;
