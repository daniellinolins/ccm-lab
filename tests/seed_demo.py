"""Create one dedicated fictitious demo, without invoking the LLM."""
from acceptance_fase5a import invoice, request

def main():
    body = invoice("FAR27")
    # Same fixture consumed by existing phase 5B and 7 tests, exact payload.
    status, data = request("POST", "/invoices", body)
    if status not in (200, 201):
        raise RuntimeError(f"Demo receipt failed: {status} {data}")
    status, data = request("POST", "/cycles/2027-01/conference")
    if status != 200:
        raise RuntimeError(f"Demo conference failed: {status} {data}")
    status, data = request("GET", "/invoices/" + body["id"] + "/results")
    if status != 200 or data["totals"]["approved_cents"] != 2800:
        raise RuntimeError(f"Unexpected demo result: {status} {data}")
    print("Demo ready:", body["id"], data["totals"])

if __name__ == "__main__":
    main()
