"""Live HTTP tests. Local creates unique synthetic fixtures; remote only reads/denies."""
import json,os,unittest,uuid
from urllib.request import Request,urlopen
from urllib.error import HTTPError
BASE="http://127.0.0.1:8000"
REMOTE=os.getenv("LAB_MODE")=="remote"
TOKEN=os.environ["LAB_REMOTE_TOKEN" if REMOTE else "LAB_OPERATOR_TOKEN"]
P="/api/v1/master/"
def req(method,path,body=None,token=TOKEN):
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    try:
        with urlopen(Request(BASE+path,method=method,headers=headers,data=json.dumps(body).encode() if body is not None else None),timeout=15) as r:
            raw=r.read();return r.status,json.loads(raw) if "application/json" in r.headers.get("Content-Type","") else raw
    except HTTPError as e:
        raw=e.read()
        return e.code,json.loads(raw) if "application/json" in e.headers.get("Content-Type","") else raw
class Tests(unittest.TestCase):
    def expect(self,method,path,code,body=None,token=TOKEN):
        status,res=req(method,path,body,token)
        self.assertEqual(status,code,res)
        return res
    def test_catalogue_and_auth(self):
        self.expect("GET",P+"areas",401,token=None)
        r=self.expect("GET",P+"areas",200)
        self.assertEqual(len(r["items"]),6)
        for ent in ("providers","services","authorisations","cycles"):
            r=self.expect("GET",P+ent,200)
            self.assertTrue(r["items"])
        self.expect("GET",P+"services?area=FAR&enabled=true",200)
        self.expect("GET",P+"providers?area=FAR&q=DEMO-FAR",200)
        self.expect("GET",P+"providers?page=0",400)
    def test_detail_and_spec(self):
        self.expect("GET",P+"providers/DEMO-FAR-01",200)
        self.expect("GET",P+"services/FAR~DEMO-MED-01",200)
        self.expect("GET",P+"providers/DEMO-NOT-FOUND-81B",404)
        doc=self.expect("GET","/openapi.json",200,token=None)
        self.assertEqual(doc["openapi"],"3.0.3")
        self.assertIn("put",doc["paths"][P+"providers/{key}"])
        self.assertIn(b"Explorador OpenAPI",self.expect("GET","/api-reference",200,token=None))
    def test_boundaries(self):
        b={"id":"DEMO-NEVER-WRITE-81B","name":"Never","enabled":True,"areas":["FAR"]}
        if REMOTE:
            self.expect("POST",P+"providers",403,b)
            self.expect("PUT",P+"providers/DEMO-FAR-01",403,b)
        else:
            self.expect("POST",P+"providers",401,b,os.environ["LAB_API_TOKEN"])
            self.expect("POST",P+"areas",409,{"code":"FAR","name":"Farmácias"})
        self.expect("GET",P+"providers/DEMO-NEVER-WRITE-81B",404)
    @unittest.skipIf(REMOTE,"remote read only")
    def test_create_update_relationships_and_disable(self):
        tag=uuid.uuid4().hex[:10].upper()
        pid="DEMO-MASTER-"+tag; sid="DEMO-SRV-"+tag; aid="AUTH-DEMO-"+tag
        provider={"id":pid,"name":"Prestador fictício "+tag,"areas":["FAR"],"enabled":True}
        self.expect("POST",P+"providers",201,provider)
        self.expect("POST",P+"providers",409,provider)
        self.expect("PUT",P+"providers/"+pid,200,provider|{"name":"Prestador atualizado "+tag,"areas":["FAR","MCDT"]})
        self.expect("PUT",P+"providers/"+pid,409,provider)
        service={"area_code":"FAR","service_code":sid,"unit":"unidade","enabled":True}
        self.expect("POST",P+"services",201,service)
        self.expect("PUT",P+"services/FAR~"+sid,200,service|{"unit":"sessão"})
        auth={"id":aid,"provider_id":pid,"area_code":"FAR","service_code":sid,"valid_from":"2027-01-01","valid_to":"2027-01-31","enabled":True}
        self.expect("POST",P+"authorisations",400,auth|{"provider_id":"DEMO-UNKNOWN-"+tag})
        self.expect("POST",P+"authorisations",201,auth)
        self.expect("PUT",P+"authorisations/"+aid,200,auth|{"enabled":False})
        r=self.expect("GET",P+"authorisations?q="+aid,200)
        self.assertFalse(r["items"][0]["enabled"])
        self.expect("PUT",P+"services/FAR~"+sid,409,service|{"unit":"outra"})
        self.expect("PUT",P+"services/FAR~"+sid,200,service|{"unit":"sessão","enabled":False})
        self.expect("PUT",P+"providers/"+pid,200,provider|{"areas":["FAR","MCDT"],"enabled":False})
        self.assertFalse(self.expect("GET",P+"providers/"+pid,200)["enabled"])
    @unittest.skipIf(REMOTE,"remote read only")
    def test_cycle_and_disabled_service(self):
        # Dedicated empty future cycle, never touches the seeded cycles.
        start=int(uuid.uuid4().hex[:5],16)%360
        for offset in range(360):
            n=(start+offset)%360; key=f"{2070+n//12}-{n%12+1:02}"
            code,_=req("GET",P+"cycles/"+key)
            if code==404: break
        else:self.fail("No unused demo future cycle")
        self.expect("POST",P+"cycles",201,{"id":key,"status":"open"})
        tag=uuid.uuid4().hex[:10].upper(); service={"area_code":"FAR","service_code":"DEMO-DIS-"+tag,"unit":"unidade","enabled":False}
        self.expect("POST",P+"services",201,service)
        invoice={"id":"INV-DEMO-DIS-"+tag,"provider_id":"DEMO-FAR-01","area_code":"FAR","cycle_id":key,"channel":"api","lines":[{"id":"L1","service_code":service["service_code"],"service_date":key+"-01","quantity":1,"claimed_unit_cents":100}]}
        r=self.expect("POST","/api/v1/invoices",409,invoice)
        self.assertEqual(r["error"],"service_disabled")
        self.expect("PUT",P+"cycles/"+key,200,{"id":key,"status":"review"})
        self.expect("PUT",P+"cycles/"+key,200,{"id":key,"status":"closed"})
        self.expect("PUT",P+"cycles/"+key,409,{"id":key,"status":"open"})
if __name__=="__main__":unittest.main(verbosity=2)
