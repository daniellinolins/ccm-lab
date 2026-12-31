"""Non-mutating HTTP + PostgreSQL release boundary checks."""
import os,sys,unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError
sys.path.insert(0,"/app")
BASE="http://127.0.0.1:8000"
REMOTE=os.getenv("LAB_MODE")=="remote"
TOKEN=os.environ["LAB_REMOTE_TOKEN" if REMOTE else "LAB_OPERATOR_TOKEN"]
def request(path,method="GET",token=None,body=None):
    heads={"Content-Type":"application/json"}
    if token:heads["Authorization"]="Bearer "+token
    try:
        with urlopen(Request(BASE+path,method=method,headers=heads,data=body),timeout=10) as r:
            return r.status,r.headers,r.read()
    except HTTPError as e:return e.code,e.headers,e.read()
class AuditTests(unittest.TestCase):
    def test_ui_security(self):
        code,h,html=request("/")
        self.assertNotIn(b'id="demoTokens"',html)
        js_code,_,js=request("/static/app.js")
        self.assertEqual(js_code,200)
        for value in (b"demoTokens",b"ccm-lab-local-demo",b"ccm-lab-operator-demo",b"ccm-lab-approver-demo"):
            self.assertNotIn(value,js)
        self.assertEqual(code,200)
        for key,value in {"Referrer-Policy":"no-referrer","X-Frame-Options":"DENY","X-Content-Type-Options":"nosniff","Cache-Control":"no-store"}.items():
            self.assertEqual(h.get(key),value)
        self.assertIn("frame-ancestors 'none'",h["Content-Security-Policy"])
        self.assertEqual(request("/static/"+("index.html" if REMOTE else "remote.html"))[0],404)
    def test_corpus_and_reports(self):
        for p in ("/docs/manifest.json","/docs/manifest_historical.json","/docs/original/x.pdf","/docs/.env","/evaluation/report/other"):
            self.assertEqual(request(p)[0],404,p)
        self.assertEqual(request("/api/v1/library")[0],401)
    def test_remote_denials(self):
        if not REMOTE:self.skipTest("local profile")
        # No writes or inference: invalid request bodies, denied before any handler.
        for p in ("/invoices","/cycles/2099-12/conference","/library","/master/providers","/agent/ask","/knowledge/ask","/invoices/INV-DEMO-NOT-EXIST/guide/approve"):
            self.assertEqual(request("/api/v1"+p,"POST",TOKEN,b"{}")[0],403,p)
    def test_database_permissions(self):
        from jobs import connect
        with connect() as conn,conn.cursor() as c:
            c.execute("""SELECT
                has_table_privilege(current_user,'public.invoice','INSERT') AS invoice_write,
                has_table_privilege(current_user,'public.library_upload','SELECT') AS upload_read,
                has_table_privilege(current_user,'public.document_chunk','SELECT') AS chunk_read,
                has_table_privilege(current_user,'public.chunk_embedding','SELECT') AS vector_read,
                has_table_privilege(current_user,'public.ai_job','UPDATE') AS job_update,
                has_table_privilege(current_user,'public.library_public_inventory','SELECT') AS public_inventory""")
            row=c.fetchone()
        self.assertEqual(row,{"invoice_write":not REMOTE,"upload_read":not REMOTE,"chunk_read":not REMOTE,"vector_read":not REMOTE,"job_update":not REMOTE,"public_inventory":True})
if __name__=="__main__":unittest.main(verbosity=2)
