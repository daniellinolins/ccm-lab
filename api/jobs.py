"""Bounded persistent demo queue. No business mutations, no automatic retries."""
from datetime import datetime
import os
import re
import uuid

ACTIVE_LIMIT = 3
REMOTE_WINDOW_LIMIT = 6
ENQUEUE_LOCK = 202707
WORKER_LOCK = 202708

class JobError(ValueError):
    def __init__(self, code, status=400):
        self.code, self.status = code, status
        super().__init__(code)

def connect(**kwargs):
    import psycopg
    from psycopg.rows import dict_row
    return psycopg.connect(host=os.environ["DB_HOST"], dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        connect_timeout=5, row_factory=dict_row, **kwargs)

def validate(kind, body):
    if not isinstance(body, dict):
        raise JobError("invalid_json")
    if kind == "knowledge":
        from rag import validate_request
        if "role" in body:
            raise JobError("client_cannot_set_role", 403)
        if set(body) - {"question","scope","source","as_of","top_k","include_common","document_id"}:
            raise JobError("invalid_fields")
        if type(body.get("include_common", False)) is not bool:
            raise JobError("invalid_request")
        try:
            allowed = validate_request(body.get("question"), body.get("scope"),
                body.get("source","synthetic"), "public_demo", body.get("as_of"), body.get("top_k",5))
        except ValueError:
            raise JobError("invalid_request") from None
        if not allowed:
            raise JobError("access_denied",403)
        result={"question":body["question"].strip(),"scope":body["scope"],"source":"synthetic",
                "as_of":body["as_of"],"top_k":body.get("top_k",5),"include_common":body.get("include_common",False)}
        if "document_id" in body:
            doc=body["document_id"]
            if not isinstance(doc,str) or not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,79}",doc): raise JobError("invalid_document_id")
            result["document_id"]=doc
        return result
    if kind == "agent":
        from conference import identifier, BusinessError
        if set(body) != {"invoice_id","question"}:
            raise JobError("invalid_fields")
        try:
            invoice_id = identifier(body["invoice_id"],"INV-DEMO-")
        except BusinessError as exc:
            raise JobError(exc.code,exc.status) from None
        if not isinstance(body["question"],str) or not 1 <= len(body["question"].strip()) <= 500:
            raise JobError("invalid_question")
        return {"invoice_id":invoice_id,"question":body["question"].strip()}
    raise JobError("invalid_kind")

def enqueue(kind, owner_scope, body):
    from psycopg.types.json import Jsonb
    payload = validate(kind, body)
    job_id = uuid.uuid4()
    with connect() as conn, conn.cursor() as cur:
        # Serialize admission across both API containers; limits are global, not per process.
        cur.execute("SELECT pg_advisory_xact_lock(%s)",(ENQUEUE_LOCK,))
        if kind == "agent":
            cur.execute("SELECT 1 FROM invoice WHERE id=%s",(payload["invoice_id"],))
            if cur.fetchone() is None:
                raise JobError("invoice_not_found",404)
        cur.execute("SELECT count(*) AS n FROM ai_job WHERE status IN ('queued','running')")
        if cur.fetchone()["n"] >= ACTIVE_LIMIT:
            raise JobError("queue_full",429)
        if owner_scope == "remote":
            cur.execute("""SELECT count(*) AS n FROM ai_job WHERE owner_scope='remote'
                AND created_at >= now()-interval '10 minutes'""")
            if cur.fetchone()["n"] >= REMOTE_WINDOW_LIMIT:
                raise JobError("rate_limited",429)
        cur.execute("""INSERT INTO ai_job(id,owner_scope,kind,status,payload)
            VALUES (%s,%s,%s,'queued',%s) RETURNING id,kind,status,created_at,started_at,finished_at,result,error_code""",
            (job_id,owner_scope,kind,Jsonb(payload)))
        return public(cur.fetchone())

def public(row):
    # No prompts, owner scope or other jobs returned. ID is an unguessable capability.
    return {key: (str(value) if isinstance(value,uuid.UUID) else value.isoformat() if isinstance(value,datetime) else value)
            for key,value in row.items()}

def read(job_id, owner_scope):
    try:
        job_id = uuid.UUID(str(job_id))
    except (ValueError,TypeError):
        raise JobError("job_not_found",404) from None
    with connect() as conn, conn.cursor() as cur:
        cur.execute("""SELECT id,kind,status,created_at,started_at,finished_at,result,error_code
            FROM ai_job WHERE id=%s AND owner_scope=%s AND
            (finished_at IS NULL OR finished_at > now()-interval '24 hours')""",(job_id,owner_scope))
        row = cur.fetchone()
        if row is None:
            raise JobError("job_not_found",404)
        return public(row)

def recover(conn):
    # Called only by the singleton worker after obtaining its session lock.
    with conn.cursor() as cur:
        cur.execute("""UPDATE ai_job SET status='failed',payload=NULL,finished_at=now(),
            error_code='worker_interrupted' WHERE status='running'""")
        return cur.rowcount

def maintenance(conn):
    with conn.cursor() as cur:
        cur.execute("""UPDATE ai_job SET status='failed',payload=NULL,finished_at=now(),
            error_code='queue_expired' WHERE status='queued' AND created_at < now()-interval '60 minutes'""")
        cur.execute("DELETE FROM ai_job WHERE finished_at < now()-interval '24 hours'")

def claim(conn):
    with conn.cursor() as cur:
        cur.execute("""WITH next_job AS (SELECT id FROM ai_job WHERE status='queued'
            ORDER BY created_at,id LIMIT 1 FOR UPDATE SKIP LOCKED)
            UPDATE ai_job j SET status='running',started_at=now() FROM next_job n
            WHERE j.id=n.id RETURNING j.id,j.kind,j.payload""")
        return cur.fetchone()

def finish(conn, job_id, result=None, error=None):
    from psycopg.types.json import Jsonb
    with conn.cursor() as cur:
        cur.execute("""UPDATE ai_job SET status=%s,payload=NULL,result=%s,error_code=%s,finished_at=now()
            WHERE id=%s AND status='running'""",("failed" if error else "succeeded",
            None if error else Jsonb(result),error,job_id))
        if cur.rowcount != 1:
            raise RuntimeError("Job state lost")
