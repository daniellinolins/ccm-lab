"""Live checks, no LLM inference: docs, synthetic corpus, index, demo."""
import hashlib
from pathlib import Path
import sys
import unittest
from urllib.request import urlopen
from urllib.error import HTTPError

sys.path.insert(0, "/app")
from ingestion import connect, load_manifest
from embeddings import MODEL_ID, DIM
from acceptance_fase5a import request

BASE = "http://127.0.0.1:8000"

class DocumentationAcceptance(unittest.TestCase):
    def sql(self, sql, params=()):
        with connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()

    def test_docs_and_diagrams(self):
        with urlopen(BASE + "/docs", timeout=10) as res:
            html = res.read().decode()
            self.assertEqual(res.status, 200)
            self.assertIn("script-src 'self'", res.headers["Content-Security-Policy"])
            self.assertIn("no-store", res.headers["Cache-Control"])
            for title in ("Requisitos e contexto", "Arquitetura e fluxos", "Modelo entidade-relacionamento",
                          "Instalação e configuração", "Manual de utilização", "Acesso à base de dados"):
                self.assertIn(title, html)
        for file in ("architecture.svg","erd-business.svg","erd-docs.svg","flow.svg"):
            with urlopen(BASE + "/docs/" + file, timeout=10) as res:
                self.assertIn("image/svg+xml", res.headers["Content-Type"])
                self.assertIn(b"<svg", res.read())
        with urlopen(BASE + "/", timeout=10) as res:
            self.assertIn(b'href="/docs"', res.read())

    def test_docs_do_not_serve_corpus(self):
        for path in ("/docs/manifest.json", "/docs/manifest_historical.json",
                     "/docs/LAB-FAR_2.0.md", "/docs/original/x.pdf",
                     "/docs/..%2fmanifest.json", "/docs/%2e%2e%2fmanifest.json", "/docs/.env"):
            with self.subTest(path=path):
                with self.assertRaises(HTTPError) as err:
                    urlopen(BASE + path, timeout=10)
                self.assertEqual(err.exception.code, 404)

    def test_synthetic_inventory_and_hashes(self):
        rows = self.sql("""SELECT d.id,v.version,v.sha256 FROM document d
            JOIN document_version v ON d.id=v.document_id WHERE d.source_type='synthetic' AND NOT EXISTS (SELECT 1 FROM library_upload u WHERE u.version_id=v.id)""")
        expected = {(e["id"],e["version"],hashlib.sha256(p.read_bytes()).hexdigest())
                    for e,p in load_manifest(Path("/app"),"synthetic")}
        self.assertEqual(set(rows),expected)
        self.assertEqual(len(rows),11)
        self.assertEqual(self.sql("""SELECT count(*) FROM document_chunk c
            JOIN document_version v ON v.id=c.document_version_id JOIN document d ON d.id=v.document_id
            WHERE d.source_type='synthetic' AND NOT EXISTS (SELECT 1 FROM library_upload u WHERE u.version_id=v.id)"""),[(47,)])

    def test_synthetic_embeddings(self):
        self.assertEqual(self.sql("""SELECT count(*),min(vector_dims(e.embedding)),max(vector_dims(e.embedding))
            FROM chunk_embedding e JOIN document_chunk c ON c.id=e.chunk_id
            JOIN document_version v ON v.id=c.document_version_id JOIN document d ON d.id=v.document_id
            WHERE d.source_type='synthetic' AND NOT EXISTS (SELECT 1 FROM library_upload u WHERE u.version_id=v.id) AND e.model_id=%s""",(MODEL_ID,)),[(47,DIM,DIM)])

    def test_rules_and_demo(self):
        self.assertEqual(self.sql("""SELECT count(*) FROM policy_rule r JOIN document_version v
            ON v.id=r.document_version_id JOIN document d ON d.id=v.document_id
            WHERE d.source_type='synthetic'"""),[(7,)])
        code, result = request("GET","/invoices/INV-DEMO-TEST-FAR27/results")
        self.assertEqual(code,200,result)
        self.assertEqual(result["totals"]["approved_cents"],2800)
        self.assertEqual(result["totals"]["difference_cents"],400)

if __name__=="__main__":
    unittest.main(verbosity=2)
