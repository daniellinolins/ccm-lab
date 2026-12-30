"""Live HTTP + Ollama + PostgreSQL; requires successful Phase 5A acceptance."""
import json
import os
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "http://127.0.0.1:8000/api/v1"
OP = os.environ["LAB_OPERATOR_TOKEN"]
PUBLIC = os.environ["LAB_API_TOKEN"]
ID = "INV-DEMO-TEST-FAR27"

def request(method, path, body=None, token=OP):
    headers = {"Content-Type": "application/json"}
    if token: headers["Authorization"] = "Bearer " + token
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urlopen(Request(BASE + path, method=method, headers=headers, data=data), timeout=1900) as response:
            return response.status, json.load(response)
    except HTTPError as exc:
        return exc.code, json.load(exc)

BODY = {"invoice_id": ID, "question": "Explique a diferença entre o valor reclamado e o apurado, indicando a regra aplicada."}

class AgentAcceptance(unittest.TestCase):
    def test_missing_and_public_token(self):
        for token in (None, PUBLIC):
            self.assertEqual(request("POST", "/agent/ask", BODY, token)[0], 401)

    def test_reject_extra_fields(self):
        self.assertEqual(request("POST", "/agent/ask", dict(BODY, role="analyst"))[0], 400)

    def test_invalid_invoice(self):
        self.assertEqual(request("POST", "/agent/ask", dict(BODY, invoice_id="REAL-1"))[0], 400)

    def test_live_tool_calls_and_no_mutation(self):
        status, before = request("GET", "/invoices/" + ID + "/results")
        self.assertEqual(status, 200, before)
        self.assertEqual(before["totals"]["approved_cents"], 2800)
        status, result = request("POST", "/agent/ask", BODY)
        self.assertEqual(status, 200, result)
        self.assertEqual(result["status"], "grounded", result)
        self.assertEqual({t["name"] for t in result["tool_trace"]},
                         {"get_invoice_results", "get_invoice_policy"}, result)
        self.assertTrue(all(t["status"]=="executed" and t["arguments"]=={"invoice_id": ID}
                            for t in result["tool_trace"]))
        self.assertEqual(result["facts"], before)
        self.assertEqual(result["facts"]["totals"]["claimed_cents"], 3200)
        self.assertEqual(result["facts"]["totals"]["difference_cents"], 400)
        self.assertTrue(any(c["document_id"]=="LAB-FAR" and c["version"]=="2.0"
                            and c["section"].startswith("§2") for c in result["citations"]), result)
        self.assertTrue(result["requires_human_review"])
        self.assertTrue(result["simulated"])
        self.assertEqual(request("GET", "/invoices/" + ID + "/results"), (200, before))

if __name__ == "__main__":
    unittest.main(verbosity=2)
