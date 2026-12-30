"""Pure validation and query-plan tests, no DB."""
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"api"))
from master import validate, row_key, split_key, list_rows
from conference import BusinessError
class Args(dict):
    def getlist(self,k): return [self[k]]
class Tests(unittest.TestCase):
    def test_area_scope_fixed(self):
        with self.assertRaises(BusinessError): validate("areas",{"code":"FAR","name":"Farmácias"},True)
        with self.assertRaises(BusinessError): validate("areas",{"code":"NEW","name":"Outra"})
    def test_provider(self):
        d={"id":"DEMO-TEST","name":" Demo ","enabled":True,"areas":["MCDT","FAR"]}
        self.assertEqual(validate("providers",d,True)["areas"],["FAR","MCDT"])
        for v in (d|{"areas":[]},d|{"areas":["FAR","FAR"]},d|{"enabled":"false"},d|{"id":"REAL-1"},d|{"extra":"x"}):
            with self.assertRaises(BusinessError): validate("providers",v)
    def test_service_key(self):
        d=validate("services",{"area_code":"FAR","service_code":"DEMO-TEST","unit":"unidade","enabled":True})
        self.assertEqual(row_key("services",d),"FAR~DEMO-TEST")
        self.assertEqual(split_key("services","FAR~DEMO-TEST"),["FAR","DEMO-TEST"])
    def test_authorisation_date(self):
        d={"id":"AUTH-DEMO-TEST","provider_id":"DEMO-TEST","area_code":"FAR","service_code":"DEMO-TEST","valid_from":"2027-01-01","valid_to":"2027-01-31","enabled":True}
        self.assertEqual(validate("authorisations",d),d)
        with self.assertRaises(BusinessError): validate("authorisations",d|{"valid_to":"2026-12-01"})
    def test_cycle(self):
        self.assertEqual(validate("cycles",{"id":"2030-01","status":"open"},True)["service_month"],"2030-01-01")
        for d in ({"id":"0000-01","status":"open"},{"id":"2030-13","status":"open"},{"id":"2030-01","status":"closed"}):
            with self.assertRaises(BusinessError): validate("cycles",d,True)
    def test_parameterised_lookup(self):
        def query(sql,params):
            self.assertNotIn("' OR 1=1",sql)
            self.assertEqual(params,("' OR 1=1","' OR 1=1","FAR",True,26,25))
            return []
        r=list_rows("providers",Args(q="' OR 1=1",area="FAR",enabled="true",page="2"),query)
        self.assertEqual(r["items"],[])
    def test_invalid_filters(self):
        for args in (Args(page="0"),Args(enabled="maybe"),Args(extra="1")):
            with self.assertRaises(BusinessError): list_rows("providers",args,lambda *_:[])
if __name__=="__main__":unittest.main(verbosity=2)
