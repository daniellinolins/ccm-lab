"""HTTP + PostgreSQL acceptance: local persists two unique fictitious versions, remote only reads."""
import base64,json,os,sys,unittest,uuid
from urllib.request import Request,urlopen
from urllib.error import HTTPError
sys.path.insert(0,"/app")
REMOTE=os.getenv("LAB_MODE")=="remote"
TOKEN=os.environ["LAB_REMOTE_TOKEN" if REMOTE else "LAB_OPERATOR_TOKEN"]
P="/api/v1/library"
def req(method,path,body=None,token=TOKEN):
    headers={"Content-Type":"application/json"}
    if token:headers["Authorization"]="Bearer "+token
    try:
        with urlopen(Request("http://127.0.0.1:8000"+path,method=method,headers=headers,data=json.dumps(body).encode() if body is not None else None),timeout=600) as r:
            return r.status,json.loads(r.read())
    except HTTPError as e:return e.code,json.loads(e.read())
class Tests(unittest.TestCase):
    def expect(self,method,path,code,body=None,token=TOKEN):
        status,res=req(method,path,body,token);self.assertEqual(status,code,res);return res
    def test_list_and_auth(self):
        self.expect("GET",P,401,token=None)
        r=self.expect("GET",P+"?q=LAB-FAR",200)
        self.assertTrue(r["items"])
        self.assertTrue(all(x["document_id"]=="LAB-FAR" for x in r["items"]))
        self.expect("GET",P+"?page=0",400)
        row=r["items"][0]
        self.assertTrue(self.expect("GET",P+"/"+str(row["version_id"])+"/chunks",200)["items"])
        if REMOTE:
            self.assertFalse(self.expect("GET",P+"?q=HIST-FAR",200)["items"])
            self.assertFalse(self.expect("GET",P+"?area=TEST",200)["items"])
            self.expect("POST",P,403,{})
            self.expect("POST",P+"/"+str(row["version_id"])+"/publish",403,{"confirm":True})
        else:self.expect("POST",P,401,{},os.environ["LAB_API_TOKEN"])
    @unittest.skipIf(REMOTE,"remote read only")
    def test_version_lifecycle(self):
        from retrieval import keyword_search
        from conference import connect
        tag=uuid.uuid4().hex[:12].upper();doc="LAB-UP-TEST-"+tag
        def upload(version,start,code):
            b=dict(document_id=doc,title="Protocolo Aurora "+tag,area="ALL",version=version,valid_from=start,valid_to=None,filename="aurora.md",content_base64=base64.b64encode(("DOCUMENTO FICTÍCIO\n\n## Regra\nCódigo de confirmação Aurora: "+code+".").encode()).decode(),confirm=True)
            vid=self.expect("POST",P,201,b)["version_id"]
            self.expect("POST",P,409,b)
            return P+"/"+str(vid),vid
        def search(day):
            with connect() as conn:return keyword_search(conn,"Aurora","ALL","synthetic","public_demo",day,5,document_id=doc)
        def advance(path,action,state):
            self.assertEqual(self.expect("POST",path+"/"+action,200,{"confirm":True})["state"],state)
        path,vid=upload("1.0","2028-01-01","VERDE")
        self.expect("POST",path+"/publish",409,{"confirm":True})
        self.assertFalse(search("2028-06-01"))
        advance(path,"process","processed")
        self.assertTrue(self.expect("GET",path+"/chunks",200)["items"])
        self.assertFalse(search("2028-06-01"))
        advance(path,"index","indexed")
        row=self.expect("GET",path,200);self.assertGreater(row["chunks"],0);self.assertEqual(row["chunks"],row["embeddings"])
        self.assertFalse(search("2028-06-01"))
        advance(path,"publish","published")
        self.assertEqual({r["version"] for r in search("2028-06-01")},{"1.0"})
        path2,vid2=upload("2.0","2029-01-01","AZUL")
        with connect() as conn,conn.cursor() as c:
            c.execute("SELECT version_id FROM library_public_inventory WHERE document_id=%s",(doc,))
            self.assertEqual(c.fetchall(),[(vid,)])
        advance(path2,"process","processed");advance(path2,"index","indexed");advance(path2,"publish","published")
        self.assertEqual(self.expect("GET",path,200)["valid_to"],"2028-12-31")
        self.assertEqual({r["version"] for r in search("2028-06-01")},{"1.0"})
        self.assertEqual({r["version"] for r in search("2029-06-01")},{"2.0"})
        path3,_=upload("3.0","2030-01-01","ROXO")
        advance(path3,"reject","rejected")
        self.assertEqual(self.expect("GET",path3,200)["state"],"rejected")
        self.expect("POST",path3+"/process",409,{"confirm":True})
        self.assertEqual({r["version"] for r in search("2030-06-01")},{"2.0"})
if __name__=="__main__":unittest.main(verbosity=2)
