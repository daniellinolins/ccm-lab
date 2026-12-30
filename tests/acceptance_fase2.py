"""Database integration checks; run after successful ingestion."""
import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, "/app")
from ingestion import CHUNK_SIZE, CHUNKER_VERSION, connect, load_manifest


class IngestionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = connect()
        cls.manifest = load_manifest(Path("/app"))

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def sql(self, sql, args=()):
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()

    def test_inventory(self):
        self.assertEqual(self.sql("SELECT source_type,count(*) FROM document WHERE id NOT LIKE 'LAB-UP-%%' GROUP BY source_type ORDER BY source_type"),
                         [("historical",6),("synthetic",10)])
        self.assertEqual(self.sql("SELECT count(*) FROM document_version WHERE document_id NOT LIKE 'LAB-UP-%%'"), [(17,)])

    def test_all_versions_hash_and_metadata(self):
        for entry, path in self.manifest:
            with self.subTest(id=entry["id"], version=entry["version"]):
                rows = self.sql("""
                    SELECT d.scope_code,d.source_type,dv.access_role,dv.valid_from::text,
                        dv.valid_to::text,dv.source_uri,dv.sha256,dv.chunker_version
                    FROM document_version dv JOIN document d ON d.id=dv.document_id
                    WHERE d.id=%s AND dv.version=%s
                """, (entry["id"], entry["version"]))
                self.assertEqual(rows, [(entry["area"],entry["type"],entry["access"],
                    entry["valid_from"],entry["valid_to"],entry["path"],
                    hashlib.sha256(path.read_bytes()).hexdigest(),CHUNKER_VERSION)])

    def test_pdf_pages(self):
        self.assertEqual(self.sql("""
            SELECT sum(dv.page_count),sum(dv.empty_pages)
            FROM document_version dv JOIN document d ON d.id=dv.document_id
            WHERE d.source_type='historical'
        """), [(490,0)])
        self.assertEqual(self.sql("""
            SELECT count(*) FROM document_chunk c JOIN document_version dv ON dv.id=c.document_version_id
            JOIN document d ON d.id=dv.document_id WHERE d.source_type='historical'
            AND (c.page IS NULL OR c.page>dv.page_count OR c.section IS NOT NULL)
        """), [(0,)])
        self.assertEqual(self.sql("""
            SELECT count(*) FROM document_version dv JOIN document d ON d.id=dv.document_id
            WHERE d.source_type='historical' AND dv.page_count <>
                (SELECT count(DISTINCT page) FROM document_chunk WHERE document_version_id=dv.id)
        """), [(0,)])

    def test_markdown_sections(self):
        self.assertEqual(self.sql("""
            SELECT count(*) FROM document_chunk c JOIN document_version dv ON dv.id=c.document_version_id
            JOIN document d ON d.id=dv.document_id WHERE d.source_type='synthetic' AND d.id NOT LIKE 'LAB-UP-%%'
            AND (c.page IS NOT NULL OR c.section IS NULL)
        """), [(0,)])
        for version, cap in [("1.0", "1200"), ("2.0", "1400")]:
            self.assertTrue(self.sql("""
                SELECT 1 FROM document_chunk c JOIN document_version dv ON dv.id=c.document_version_id
                WHERE dv.document_id='LAB-FAR' AND dv.version=%s AND c.section LIKE '§2%%'
                AND position(%s in c.content)>0
            """, (version, cap)))

    def test_chunk_bounds(self):
        self.assertEqual(self.sql("""
            SELECT count(*) FROM document_chunk WHERE length(content)>%s
            OR char_end-char_start<>length(content) OR length(btrim(content))=0
        """, (CHUNK_SIZE,)), [(0,)])

    def test_no_missing_or_duplicate_ordinals(self):
        self.assertEqual(self.sql("""
            SELECT dv.id FROM document_version dv LEFT JOIN document_chunk c ON c.document_version_id=dv.id
            WHERE dv.publication_state IN ('published','processed','indexed')
            GROUP BY dv.id HAVING count(c.id)=0 OR min(c.ordinal)<>1
            OR max(c.ordinal)<>count(c.id) OR count(DISTINCT c.ordinal)<>count(c.id)
        """), [])

    def test_role_and_source_separation(self):
        self.assertEqual(self.sql("""
            SELECT count(*) FROM document_version dv JOIN document d ON d.id=dv.document_id
            WHERE (d.source_type='historical' AND
                 (dv.access_role<>'analyst' OR dv.valid_from IS NOT NULL OR dv.valid_to IS NOT NULL))
              OR ((d.scope_code='TEST' OR d.id='LAB-REV') AND dv.access_role<>'analyst')
        """), [(0,)])

    def test_phase1_unchanged(self):
        self.assertEqual(self.sql("SELECT count(*) FROM area"), [(6,)])
        self.assertEqual(self.sql("SELECT count(*) FROM provider WHERE id IN ('DEMO-FAR-01','DEMO-MCDT-01','DEMO-CRD-01','DEMO-TER-01','DEMO-DIA-01','DEMO-CCI-01')"), [(6,)])
        self.assertEqual(self.sql("SELECT count(*) FROM pg_extension WHERE extname='vector'"), [(1,)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
