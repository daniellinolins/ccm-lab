"""HTTP + PostgreSQL; fixed dedicated fixture IDs, rerunnable; no LLM."""
import os
import sys
import unittest
sys.path.insert(0, "/app")
from conference import connect
from acceptance_fase5a import invoice, request, OPERATOR, PUBLIC

APPROVER = os.environ["LAB_APPROVER_TOKEN"]
APPROVE = {"confirm": True, "note": "Aprovacao ficticia de teste", "expected_total_cents": 2800}
KEEP = {"confirm": True, "note": "Revisao humana ficticia", "decision": "maintain_result"}
HOLD = dict(KEEP, decision="review_required")


class WorkflowAcceptance(unittest.TestCase):
    def get(self, path, token=OPERATOR):
        code, result = request("GET", path, token=token)
        self.assertEqual(code, 200, result)
        return result

    def post(self, path, body=None, token=OPERATOR, codes=(200,201)):
        code, result = request("POST", path, body, token)
        self.assertIn(code, codes, result)
        return result

    def assert_audit(self, entity, action, actor):
        from psycopg.rows import dict_row
        with connect() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute("SET TRANSACTION READ ONLY")
                cur.execute("SELECT actor,detail FROM audit_event WHERE entity_id=%s AND action=%s",
                            (entity, action))
                rows = cur.fetchall()
        self.assertEqual(len(rows), 1, rows)
        self.assertEqual(rows[0]["actor"], actor)
        self.assertTrue(rows[0]["detail"]["simulated"])

    def prepare(self, suffix, auth="AUTO", lines=None):
        body = invoice("WF-" + suffix, auth=auth, lines=lines)
        self.post("/invoices", body)
        self.post("/cycles/" + body["cycle_id"] + "/conference")
        return "/invoices/" + body["id"]

    def dispute(self, path, suffix):
        did = "DSP-DEMO-TEST-WF-" + suffix
        response = self.post(path + "/disputes", {"id": did, "line_id": "L1", "reason": "Contestacao ficticia"})
        return "/disputes/" + did, response["dispute"]

    def test_guide_approval_and_idempotency(self):
        path = self.prepare("GUIDE")
        before = self.get(path + "/results")
        preview = self.get(path + "/guide")
        self.assertIn(preview["status"], ("ready", "issued"))
        if preview["status"] == "ready":
            self.assertEqual(preview["total_cents"], 2800)
        self.assertEqual(request("POST", path + "/guide/approve", APPROVE, OPERATOR)[0], 401)
        self.assertEqual(request("POST", path + "/guide/approve", APPROVE, PUBLIC)[0], 401)
        self.assertEqual(request("POST", path + "/guide/approve", dict(APPROVE, confirm=False), APPROVER)[0], 400)
        self.assertEqual(request("POST", path + "/guide/approve", dict(APPROVE, expected_total_cents=9999), APPROVER)[0], 409)
        result = self.post(path + "/guide/approve", APPROVE, APPROVER)
        self.assertEqual(result["guide"]["total_cents"], 2800)
        self.assertEqual(result["guide"]["result_ids"], [before["lines"][0]["result_id"]])
        self.assertTrue(result["guide"]["simulated"])
        repeat = self.post(path + "/guide/approve", APPROVE, APPROVER)
        self.assertTrue(repeat["duplicate"])
        self.assertEqual(repeat["guide"], result["guide"])
        self.assert_audit(result["guide"]["id"], "guide.issued", "lab_approver")
        self.assertEqual(self.get(path + "/results"), before)
        code, result = request("POST", path + "/disputes",
            {"id": "DSP-DEMO-TEST-WF-AFTER-GUIDE", "line_id": "L1", "reason": "Nova contestação fictícia"}, OPERATOR)
        self.assertEqual((code,result.get("error")),(409,"guide_already_issued"))

    def test_no_partial_guide(self):
        body = invoice("WF-MIXED")
        body["lines"].append(dict(body["lines"][0], id="L2", support_ref=None))
        self.post("/invoices", body)
        self.post("/cycles/" + body["cycle_id"] + "/conference")
        path = "/invoices/" + body["id"]
        self.assertEqual(self.get(path + "/guide")["reason"], "invoice_not_fully_validated")
        self.assertEqual(request("POST", path + "/guide/approve", APPROVE, APPROVER)[0], 409)

    def test_dispute_maintained_and_guide(self):
        path = self.prepare("KEEP")
        before = self.get(path + "/results")
        dp, dispute = self.dispute(path, "KEEP")
        self.assertIn("MINUTA FICTÍCIA", dispute["draft"])
        self.assertIn("LAB-FAR v2.0", dispute["draft"])
        self.assertEqual(request("POST", dp + "/decision", KEEP, OPERATOR)[0], 401)
        if dispute["status"] != "closed":
            self.assertEqual(self.get(path + "/guide")["reason"], "dispute_requires_review")
            self.assertEqual(request("POST", path + "/guide/approve", APPROVE, APPROVER)[0], 409)
            if dispute["status"] == "open":
                self.assertEqual(request("POST", dp + "/decision", KEEP, APPROVER)[0], 409)
            self.assertEqual(self.post(dp + "/review")["dispute"]["status"], "review")
        decision = self.post(dp + "/decision", KEEP, APPROVER)
        self.assertEqual(decision["dispute"]["status"], "closed")
        self.assertEqual(decision["dispute"]["human_decision"], "maintain_result")
        self.assertTrue(self.post(dp + "/decision", KEEP, APPROVER)["duplicate"])
        self.assertEqual(request("POST", dp + "/decision", HOLD, APPROVER)[0], 409)
        self.assert_audit(dp.rsplit("/", 1)[1], "dispute.opened", "lab_operator")
        self.assert_audit(dp.rsplit("/", 1)[1], "dispute.review_started", "lab_operator")
        self.assert_audit(dp.rsplit("/", 1)[1], "dispute.decided", "lab_approver")
        self.assertEqual(self.post(path + "/guide/approve", APPROVE, APPROVER)["guide"]["total_cents"], 2800)
        self.assertEqual(self.get(path + "/results"), before)
        # Exact retry of the already closed dispute still returns the prior record.
        self.assertTrue(self.post(path + "/disputes", {"id": dp.rsplit("/", 1)[1], "line_id": "L1", "reason": "Contestacao ficticia"})["duplicate"])

    def test_dispute_review_required_remains_blocked(self):
        path = self.prepare("HOLD")
        before = self.get(path + "/results")
        dp, dispute = self.dispute(path, "HOLD")
        if dispute["status"] != "closed":
            self.post(dp + "/review")
        self.post(dp + "/decision", HOLD, APPROVER)
        self.assertEqual(self.get(path + "/guide")["reason"], "dispute_requires_review")
        self.assertEqual(request("POST", path + "/guide/approve", APPROVE, APPROVER)[0], 409)
        self.assertEqual(self.get(path + "/results"), before)

    def test_dispute_idempotency_and_conflict(self):
        path = self.prepare("DUP")
        dp, _ = self.dispute(path, "DUP")
        self.assertTrue(self.post(path + "/disputes", {"id": dp.rsplit("/", 1)[1], "line_id": "L1", "reason": "Contestacao ficticia"})["duplicate"])
        self.assertEqual(request("POST", path + "/disputes", {"id": dp.rsplit("/", 1)[1], "line_id": "L1", "reason": "Outro motivo"})[0], 409)
        self.assertEqual(request("POST", path + "/disputes", {"id": "DSP-DEMO-TEST-WF-DUP-OTHER", "line_id": "L1", "reason": "Outro motivo"})[0], 409)

    def test_access_roles(self):
        path = "/invoices/INV-DEMO-TEST-FAR27/guide"
        for token in (None, PUBLIC, APPROVER):
            self.assertEqual(request("GET", path, token=token)[0], 401)
        self.assertEqual(request("GET", "/disputes/DSP-DEMO-MISSING", token=PUBLIC)[0], 401)
        self.assertEqual(request("GET", "/disputes/DSP-DEMO-MISSING", token=OPERATOR)[0], 404)

if __name__ == "__main__":
    unittest.main(verbosity=2)
