"""Teste de integração HTTP, executado no container API sem dependências extras."""
import json
import os
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8000"
TOKEN = os.environ["LAB_API_TOKEN"]


def get(path, auth=True):
    headers = {"Authorization": f"Bearer {TOKEN}"} if auth else {}
    try:
        with urlopen(Request(BASE + path, headers=headers), timeout=10) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        return exc.code, json.load(exc)


class Phase1Tests(unittest.TestCase):
    def test_health(self):
        status, body = get("/health", False)
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["database"], "ccm_lab")
        self.assertTrue(body["pgvector"])
        self.assertEqual(body["areas"], 6)

    def test_area_list(self):
        status, body = get("/api/v1/areas")
        self.assertEqual(status, 200)
        self.assertEqual({row["code"] for row in body}, {"FAR", "MCDT", "CRD", "TER", "DIA", "CCI"})

    def test_catalogue(self):
        expected = {"FAR": "DEMO-MED-01", "MCDT": "DEMO-EXA-01", "CRD": "DEMO-CRD-01",
                    "TER": "DEMO-TER-01", "DIA": "DEMO-DIA-01", "CCI": "DEMO-CCI-01"}
        for area, service in expected.items():
            with self.subTest(area=area):
                status, body = get(f"/api/v1/areas/{area}/services")
                self.assertEqual(status, 200)
                self.assertEqual(len(body), 1)
                self.assertEqual(body[0]["area_code"], area)
                self.assertEqual(body[0]["service_code"], service)

    def test_provider(self):
        status, body = get("/api/v1/providers/DEMO-FAR-01")
        self.assertEqual(status, 200)
        self.assertEqual(body["areas"], ["FAR"])
        self.assertTrue(body["enabled"])

    def test_authorisation(self):
        status, body = get("/api/v1/authorisations/AUTH-DEMO-1")
        self.assertEqual(status, 200)
        self.assertEqual(body["service_code"], "DEMO-MED-01")
        self.assertEqual(body["valid_from"], "2027-01-01")

    def test_not_found(self):
        for path in ("/api/v1/areas/INVALID/services", "/api/v1/providers/INVALID",
                     "/api/v1/authorisations/INVALID"):
            with self.subTest(path=path):
                self.assertEqual(get(path)[0], 404)

    def test_auth_required(self):
        self.assertEqual(get("/api/v1/areas", False), (401, {"error": "unauthorized"}))

    def test_parameterised_query(self):
        status, body = get("/api/v1/areas/FAR%27%20OR%20%271%27%3D%271/services")
        self.assertEqual(status, 404)
        self.assertEqual(body["error"], "area_not_found")


if __name__ == "__main__":
    unittest.main(verbosity=2)
