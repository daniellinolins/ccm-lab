"""Pure validation/state serialization; no PostgreSQL or LLM calls."""
import sys
import unittest
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path
sys.path.insert(0,"/app")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"api"))
import jobs
import worker

RAG={"question":"teto fictício", "scope":"FAR","as_of":"2027-01-12"}
AGENT={"invoice_id":"INV-DEMO-1","question":"Explique a regra"}

class JobTests(unittest.TestCase):
    def assert_rejected(self, kind, body, code, status=400):
        with self.assertRaises(jobs.JobError) as err:
            jobs.validate(kind,body)
        self.assertEqual((err.exception.code,err.exception.status),(code,status))

    def test_valid_knowledge_defaults(self):
        value=jobs.validate("knowledge",RAG)
        self.assertEqual(value["source"],"synthetic")
        self.assertEqual(value["top_k"],5)
        self.assertNotIn("role",value)

    def test_analyst_forbidden(self):
        self.assert_rejected("knowledge",dict(RAG,role="analyst"),"client_cannot_set_role",403)
        self.assert_rejected("knowledge",dict(RAG,source="historical"),"access_denied",403)
        self.assert_rejected("knowledge",dict(RAG,scope="TEST"),"access_denied",403)

    def test_invalid_rag_arguments(self):
        for body in (dict(RAG,as_of="2027-02-31"),dict(RAG,top_k=True),dict(RAG,include_common="yes")):
            self.assert_rejected("knowledge",body,"invalid_request")
        self.assert_rejected("knowledge",dict(RAG,extra=1),"invalid_fields")

    def test_agent_arguments(self):
        self.assertEqual(jobs.validate("agent",AGENT),AGENT)
        self.assert_rejected("agent",dict(AGENT,invoice_id="REAL-1"),"only_fictional_demo_identifiers")
        self.assert_rejected("agent",dict(AGENT,question=" "),"invalid_question")

    def test_worker_validates_before_call(self):
        def forbidden(*args): self.fail("Executor called for invalid job")
        self.assertEqual(worker.process({"kind":"knowledge","payload":dict(RAG,source="historical")},forbidden),(None,"invalid_job"))
    def test_worker_preserves_abstention(self):
        result={"status":"insufficient","citations":[]}
        self.assertEqual(worker.process({"kind":"knowledge","payload":RAG},lambda k,p:result),(result,None))

    def test_worker_provider_failure(self):
        from rag import ProviderUnavailable
        def fail(k,p): raise ProviderUnavailable("secret details")
        self.assertEqual(worker.process({"kind":"agent","payload":AGENT},fail),(None,"llm_unavailable"))

    def test_public_serialization(self):
        uid=uuid4()
        self.assertEqual(jobs.public({"id":uid,"created_at":datetime(2027,1,1,tzinfo=timezone.utc)})["id"],str(uid))

if __name__=="__main__":
    unittest.main(verbosity=2)
