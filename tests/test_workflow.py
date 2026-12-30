"""Pure logic tests, no DB or LLM."""
import pathlib
import sys
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "api"))
sys.path.insert(0, "/app")
from workflow import candidate, approval, draft_text, BusinessError

LINE = {"status": "validated", "approved_cents": 2800, "dispute_status": None,
        "human_decision": None, "guide_id": None}

class WorkflowTests(unittest.TestCase):
    def test_total_from_validated_lines(self):
        self.assertEqual(candidate([LINE, dict(LINE, approved_cents=200)]), (3000, None))

    def test_no_partial_guide(self):
        for line in (dict(LINE, status="pending"), dict(LINE, status="manual_review", approved_cents=None)):
            self.assertEqual(candidate([LINE, line]), (None, "invoice_not_fully_validated"))

    def test_empty_invoice(self):
        self.assertEqual(candidate([]), (None, "invoice_not_fully_validated"))

    def test_open_dispute_blocks(self):
        for state in ("open", "review"):
            self.assertEqual(candidate([dict(LINE, dispute_status=state)]), (None, "dispute_requires_review"))

    def test_review_required_keeps_block(self):
        self.assertEqual(candidate([dict(LINE, dispute_status="closed", human_decision="review_required")]),
                         (None, "dispute_requires_review"))

    def test_maintained_result_allows_guide(self):
        self.assertEqual(candidate([dict(LINE, dispute_status="closed", human_decision="maintain_result")]), (2800, None))

    def test_result_already_in_guide(self):
        self.assertEqual(candidate([dict(LINE, guide_id="GUIDE-EXISTING")]), (None, "result_already_in_guide"))

    def test_explicit_confirmation(self):
        for value in (False, None, "true", 1):
            with self.assertRaises(BusinessError):
                approval({"confirm": value, "note": "Test", "expected_total_cents": 2800}, guide=True)

    def test_valid_approval(self):
        self.assertEqual(approval({"confirm": True, "note": " Test ", "expected_total_cents": 2800}, guide=True), (2800, "Test"))

    def test_bad_approval_fields(self):
        with self.assertRaises(BusinessError):
            approval({"confirm": True, "note": "Test", "expected_total_cents": 2800, "actor": "admin"}, guide=True)

    def test_decision_is_bounded(self):
        self.assertEqual(approval({"confirm": True, "note": "Test", "decision": "review_required"}), ("review_required", "Test"))
        with self.assertRaises(BusinessError):
            approval({"confirm": True, "note": "Test", "decision": "pay_now"})

    def test_draft_never_invents_approved_value(self):
        line = dict(LINE, line_id="L1", claimed_cents=3200, approved_cents=None, reason_code="DEMO-AUT",
                    document_id=None, version=None, section_ref=None)
        result = draft_text("INV-DEMO-TEST", line)
        self.assertIn("pendente de revisão", result)
        self.assertIn("sem envio", result)
        self.assertNotIn("None cêntimos", result)

if __name__ == "__main__":
    unittest.main(verbosity=2)
