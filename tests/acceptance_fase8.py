"""Read-only HTTP acceptance, run after retrieval in both api and remote."""
import json
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError

BASE="http://127.0.0.1:8000"
def fetch(path,method="GET"):
    try:
        with urlopen(Request(BASE+path,method=method),timeout=10) as r:
            return r.status,r.read(),r.headers
    except HTTPError as error:
        return error.code,error.read(),error.headers
class Tests(unittest.TestCase):
    def test_page_and_script(self):
        code,body,headers=fetch("/evaluation")
        self.assertEqual(code,200)
        self.assertIn(b"evaluation.js",body)
        self.assertIn("default-src 'none'",headers["Content-Security-Policy"])
        self.assertEqual(fetch("/static/evaluation.js")[0],200)
        self.assertIn(b'href="/evaluation"',fetch("/")[1])
    def test_retrieval_report(self):
        code,body,headers=fetch("/evaluation/report/retrieval")
        self.assertEqual(code,200)
        self.assertEqual(headers["Cache-Control"],"no-store")
        report=json.loads(body)
        self.assertEqual(report["stage"],"retrieval")
        self.assertEqual(report["schema"],1)
        self.assertEqual(len(report["cases"]),7)
        self.assertEqual(report["top_k"],3)
        for m in report["metrics"].values():
            for k in ("recall","precision","mrr"):
                self.assertGreaterEqual(m[k],0)
                self.assertLessEqual(m[k],1)
        self.assertNotIn(b'"question"',body)
        self.assertNotIn(b'"content"',body)
    def test_live_optional(self):
        code,body,_=fetch("/evaluation/report/live")
        self.assertIn(code,(200,404))
        if code==200:
            r=json.loads(body)
            self.assertEqual(r["stage"],"live")
            self.assertEqual(len(r["cases"]),6)
            self.assertNotIn(b'"answer"',body)
            self.assertNotIn(b'"quote"',body)
            self.assertTrue(all("facts" not in row for row in r["cases"]))
    def test_no_run_or_other_files(self):
        self.assertEqual(fetch("/evaluation/report/cases.json")[0],404)
        self.assertEqual(fetch("/evaluation/report/retrieval","POST")[0],405)
        self.assertEqual(fetch("/evaluation/run","POST")[0],404)
if __name__=="__main__": unittest.main(verbosity=2)
