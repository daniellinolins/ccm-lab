"""Static assets and new read-only UI endpoints against live Docker API (no LLM)."""
import unittest
from urllib.request import urlopen
from acceptance_fase5a import request, PUBLIC, OPERATOR

BASE = "http://127.0.0.1:8000"

class UIAcceptance(unittest.TestCase):
    def test_ui_html_and_csp(self):
        with urlopen(BASE + "/", timeout=10) as r:
            html = r.read().decode()
            self.assertEqual(r.status, 200)
            self.assertIn("CCM Lab", html)
            self.assertIn("/static/app.js", html)
            self.assertIn("/static/style.css", html)
            self.assertIn("script-src 'self'", r.headers["Content-Security-Policy"])
            self.assertIn("no-store", r.headers["Cache-Control"])

    def test_static_assets(self):
        for name, mime in (("app.js", "javascript"), ("style.css", "css")):
            with urlopen(BASE + "/static/" + name, timeout=10) as r:
                self.assertEqual(r.status, 200)
                self.assertIn(mime, r.headers.get("Content-Type",""))
                self.assertGreater(len(r.read()), 1000)

    def test_operator_index_and_access(self):
        code, rows = request("GET", "/invoices", token=OPERATOR)
        self.assertEqual(code, 200, rows)
        self.assertTrue(any(r["id"] == "INV-DEMO-TEST-FAR27" for r in rows), rows)
        for token in (None, PUBLIC):
            self.assertEqual(request("GET", "/invoices", token=token)[0], 401)

    def test_dispute_list(self):
        path = "/invoices/INV-DEMO-TEST-WF-KEEP/disputes"
        code, rows = request("GET", path, token=OPERATOR)
        self.assertEqual(code, 200, rows)
        self.assertTrue(any(r["id"] == "DSP-DEMO-TEST-WF-KEEP" and r["status"] == "closed" for r in rows))
        self.assertEqual(request("GET", path, token=PUBLIC)[0], 401)

    def test_audit_list(self):
        path = "/invoices/INV-DEMO-TEST-WF-GUIDE/audit"
        code, rows = request("GET", path, token=OPERATOR)
        self.assertEqual(code, 200, rows)
        self.assertTrue(any(r["actor"]=="lab_approver" and r["action"]=="guide.issued" for r in rows))
        self.assertEqual(request("GET", path, token=PUBLIC)[0], 401)

    def test_unknown_and_invalid_invoice(self):
        for suffix in ("disputes","audit"):
            self.assertEqual(request("GET", "/invoices/INV-DEMO-UNKNOWN-"+suffix.upper()+"/"+suffix, token=OPERATOR)[0], 404)
            self.assertEqual(request("GET", "/invoices/REAL-1/"+suffix, token=OPERATOR)[0], 400)

if __name__=="__main__":
    unittest.main(verbosity=2)
