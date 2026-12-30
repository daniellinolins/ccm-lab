@'
import sys
import json

sys.path.insert(0, "/app/tests")

from acceptance_fase5b import BODY
from agent import (
    invoice_results,
    invoice_policy,
    final_messages,
    chat,
    verify,
    SCHEMA
)

snapshot = invoice_results(BODY["invoice_id"])
rows = invoice_policy(snapshot)

print("EVIDENCE:", json.dumps(rows, ensure_ascii=True), flush=True)

response = chat(
    final_messages(BODY["question"], snapshot, rows),
    SCHEMA
)

print("MODEL RESPONSE:")
print(json.dumps(response, indent=2, ensure_ascii=True))

try:
    result = verify(response, rows)
    print("VALIDATION RESULT:", result)
except Exception as exc:
    print("VALIDATION ERROR:", str(exc))
'@ | docker compose exec -T -e LLM_DIAGNOSTICS=1 api python -