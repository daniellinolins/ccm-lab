-- Dados integralmente fictícios; sem regras ou faturas reais.
BEGIN;
CREATE TEMP TABLE seed_catalog (
    area text, nome text, unidade text, codigo text, teto_centimos_v1 integer
);
\copy seed_catalog FROM '/seed/catalogo_demo.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
INSERT INTO area(code, name)
SELECT area, nome FROM seed_catalog;
INSERT INTO service_catalog(area_code, service_code, unit)
SELECT area, codigo, unidade FROM seed_catalog;
INSERT INTO provider(id, name)
SELECT 'DEMO-' || area || '-01', 'Prestador fictício — ' || nome FROM seed_catalog;
INSERT INTO provider_area(provider_id, area_code)
SELECT 'DEMO-' || area || '-01', area FROM seed_catalog;
INSERT INTO cycle(id, service_month, status) VALUES
('2026-12', '2026-12-01', 'open'),
('2027-01', '2027-01-01', 'open');
INSERT INTO authorisation(id, provider_id, area_code, service_code, valid_from, valid_to)
VALUES ('AUTH-DEMO-1', 'DEMO-FAR-01', 'FAR', 'DEMO-MED-01', '2027-01-01', '2027-01-31');
COMMIT;
