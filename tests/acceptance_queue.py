"""Real PostgreSQL queue integration against a connection-private TEMP table.
No LLM, no persistent jobs, safe alongside the real worker.
"""
from contextlib import nullcontext
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,"/app")
import jobs

BODY={"question":"teto ficticio","scope":"FAR","as_of":"2027-01-12"}
class QueueTests(unittest.TestCase):
    def setUp(self):
        self.conn=jobs.connect()
        self.addCleanup(self.conn.close)
        self.addCleanup(self.conn.rollback)
        self.conn.execute("CREATE TEMP TABLE ai_job (LIKE public.ai_job INCLUDING ALL)")
        self.mock=patch("jobs.connect",return_value=nullcontext(self.conn))
        self.mock.start()
        self.addCleanup(self.mock.stop)

    def test_fifo_finish_scope_and_payload_removed(self):
        a=jobs.enqueue("knowledge","local_knowledge",BODY)
        b=jobs.enqueue("knowledge","remote",BODY)
        # Within one transaction now() is identical; establish explicit FIFO offsets.
        self.conn.execute("UPDATE ai_job SET created_at=now()-interval '1 second' WHERE id=%s",(a["id"],))
        first=jobs.claim(self.conn)
        self.assertEqual(str(first["id"]),a["id"])
        self.assertEqual(jobs.read(a["id"],"local_knowledge")["status"],"running")
        with self.assertRaises(jobs.JobError) as e:
            jobs.read(a["id"],"remote")
        self.assertEqual(e.exception.status,404)
        result={"status":"insufficient","citations":[]}
        jobs.finish(self.conn,first["id"],result)
        self.assertEqual(jobs.read(a["id"],"local_knowledge")["result"],result)
        self.assertIsNone(self.conn.execute("SELECT payload FROM ai_job WHERE id=%s",(a["id"],)).fetchone()["payload"])
        self.assertEqual(str(jobs.claim(self.conn)["id"]),b["id"])

    def test_active_limit(self):
        for i in range(jobs.ACTIVE_LIMIT):
            jobs.enqueue("knowledge","remote",BODY)
        with self.assertRaises(jobs.JobError) as e:
            jobs.enqueue("knowledge","local_knowledge",BODY)
        self.assertEqual((e.exception.code,e.exception.status),("queue_full",429))

    def test_rate_limit(self):
        for i in range(jobs.REMOTE_WINDOW_LIMIT):
            jobs.enqueue("knowledge","remote",BODY)
            row=jobs.claim(self.conn)
            jobs.finish(self.conn,row["id"],{"status":"grounded"})
        with self.assertRaises(jobs.JobError) as e:
            jobs.enqueue("knowledge","remote",BODY)
        self.assertEqual(e.exception.code,"rate_limited")
        self.assertEqual(jobs.enqueue("knowledge","local_knowledge",BODY)["status"],"queued")

    def test_recover_and_expire(self):
        a=jobs.enqueue("knowledge","remote",BODY)
        jobs.claim(self.conn)
        self.assertEqual(jobs.recover(self.conn),1)
        self.assertEqual(jobs.read(a["id"],"remote")["error_code"],"worker_interrupted")
        b=jobs.enqueue("knowledge","remote",BODY)
        self.conn.execute("UPDATE ai_job SET created_at=now()-interval '61 minutes' WHERE id=%s",(b["id"],))
        jobs.maintenance(self.conn)
        self.assertEqual(jobs.read(b["id"],"remote")["error_code"],"queue_expired")
        self.conn.execute("UPDATE ai_job SET finished_at=now()-interval '25 hours' WHERE id=%s",(a["id"],))
        jobs.maintenance(self.conn)
        with self.assertRaises(jobs.JobError):
            jobs.read(a["id"],"remote")

if __name__=="__main__":
    unittest.main(verbosity=2)
