"""Pure calculation and input-validation tests. No database/model."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"api"))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from conference import calculate,validate_invoice,fingerprint,BusinessError

def body():
    return {"id":"INV-DEMO-UNIT","provider_id":"DEMO-FAR-01","area_code":"FAR",
            "cycle_id":"2027-01","channel":"api",
            "lines":[{"id":"L1","service_code":"DEMO-MED-01","service_date":"2027-01-12",
                      "authorisation_ref":"AUTH-DEMO-1","support_ref":"DOC-DEMO-1",
                      "quantity":2,"claimed_unit_cents":1600}]}

class ConferenceUnitTests(unittest.TestCase):
    def test_ceiling(self):
        self.assertEqual(calculate(2,1600,1400,True,True),
                         {"claimed_cents":3200,"approved_cents":2800,"difference_cents":400,
                          "status":"validated","reason_code":"DEMO-TETO"})

    def test_under_ceiling(self):
        self.assertEqual(calculate(2,1000,1400,True,True)["approved_cents"],2000)
        self.assertIsNone(calculate(2,1000,1400,True,True)["reason_code"])

    def test_missing_authorisation(self):
        result=calculate(2,1600,1400,False,True)
        self.assertEqual(result["reason_code"],"DEMO-AUT")
        self.assertIsNone(result["approved_cents"])

    def test_missing_support(self):
        result=calculate(2,1600,1400,True,False)
        self.assertEqual(result["reason_code"],"DEMO-DOC")
        self.assertEqual(result["status"],"manual_review")

    def test_ambiguous_or_missing_rule(self):
        self.assertEqual(calculate(1,1000,None,True,True)["reason_code"],"DEMO-RULE")

    def test_disabled_provider(self):
        self.assertEqual(calculate(1,1000,1400,True,True,False)["reason_code"],"DEMO-PREST")

    def test_canonical_hash(self):
        a=body()
        b=copy.deepcopy(a)
        b["lines"].append(dict(b["lines"][0],id="L2"))
        c=copy.deepcopy(b); c["lines"].reverse()
        self.assertEqual(fingerprint(validate_invoice(b)),fingerprint(validate_invoice(c)))
        c["lines"][0]["quantity"]=3
        self.assertNotEqual(fingerprint(validate_invoice(b)),fingerprint(validate_invoice(c)))

    def test_bad_values(self):
        for value in [False,-1,0,1.5,"2"]:
            b=body(); b["lines"][0]["quantity"]=value
            with self.assertRaises(BusinessError):
                validate_invoice(b)

    def test_duplicate_line_ids(self):
        b=body(); b["lines"].append(dict(b["lines"][0]))
        with self.assertRaises(BusinessError):
            validate_invoice(b)

    def test_date_outside_cycle(self):
        b=body(); b["lines"][0]["service_date"]="2026-12-10"
        with self.assertRaises(BusinessError):
            validate_invoice(b)

    def test_only_demo_identifiers(self):
        b=body(); b["id"]="REAL-INVOICE-123"
        with self.assertRaises(BusinessError):
            validate_invoice(b)

    def test_missing_optional_refs_are_normalized(self):
        b=body(); del b["lines"][0]["authorisation_ref"]; del b["lines"][0]["support_ref"]
        self.assertIsNone(validate_invoice(b)["lines"][0]["authorisation_ref"])
        self.assertIsNone(validate_invoice(b)["lines"][0]["support_ref"])

if __name__=="__main__":
    unittest.main(verbosity=2)
