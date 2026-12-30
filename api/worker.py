"""One worker, one model request at a time; supervised by Docker Compose."""
import time
import jobs

def execute(kind, payload):
    if kind == "knowledge":
        from rag import run
        return run(**payload,role="public_demo")
    if kind == "agent":
        from agent import run
        return run(**payload)
    raise ValueError("Invalid job kind")

def process(job, executor=execute):
    from rag import ProviderUnavailable
    from conference import BusinessError
    try:
        # Revalidate stored data as defense in depth.
        payload = jobs.validate(job["kind"],job["payload"])
        return executor(job["kind"],payload),None
    except ProviderUnavailable:
        return None,"llm_unavailable"
    except (BusinessError,jobs.JobError):
        return None,"invalid_job"
    except Exception as exc:
        # Do not log questions, result content, tokens or exception messages.
        print("Job failed:", type(exc).__name__, flush=True)
        return None,"processing_failed"

def main():
    # Keep one dedicated DB session alive for the lifetime of the worker.
    # Autocommit releases each claim immediately, not after inference.
    with jobs.connect(autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s) AS locked",(jobs.WORKER_LOCK,))
            if not cur.fetchone()["locked"]:
                print("Another worker holds the queue lock; exiting.",flush=True)
                return
        print("Worker ready; interrupted jobs:",jobs.recover(conn),flush=True)
        while True:
            jobs.maintenance(conn)
            job=jobs.claim(conn)
            if job is None:
                time.sleep(2)
                continue
            print("Job started:",job["id"],job["kind"],flush=True)
            result,error=process(job)
            jobs.finish(conn,job["id"],result,error)
            print("Job completed:",job["id"],error or "succeeded",flush=True)

if __name__=="__main__":
    main()
