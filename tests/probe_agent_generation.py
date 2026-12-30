"""Diagnostic probe: calls generation only, using the same real acceptance case."""
import json
import sys
sys.path.insert(0, "/app")
from acceptance_fase5b import BODY
from agent import invoice_results, invoice_policy, final_messages, chat, verify, SCHEMA, InvalidModelResponse


def main():
    snapshot = invoice_results(BODY["invoice_id"])
    rows = invoice_policy(snapshot)
    print("EVIDENCE:", json.dumps(rows, ensure_ascii=True), flush=True)
    response = chat(final_messages(BODY["question"], snapshot, rows), SCHEMA)
    print("MODEL RESPONSE:", json.dumps(response, ensure_ascii=True, indent=2), flush=True)
    try:
        result = verify(response, rows, snapshot)
    except InvalidModelResponse as exc:
        print("VALIDATION ERROR:", str(exc), flush=True)
        return 1
    if result is None:
        print("VALIDATION RESULT: model_abstained", flush=True)
        return 1
    print("VALIDATION RESULT: grounded", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
