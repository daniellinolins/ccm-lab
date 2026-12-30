"""Live local/remote boundary checks, no model inference.
Execute in api and remote containers; configuration determines the checks.
"""
import json
import os
import sys
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from uuid import uuid4
sys.path.insert(0,"/app")
from jobs import connect

BASE="http://127.0.0.1:8000"
REMOTE=os.getenv("LAB_MODE")=="remote"
PUBLIC=os.getenv("LAB_REMOTE_TOKEN") if REMOTE else os.environ["LAB_API_TOKEN"]
OPERATOR=PUBLIC if REMOTE else os.environ["LAB_OPERATOR_TOKEN"]
def request(method,path,token=None,body=None):
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    try:
        with urlopen(Request(BASE+path,method=method,headers=headers,
            data=json.dumps(body).encode() if body is not None else None),timeout=10) as r:
            return r.status,json.load(r)
    except HTTPError as exc:
        return exc.code,json.load(exc)

class BoundaryTests(unittest.TestCase):
    def test_mode_and_html(self):
        self.assertEqual(request("GET","/health")[1]["mode"],"remote" if REMOTE else "local")
        with urlopen(BASE+"/") as r:
            self.assertEqual(b'id="remoteMode"' in r.read(),REMOTE)

    def test_auth(self):
        self.assertEqual(request("GET","/api/v1/invoices")[0],401)
        self.assertEqual(request("GET","/api/v1/invoices",OPERATOR)[0],200)

    def test_job_validation_and_denial(self):
        p="/api/v1/jobs/knowledge"
        self.assertEqual(request("POST",p,None,{})[0],401)
        self.assertEqual(request("POST",p,PUBLIC,{})[0],400)
        for values in ({"source":"historical"},{"role":"analyst"},{"scope":"TEST"}):
            body={"question":"teto","scope":"FAR","as_of":"2027-01-12"}|values
            self.assertEqual(request("POST",p,PUBLIC,body)[0],403)
        self.assertEqual(request("POST","/api/v1/jobs/agent",OPERATOR,{"invoice_id":"REAL-1","question":"x"})[0],400)

    def test_poll_unknown(self):
        p="/api/v1/jobs/"+str(uuid4())
        self.assertEqual(request("GET",p,None)[0],401)
        self.assertEqual(request("GET",p,PUBLIC)[0],404)
        self.assertEqual(request("GET","/api/v1/jobs/not-a-uuid",PUBLIC)[0],404)

    def test_role_boundaries(self):
        if REMOTE:
            for path in ("/invoices","/cycles/2027-01/conference","/invoices/INV-DEMO-1/guide/approve",
                         "/invoices/INV-DEMO-1/disputes","/disputes/DSP-DEMO-1/review",
                         "/disputes/DSP-DEMO-1/decision","/knowledge/ask","/agent/ask"):
                self.assertEqual(request("POST","/api/v1"+path,PUBLIC,{})[0],403,path)
            self.assertEqual(request("GET","/api/v1/invoices","ccm-lab-operator-demo")[0],401)
            self.assertEqual(request("GET","/api/v1/invoices/INV-DEMO-TEST-FAR27/results",PUBLIC)[0],200)
            self.assertEqual(request("GET","/api/v1/invoices/INV-DEMO-TEST-FAR27/guide",PUBLIC)[0],200)
        else:
            self.assertEqual(request("POST","/api/v1/jobs/agent",PUBLIC,{})[0],401)
            self.assertEqual(request("POST","/api/v1/jobs/knowledge",OPERATOR,{})[0],401)
            self.assertEqual(request("POST","/api/v1/invoices",OPERATOR,{})[0],400)

    def test_db_privileges(self):
        with connect() as conn,conn.cursor() as c:
            c.execute("""SELECT has_table_privilege(current_user,'public.invoice','INSERT') AS invoice_write,
             has_table_privilege(current_user,'public.ai_job','INSERT') AS queue_insert,
             has_table_privilege(current_user,'public.ai_job','UPDATE') AS queue_update,
             has_table_privilege(current_user,'public.document_chunk','SELECT') AS chunk_read""")
            row=c.fetchone()
        self.assertEqual(row,{"invoice_write":not REMOTE,"queue_insert":True,
                              "queue_update":not REMOTE,"chunk_read":not REMOTE})

if __name__=="__main__":
    unittest.main(verbosity=2)
