"""Offline invocation of the existing retrieval/RAG/agent pipeline; synthetic benchmark only."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
from statistics import mean

ROOT = Path(__file__).resolve().parent / "evaluation"

def key(row):
    return tuple(row.get(k) for k in ("document_id", "version", "section"))

def rank_metrics(rows, gold, k):
    expected = {tuple(g) for g in gold}
    if not expected or k < 1:
        raise ValueError("Nonempty gold and positive K required")
    seen = set()
    first = 0
    for rank, row in enumerate(rows[:k], 1):
        item = key(row)
        if item in expected:
            seen.add(item)
            first = first or rank
    return {"precision": len(seen)/k, "recall": len(seen)/len(expected),
            "mrr": 1/first if first else 0.0}

def live_checks(case, result):
    expected = case["live"]
    citations = result.get("citations", [])
    gold = {tuple(g) for g in case["gold"]}
    valid = [c for c in citations if c.get("source_type") == "synthetic" and
             key(c) in gold and isinstance(c.get("quote"), str) and c["quote"].strip()]
    covered = {key(c) for c in valid}
    checks = {"status": result.get("status") == expected["status"]}
    if gold:
        checks["citations"] = bool(citations) and len(valid) == len(citations) and covered == gold
        checks["verification"] = result.get("reason") == "citations_verified"
    else:
        checks["citations"] = not citations
        checks["verification"] = result.get("reason") in (
            {"access_denied"} if expected["status"] == "denied"
            else {"model_abstained", "no_retrieval", "no_substantive_context"})
    if "numbers" in expected:
        # Exact integer tokens, not substring matches. This is a proxy, not semantic entailment.
        tokens = set(re.findall(r"(?<![\w.,])\d+(?![\w.,]\d|\w)", result.get("answer", "")))
        checks["expected_numbers"] = set(expected["numbers"]) <= tokens
    if "totals" in expected:
        facts = result.get("facts") or {}
        totals = facts.get("totals") or {}
        checks["facts"] = all(type(totals.get(k)) is int and totals[k] == v
                              for k,v in expected["totals"].items())
        trace = result.get("tool_trace") or []
        checks["tools"] = (len(trace) == len(expected["tools"]) and
                           sorted(t.get("name","") for t in trace) == sorted(expected["tools"]) and
                           all(t.get("status") == "executed" and
                               t.get("arguments") == {"invoice_id": case["invoice_id"]} for t in trace))
    return checks, len(valid), len(citations)

def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".evaluation-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2, allow_nan=False)
            file.write("\n")
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)

def rate(rows, check):
    applicable = [r for r in rows if check in r["checks"]]
    return {"passed": sum(r["checks"][check] for r in applicable), "total": len(applicable)}

def evaluate_retrieval(cases, k):
    from embeddings import Embedder, MODEL_ID, connect
    from retrieval import keyword_search, vector_search
    embedder = Embedder()
    rows = []
    with connect() as conn:
        for case in cases:
            if case["kind"] != "rag" or not case["gold"]:
                continue
            args = (case["scope"], "synthetic", case["role"], case["as_of"], k, False)
            row = {"id": case["id"]}
            for name in ("keyword","semantic"):
                start = time.monotonic()
                if name == "keyword":
                    found = keyword_search(conn, case["question"], *args)
                else:
                    vector,_,_ = embedder.encode([case["question"]], kind="query")[0]
                    found = vector_search(conn, vector, *args)
                row[name] = rank_metrics(found, case["gold"], k) | {
                    "seconds": round(time.monotonic()-start,3)}
            rows.append(row)
            print(case["id"], "keyword", row["keyword"]["recall"],
                  "semantic", row["semantic"]["recall"], flush=True)
    summary = {method:{metric:mean(r[method][metric] for r in rows)
                       for metric in ("precision","recall","mrr","seconds")}
               for method in ("keyword","semantic")}
    return {"embedding_model": MODEL_ID, "top_k": k, "cases": rows, "metrics": summary}

def evaluate_live(cases):
    import rag
    import agent
    rows = []
    model = None
    for case in cases:
        if "live" not in case:
            continue
        start = time.monotonic()
        expected = case["live"]["status"]
        row = {"id":case["id"], "kind":case["kind"], "expected":expected}
        try:
            if case["kind"] == "rag":
                result = rag.run(case["question"], case["scope"], source="synthetic",
                                 role=case["role"], as_of=case["as_of"])
            else:
                result = agent.run(case["invoice_id"],case["question"])
            checks, good, total = live_checks(case,result)
            row.update(status=result.get("status","unknown"), checks=checks,
                       citation_matches=good, citation_count=total,
                       prompt_version=result.get("prompt_version"))
            print(case["id"], "reason:", result.get("reason", "unknown"), flush=True)
            if result.get("model"):
                if model is not None and model != result["model"]:
                    raise RuntimeError("Model changed during evaluation")
                model = result["model"]
        except Exception as exc:
            # No exception messages, raw data, private content or tokens in the published file.
            checks = {"status":False, "citations":False, "verification":False}
            for field, check in (("numbers","expected_numbers"),("totals","facts"),("tools","tools")):
                if field in case["live"]:
                    checks[check] = False
            row.update(status="error", checks=checks, citation_matches=0, citation_count=0)
            print(case["id"], type(exc).__name__, flush=True)
        row["passed"] = all(row["checks"].values())
        row["seconds"] = round(time.monotonic()-start,3)
        rows.append(row)
        print(case["id"], row["status"], "PASS" if row["passed"] else "FAIL",
              row["seconds"], "s", flush=True)
    total = sum(r["citation_count"] for r in rows)
    return {"model":model, "cases":rows, "metrics":{
        "automatic_pass":{"passed":sum(r["passed"] for r in rows),"total":len(rows)},
        "status":rate(rows,"status"),
        "abstention":{"passed":sum(r["passed"] for r in rows if r["expected"]=="insufficient"),
                      "total":sum(r["expected"]=="insufficient" for r in rows)},
        "citation_matches":{"passed":sum(r["citation_matches"] for r in rows),"total":total},
        "citation_coverage":rate([r for r in rows if r["expected"] in ("grounded","conflict")],"citations"),
        "tools":rate(rows,"tools"),"facts":rate(rows,"facts"),
        "mean_seconds":mean(r["seconds"] for r in rows)}}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("retrieval","live","all"), default="retrieval")
    args = parser.parse_args()
    if os.getenv("LAB_MODE","local") != "local":
        parser.error("Evaluation is local only")
    raw = (ROOT/"cases.json").read_bytes()
    dataset = json.loads(raw)
    for stage in ("retrieval","live") if args.stage=="all" else (args.stage,):
        result = (evaluate_retrieval(dataset["cases"],dataset["top_k"]) if stage=="retrieval"
                  else evaluate_live(dataset["cases"]))
        data = {"schema":1,"stage":stage,"dataset_version":dataset["version"],
                "dataset_sha256":hashlib.sha256(raw).hexdigest(),
                "generated_at":datetime.now(timezone.utc).isoformat()} | result
        atomic_json(ROOT/"reports"/(stage+".json"),data)
        print(json.dumps(data["metrics"],ensure_ascii=False,indent=2),flush=True)

if __name__ == "__main__":
    main()
