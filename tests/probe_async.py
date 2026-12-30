"""Real asynchronous job probe. Never automatically resubmits; opt-in model call."""
import argparse
import time
from acceptance_fase72b import request, PUBLIC, OPERATOR, REMOTE

p=argparse.ArgumentParser()
p.add_argument("--kind",choices=["knowledge","agent"],default="knowledge")
args=p.parse_args()
token=PUBLIC if args.kind=="knowledge" else OPERATOR
payload=({"question":"Qual o teto ficticio do medicamento?","scope":"FAR","as_of":"2027-01-12"} if args.kind=="knowledge"
         else {"invoice_id":"INV-DEMO-TEST-FAR27","question":"Explique a diferenca e indique a regra aplicada."})
started=time.monotonic()
code,job=request("POST","/api/v1/jobs/"+args.kind,token,payload)
assert code==202,(code,job)
print("HTTP 202 in",round(time.monotonic()-started,2),"seconds; job",job["id"],flush=True)
path="/api/v1/jobs/"+job["id"]
if not REMOTE:
    other=OPERATOR if args.kind=="knowledge" else PUBLIC
    assert request("GET",path,other)[0]==404
last=None
while time.monotonic()-started < 3900:
    code,job=request("GET",path,token)
    assert code==200,(code,job)
    if job["status"]!=last:
        print("Status:",job["status"],round(time.monotonic()-started,1),"s",flush=True)
        last=job["status"]
    assert "payload" not in job
    if last=="failed":
        raise RuntimeError(job["error_code"])
    if last=="succeeded":
        result=job["result"]
        print("Result:",result["status"],"citations:",len(result.get("citations",[])),flush=True)
        assert result["status"]=="grounded",result
        assert result["citations"],result
        break
    time.sleep(3)
else:
    raise RuntimeError("Probe timeout; job not resubmitted")
