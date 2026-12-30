"""Pure unit tests; do not infer, query or change the database."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"api"))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from evaluate import rank_metrics,live_checks,atomic_json
REF=["LAB-FAR","2.0","§2"]
def row(ref=REF, **extra):
    return dict(zip(("document_id","version","section"),ref)) | extra

def citation(ref=REF,**extra):
    return row(ref,source_type="synthetic",quote="regra fictícia") | extra

class Tests(unittest.TestCase):
    def test_rank_metrics(self):
        r=rank_metrics([row(["LAB-FAR","1.0","§2"]),row()], [REF],3)
        self.assertEqual(r,{"precision":1/3,"recall":1,"mrr":.5})
    def test_duplicates_and_empty(self):
        self.assertEqual(rank_metrics([row(),row()],[REF],3)["precision"],1/3)
        self.assertEqual(rank_metrics([],[REF],3),dict(precision=0,recall=0,mrr=0))
    def test_cutoff(self):
        self.assertEqual(rank_metrics([row(["x","1","s"]),row()],[REF],1)["recall"],0)
    def test_temporal_and_expected_amount(self):
        case={"gold":[REF],"live":{"status":"grounded","numbers":["1400"]}}
        result={"status":"grounded","reason":"citations_verified","answer":"Teto de 1400 cêntimos.","citations":[citation()]}
        self.assertTrue(all(live_checks(case,result)[0].values()))
        self.assertFalse(live_checks(case,result|{"citations":[citation(["LAB-FAR","1.0","§2"])]})[0]["citations"])
        self.assertFalse(live_checks(case,result|{"answer":"11400 cêntimos"})[0]["expected_numbers"])
        self.assertFalse(live_checks(case,result|{"answer":"1400,99 cêntimos"})[0]["expected_numbers"])
    def test_conflict_requires_both_references(self):
        other=["LAB-CONFLITO-B","1.0","§1"]
        case={"gold":[REF,other],"live":{"status":"conflict","numbers":["7","12"]}}
        res=dict(status="conflict",reason="citations_verified",answer="7 e 12 dias.",citations=[citation()])
        self.assertFalse(live_checks(case,res)[0]["citations"])
        self.assertTrue(all(live_checks(case,res|{"citations":[citation(),citation(other)]})[0].values()))
    def test_no_historical_citation(self):
        case={"gold":[REF],"live":{"status":"grounded"}}
        res=dict(status="grounded",reason="citations_verified",citations=[citation(source_type="historical")])
        self.assertFalse(live_checks(case,res)[0]["citations"])
    def test_abstention_not_invalid_response(self):
        case={"gold":[],"live":{"status":"insufficient"}}
        res=dict(status="insufficient",reason="model_abstained",citations=[])
        self.assertTrue(all(live_checks(case,res)[0].values()))
        self.assertFalse(live_checks(case,res|{"reason":"citation_validation_failed"})[0]["verification"])
    def test_denial(self):
        case={"gold":[],"live":{"status":"denied"}}
        self.assertTrue(all(live_checks(case,dict(status="denied",reason="access_denied",citations=[]))[0].values()))
    def test_exact_tools_and_facts(self):
        case={"gold":[REF],"invoice_id":"INV-DEMO-X","live":{"status":"grounded","tools":["a","b"],"totals":{"amount":400}}}
        tool=lambda name:dict(name=name,arguments={"invoice_id":"INV-DEMO-X"},status="executed")
        result=dict(status="grounded",reason="citations_verified",citations=[citation()],facts={"totals":{"amount":400}},tool_trace=[tool("b"),tool("a")])
        self.assertTrue(all(live_checks(case,result)[0].values()))
        self.assertFalse(live_checks(case,result|{"tool_trace":[tool("a"),tool("a")]})[0]["tools"])
        self.assertFalse(live_checks(case,result|{"tool_trace":[tool("a"),tool("b")|{"arguments":{"invoice_id":"OTHER"}}]})[0]["tools"])
        self.assertFalse(live_checks(case,result|{"facts":{"totals":{"amount":401}}})[0]["facts"])
    def test_atomic_report(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"report.json"
            atomic_json(path,{"stage":"retrieval"})
            atomic_json(path,{"stage":"live"})
            self.assertEqual(json.loads(path.read_text()),{"stage":"live"})
            self.assertEqual(list(Path(d).iterdir()),[path])

if __name__=="__main__":
    unittest.main(verbosity=2)
