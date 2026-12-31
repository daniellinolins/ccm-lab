"""HTTP smoke tests for the guide. Never creates fixtures, jobs or business state."""
import os, unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
BASE="http://127.0.0.1:8000"
REMOTE=os.getenv("LAB_MODE")=="remote"
def req(path,method="GET",token=None,body=None):
    headers={}
    if token:headers["Authorization"]="Bearer "+token
    if body is not None:headers["Content-Type"]="application/json"
    try:
        with urlopen(Request(BASE+path,method=method,headers=headers,data=body),timeout=15) as r:
            return r.status,r.read().decode("utf-8")
    except HTTPError as e:return e.code,e.read().decode("utf-8")
class GuideTests(unittest.TestCase):
    def test_application(self):
        status,html=req("/")
        self.assertEqual(status,200)
        for marker in ('id="tourStart"','id="tourSteps"','id="tourPanel"','id="tourProgress"','id="tourCycle"','/static/tour-ui.js','id="master"','id="library"','id="knowledge"','id="agent"','id="workflow"'):
            self.assertIn(marker,html)
        self.assertEqual('id="remoteMode"' in html,REMOTE)
    def test_script(self):
        status,js=req("/static/tour-ui.js")
        self.assertEqual(status,200)
        for marker in ("function tourLocal","function tourRemote","function tourInvoice","function tourDocument","ccm-tokens-cleared"):
            self.assertIn(marker,js)
        self.assertNotIn('"POST"',js)
        self.assertNotIn("localStorage",js)
        self.assertNotIn("sessionStorage",js)
    def test_documentation(self):
        status,html=req("/docs")
        self.assertEqual(status,200)
        self.assertIn("Demonstração guiada",html)
        self.assertEqual(req("/evaluation")[0],200)
        self.assertEqual(req("/api-reference")[0],200)
    def test_remote_boundary(self):
        self.assertEqual(req("/api/v1/library")[0],401)
        if REMOTE:
            token=os.environ["LAB_REMOTE_TOKEN"]
            self.assertEqual(req("/api/v1/library?q=LAB-FAR",token=token)[0],200)
            # Invalid request bodies and IDs; existing server must reject before any write.
            for path in ("/api/v1/library","/api/v1/master/providers","/api/v1/invoices","/api/v1/cycles/2099-12/conference"):
                self.assertEqual(req(path,"POST",token,b"{}")[0],403,path)
        else:
            token=os.environ["LAB_OPERATOR_TOKEN"]
            self.assertEqual(req("/api/v1/library?q=LAB-FAR",token=token)[0],200)
if __name__=="__main__":unittest.main(verbosity=2)
