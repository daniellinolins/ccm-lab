"""Read-only live HTTP acceptance; no LLM or database writes."""
import json
import os
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError

BASE="http://127.0.0.1:8000"
REMOTE=os.getenv("LAB_MODE")=="remote"
TOKEN=os.environ["LAB_REMOTE_TOKEN" if REMOTE else "LAB_OPERATOR_TOKEN"]
PATH="/api/v1/invoices/catalog"
def request(path,token=TOKEN,method="GET"):
    headers={"Authorization":"Bearer "+token} if token else {}
    try:
        with urlopen(Request(BASE+path,headers=headers,method=method),timeout=10) as r:
            return r.status,r.read()
    except HTTPError as e:
        return e.code,e.read()

def catalog(query=""):
    status,raw=request(PATH+query)
    if status!=200:
        raise AssertionError((status,raw))
    return json.loads(raw)

class Acceptance(unittest.TestCase):
    def test_ui_links_and_catalog(self):
        code,body=request("/",None)
        self.assertEqual(code,200)
        for marker in (b'data-tab="catalog"',b'id="filterDispute"',b'id="filterGuide"',b'https://github.com/daniellinolins/ccm-lab'):
            self.assertIn(marker,body)
        self.assertIn(b"retrievalCharts",request("/static/evaluation.js",None)[1])
    def test_auth_and_no_write(self):
        self.assertEqual(request(PATH,None)[0],401)
        self.assertEqual(request(PATH,"wrong-token")[0],401)
        self.assertEqual(request(PATH,TOKEN,"POST")[0],403 if REMOTE else 405)
        if not REMOTE:
            self.assertEqual(request(PATH,os.environ["LAB_API_TOKEN"])[0],401)
    def test_invalid_filters(self):
        for suffix in ("?page=0","?page=-1","?page=abc","?status=unknown","?cycle=2027-13",
                       "?guide=ready","?dispute=invalid","?q=x&q=y","?other=1"):
            self.assertEqual(request(PATH+suffix)[0],400,suffix)
    def test_known_invoice_and_filters(self):
        r=catalog("?q=INV-DEMO-TEST-FAR27&area=FAR&cycle=2027-01")
        self.assertEqual(r["page"],1)
        self.assertEqual(r["page_size"],25)
        self.assertTrue(any(x["id"]=="INV-DEMO-TEST-FAR27" for x in r["items"]))
        self.assertTrue(all(x["area_code"]=="FAR" and x["cycle_id"]=="2027-01" for x in r["items"]))
        self.assertEqual(catalog("?q=INV-DEMO-TEST-FAR27&area=CRD")["items"],[])
        self.assertEqual(catalog("?q=%27%20OR%201%3D1--")["items"],[])
    def test_dispute_and_guide_indicators(self):
        for filter_,predicate in (
            ("dispute=any",lambda x:x["dispute_count"]>0),
            ("dispute=active",lambda x:x["active_dispute_count"]>0),
            ("dispute=closed",lambda x:x["dispute_count"]>0 and x["active_dispute_count"]==0),
            ("dispute=none",lambda x:x["dispute_count"]==0),
            ("guide=issued",lambda x:x["guide_issued"] is True),
            ("guide=none",lambda x:x["guide_issued"] is False)):
            self.assertTrue(all(predicate(x) for x in catalog("?"+filter_)["items"]),filter_)
        # Compare catalog aggregates with authoritative existing endpoints (only a few rows).
        sample=catalog("?dispute=any")["items"][:2]+catalog("?guide=issued")["items"][:2]
        for x in sample:
            code,raw=request("/api/v1/invoices/"+x["id"]+"/disputes")
            self.assertEqual(code,200)
            disputes=json.loads(raw)
            self.assertEqual(x["dispute_count"],len(disputes))
            self.assertEqual(x["active_dispute_count"],sum(d["status"] in ("open","review") for d in disputes))
            code,raw=request("/api/v1/invoices/"+x["id"]+"/guide")
            self.assertEqual(code,200)
            self.assertEqual(x["guide_issued"],json.loads(raw)["status"]=="issued")
    def test_pagination(self):
        first,second=catalog("?page=1"),catalog("?page=2")
        self.assertEqual(second["page"],2)
        self.assertLessEqual(len(first["items"]),25)
        self.assertLessEqual(len(second["items"]),25)
        self.assertFalse({x["id"] for x in first["items"]}&{x["id"] for x in second["items"]})
        if not first["has_next"]:
            self.assertEqual(second["items"],[])

if __name__=="__main__": unittest.main(verbosity=2)
