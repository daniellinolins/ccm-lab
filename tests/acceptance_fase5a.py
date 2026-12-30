"""HTTP + PostgreSQL acceptance: exact fictitious calculations, no LLM."""
import json
import os
import sys
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError

BASE="http://127.0.0.1:8000/api/v1"
OPERATOR=os.environ["LAB_OPERATOR_TOKEN"]
PUBLIC=os.environ["LAB_API_TOKEN"]

def request(method,path,body=None,token=OPERATOR):
    headers={"Content-Type":"application/json"}
    if token: headers["Authorization"]="Bearer "+token
    try:
        with urlopen(Request(BASE+path,method=method,headers=headers,
                             data=json.dumps(body).encode() if body is not None else None),timeout=30) as resp:
            return resp.code,json.load(resp)
    except HTTPError as exc:
        return exc.code,json.load(exc)

def invoice(suffix,area="FAR",service="DEMO-MED-01",year="2027",quantity=2,unit=1600,
            auth="AUTO",support="DOC-DEMO-TEST",lines=None):
    cycle=year+("-01" if year=="2027" else "-12")
    if auth=="AUTO": auth="AUTH-DEMO-"+area+"-"+year
    return {"id":"INV-DEMO-TEST-"+suffix,"provider_id":"DEMO-"+area+"-01",
            "area_code":area,"cycle_id":cycle,"channel":"api",
            "lines":lines if lines is not None else [{"id":"L1","service_code":service,
                "service_date":cycle+"-12","authorisation_ref":auth,"support_ref":support,
                "quantity":quantity,"claimed_unit_cents":unit}]}

class ConferenceAcceptance(unittest.TestCase):
    def receive(self,b):
        status,res=request("POST","/invoices",b)
        self.assertIn(status,[200,201],res)
        return res

    def result(self,b):
        status,res=request("GET","/invoices/"+b["id"]+"/results")
        self.assertEqual(status,200,res)
        return res

    def confer(self,cycle):
        status,res=request("POST","/cycles/"+cycle+"/conference")
        self.assertEqual(status,200,res)
        return res

    def process(self,b):
        self.receive(b)
        self.confer(b["cycle_id"])
        return self.result(b)

    def test_2027_cap_and_evidence(self):
        b=invoice("FAR27")
        r=self.process(b)
        self.assertEqual(r["totals"]["claimed_cents"],3200)
        self.assertEqual(r["totals"]["approved_cents"],2800)
        self.assertEqual(r["totals"]["difference_cents"],400)
        line=r["lines"][0]
        self.assertEqual(line["reason_code"],"DEMO-TETO")
        self.assertEqual(line["rule"]["document_id"],"LAB-FAR")
        self.assertEqual(line["rule"]["version"],"2.0")
        self.assertTrue(line["rule"]["section_ref"].startswith("§2"))

    def test_2026_cap_and_version(self):
        r=self.process(invoice("FAR26",year="2026"))
        self.assertEqual(r["totals"]["approved_cents"],2400)
        self.assertEqual(r["lines"][0]["rule"]["version"],"1.0")

    def test_other_areas(self):
        for area,code,cap in [("MCDT","DEMO-EXA-01",2500),("CRD","DEMO-CRD-01",800),
                              ("TER","DEMO-TER-01",1500),("DIA","DEMO-DIA-01",5000),
                              ("CCI","DEMO-CCI-01",3500)]:
            with self.subTest(area=area):
                r=self.process(invoice(area,area,code,unit=cap+100,quantity=1))
                self.assertEqual(r["totals"]["approved_cents"],cap)
                self.assertEqual(r["lines"][0]["rule"]["document_id"],"LAB-"+area)

    def test_missing_authorisation(self):
        r=self.process(invoice("NOAUTH",auth=None))
        self.assertEqual(r["invoice"]["status"],"manual_review")
        self.assertEqual(r["lines"][0]["reason_code"],"DEMO-AUT")
        self.assertIsNone(r["totals"]["approved_cents"])

    def test_wrong_area_authorisation(self):
        r=self.process(invoice("WRONGAUTH",auth="AUTH-DEMO-MCDT-2027"))
        self.assertEqual(r["lines"][0]["reason_code"],"DEMO-AUT")

    def test_missing_support(self):
        r=self.process(invoice("NODOC",support=None))
        self.assertEqual(r["lines"][0]["reason_code"],"DEMO-DOC")
        self.assertIsNone(r["lines"][0]["approved_cents"])

    def test_idempotent_receive_and_changed_payload_conflict(self):
        b=invoice("IDEMP")
        self.receive(b)
        status,res=request("POST","/invoices",b)
        self.assertEqual(status,200,res)
        self.assertTrue(res["duplicate"])
        self.assertEqual(len(self.result(b)["lines"]),1)
        b["lines"][0]["quantity"]=3
        self.assertEqual(request("POST","/invoices",b)[0],409)

    def test_conference_repeat_no_duplicate_results(self):
        b=invoice("RERUN")
        r=self.process(b)
        repeat=self.confer(b["cycle_id"])
        self.assertEqual(repeat["processed_lines"],0)
        self.assertEqual(r,self.result(b))

    def test_mixed_invoice_not_totally_approved(self):
        b=invoice("MIXED")
        b["lines"].append(dict(b["lines"][0],id="L2",support_ref=None))
        r=self.process(b)
        self.assertEqual(r["invoice"]["status"],"manual_review")
        self.assertIsNone(r["totals"]["approved_cents"])
        self.assertEqual(r["totals"]["validated_subtotal_cents"],2800)
        self.assertEqual(r["totals"]["claimed_cents"],6400)

    def test_wrong_catalogue_rejected(self):
        b=invoice("BADCATA",service="DEMO-EXA-01")
        self.assertEqual(request("POST","/invoices",b)[0],400)
        self.assertEqual(request("GET","/invoices/"+b["id"]+"/results")[0],404)

    def test_public_and_missing_token_denied(self):
        b=invoice("RESTRICTED")
        for token in [PUBLIC,None]:
            self.assertEqual(request("POST","/invoices",b,token=token)[0],401)
            self.assertEqual(request("GET","/invoices/"+b["id"]+"/results",token=token)[0],401)
            self.assertEqual(request("POST","/cycles/2027-01/conference",token=token)[0],401)

    def test_unknown_invoice(self):
        self.assertEqual(request("GET","/invoices/INV-DEMO-NEVER-EXISTS/results")[0],404)

if __name__=="__main__":
    unittest.main(verbosity=2)
