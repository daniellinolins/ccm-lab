"""Deterministic simulated guides and human dispute decisions. No LLM writes."""
import json
from conference import BusinessError, identifier, integer, connect, lock_cycle, audit


def fields(body, expected):
    if not isinstance(body, dict) or set(body) != set(expected):
        raise BusinessError("invalid_fields")


def text(value, limit=500):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= limit:
        raise BusinessError("invalid_text")
    return value.strip()


def approval(body, *, guide=False):
    fields(body, {"confirm", "note", "expected_total_cents" if guide else "decision"})
    if body["confirm"] is not True:
        raise BusinessError("confirmation_required")
    note = text(body["note"])
    if guide:
        return integer(body["expected_total_cents"], 0, 30 * 100000 * 100000000), note
    decision = body["decision"]
    if decision not in ("maintain_result", "review_required"):
        raise BusinessError("invalid_decision")
    return decision, note


def candidate(lines):
    """No partial guide, no pending or unresolved disputed result."""
    if not lines or any(l["status"] != "validated" or l["approved_cents"] is None for l in lines):
        return None, "invoice_not_fully_validated"
    if any(l["dispute_status"] in ("open", "review") or l["human_decision"] == "review_required" for l in lines):
        return None, "dispute_requires_review"
    if any(l["guide_id"] is not None for l in lines):
        return None, "result_already_in_guide"
    return sum(l["approved_cents"] for l in lines), None


def approved_audit(cur, action, entity, detail):
    cur.execute("INSERT INTO audit_event(actor,action,entity_id,detail) VALUES (%s,%s,%s,%s::jsonb)",
                ("lab_approver", action, entity, json.dumps(detail, ensure_ascii=False)))


def invoice_context(cur, invoice_id, *, locked=False):
    identifier(invoice_id, "INV-DEMO-")
    cur.execute("SELECT i.id,i.cycle_id,i.provider_id,i.status,c.status AS cycle_status FROM invoice i JOIN cycle c ON c.id=i.cycle_id WHERE i.id=%s", (invoice_id,))
    inv = cur.fetchone()
    if not inv:
        raise BusinessError("invoice_not_found", 404)
    cycle_status = lock_cycle(cur, inv["cycle_id"]) if locked else inv["cycle_status"]
    cur.execute("""SELECT l.external_line_id AS line_id,r.id AS result_id,
       COALESCE(r.status,'pending') AS status,r.approved_cents,r.claimed_cents,r.reason_code,
       v.document_id,v.version,p.section_ref,g.guide_id,d.status AS dispute_status,d.human_decision
       FROM invoice_line l LEFT JOIN conference_result r ON r.line_id=l.id
       LEFT JOIN policy_rule p ON p.id=r.rule_id LEFT JOIN document_version v ON v.id=p.document_version_id
       LEFT JOIN guide_result g ON g.result_id=r.id LEFT JOIN dispute d ON d.result_id=r.id
       WHERE l.invoice_id=%s ORDER BY l.external_line_id""", (invoice_id,))
    return inv, cur.fetchall(), cycle_status


def existing_guide(cur, invoice_id):
    cur.execute("""SELECT id,invoice_id,cycle_id,provider_id,total_cents,simulated,approval_note,
        created_at::text AS created_at FROM payment_guide WHERE invoice_id=%s""", (invoice_id,))
    guide = cur.fetchone()
    if guide:
        cur.execute("SELECT result_id FROM guide_result WHERE guide_id=%s ORDER BY result_id", (guide["id"],))
        guide["result_ids"] = [r["result_id"] for r in cur.fetchall()]
    return guide


def guide_preview(invoice_id):
    from psycopg.rows import dict_row
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            inv, lines, cycle_status = invoice_context(cur, invoice_id)
            guide = existing_guide(cur, invoice_id)
            if guide:
                return {"status": "issued", "guide": guide, "simulated": True}
            amount, reason = (None, "cycle_closed") if cycle_status == "closed" else candidate(lines)
            return {"status": "blocked" if reason else "ready", "invoice_id": invoice_id,
                    "total_cents": amount, "reason": reason, "requires_human_approval": True, "simulated": True}


def issue_guide(invoice_id, body):
    from psycopg.rows import dict_row
    expected, note = approval(body, guide=True)
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            inv, lines, cycle_status = invoice_context(cur, invoice_id, locked=True)
            existing = existing_guide(cur, invoice_id)
            if existing:
                if existing["total_cents"] != expected or existing["approval_note"] != note:
                    raise BusinessError("guide_approval_conflict", 409)
                return {"status": "issued", "guide": existing, "duplicate": True, "simulated": True}, 200
            if cycle_status == "closed":
                raise BusinessError("cycle_closed", 409)
            amount, reason = candidate(lines)
            if reason:
                raise BusinessError(reason, 409)
            if expected != amount:
                raise BusinessError("guide_total_changed", 409)
            gid = "GUIDE-" + invoice_id
            cur.execute("""INSERT INTO payment_guide(id,invoice_id,cycle_id,provider_id,total_cents,simulated,approval_note)
                VALUES (%s,%s,%s,%s,%s,true,%s)""",
                (gid, invoice_id, inv["cycle_id"], inv["provider_id"], amount, note))
            for line in lines:
                cur.execute("INSERT INTO guide_result(guide_id,result_id) VALUES (%s,%s)", (gid, line["result_id"]))
            approved_audit(cur, "guide.issued", gid, {"invoice_id": invoice_id, "total_cents": amount, "note": note, "simulated": True})
            guide = existing_guide(cur, invoice_id)
            return {"status": "issued", "guide": guide, "duplicate": False, "simulated": True}, 201


def draft_text(invoice_id, line):
    """Deterministic draft from recorded facts; never a decision or sent notice."""
    source = (f'{line["document_id"]} v{line["version"]} {line["section_ref"]}'
              if line["document_id"] else "regra não identificada")
    amount = line["approved_cents"]
    return (f'MINUTA FICTÍCIA — sem envio. Fatura {invoice_id}, linha {line["line_id"]}. '
            f'Reclamado: {line["claimed_cents"]} cêntimos; apurado: '
            f'{str(amount) + " cêntimos" if amount is not None else "pendente de revisão"}. '
            f'Motivo registado: {line["reason_code"] or "sem diferença registada"}. '
            f'Referência: {source}. A decisão requer revisão humana e não altera automaticamente os valores.')


def dispute_row(cur, dispute_id):
    cur.execute("""SELECT d.id,d.result_id,d.reason,d.status,d.draft,d.human_decision,d.decision_note,
        d.created_at::text AS created_at,d.reviewed_at::text AS reviewed_at,d.decided_at::text AS decided_at,
        i.id AS invoice_id,i.cycle_id,l.external_line_id AS line_id
        FROM dispute d JOIN conference_result r ON r.id=d.result_id JOIN invoice_line l ON l.id=r.line_id
        JOIN invoice i ON i.id=l.invoice_id WHERE d.id=%s""", (dispute_id,))
    row = cur.fetchone()
    if not row:
        raise BusinessError("dispute_not_found", 404)
    return row


def create_dispute(invoice_id, body):
    from psycopg.rows import dict_row
    fields(body, {"id", "line_id", "reason"})
    did = identifier(body["id"], "DSP-DEMO-")
    lid = identifier(body["line_id"])
    reason = text(body["reason"])
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            inv, lines, _ = invoice_context(cur, invoice_id, locked=True)
            line = next((l for l in lines if l["line_id"] == lid), None)
            if not line or line["result_id"] is None:
                raise BusinessError("conferred_line_not_found", 404)
            # A post-issuance dispute needs a reversal/reconciliation workflow,
            # which is deliberately outside this fictional lab. Preserve exact retries.
            if line["guide_id"] is not None:
                cur.execute("SELECT id,result_id,reason FROM dispute WHERE id=%s", (did,))
                old = cur.fetchone()
                if old and old["result_id"] == line["result_id"] and old["reason"] == reason:
                    return {"dispute": dispute_row(cur, did), "duplicate": True, "simulated": True}, 200
                raise BusinessError("guide_already_issued", 409)
            # Unique ID handles cross-cycle concurrent create; unique result handles same line.
            cur.execute("""INSERT INTO dispute(id,result_id,reason,status,draft)
                VALUES (%s,%s,%s,'open',%s) ON CONFLICT DO NOTHING RETURNING id""",
                (did, line["result_id"], reason, draft_text(invoice_id, line)))
            if not cur.fetchone():
                cur.execute("SELECT id,result_id,reason FROM dispute WHERE id=%s", (did,))
                old = cur.fetchone()
                if not old or old["result_id"] != line["result_id"] or old["reason"] != reason:
                    raise BusinessError("dispute_conflict", 409)
                return {"dispute": dispute_row(cur, did), "duplicate": True, "simulated": True}, 200
            audit(cur, "dispute.opened", did, {"invoice_id": invoice_id, "line_id": lid, "simulated": True})
            return {"dispute": dispute_row(cur, did), "duplicate": False, "simulated": True}, 201


def get_dispute(dispute_id):
    from psycopg.rows import dict_row
    identifier(dispute_id, "DSP-DEMO-")
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            return {"dispute": dispute_row(cur, dispute_id), "simulated": True}


def review_dispute(dispute_id):
    from psycopg.rows import dict_row
    identifier(dispute_id, "DSP-DEMO-")
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            row = dispute_row(cur, dispute_id)
            lock_cycle(cur, row["cycle_id"])
            row = dispute_row(cur, dispute_id)
            if row["status"] == "closed":
                raise BusinessError("dispute_closed", 409)
            if row["status"] == "open":
                cur.execute("UPDATE dispute SET status='review',reviewed_at=now() WHERE id=%s", (dispute_id,))
                audit(cur, "dispute.review_started", dispute_id, {"simulated": True})
            return {"dispute": dispute_row(cur, dispute_id), "simulated": True}


def decide_dispute(dispute_id, body):
    from psycopg.rows import dict_row
    identifier(dispute_id, "DSP-DEMO-")
    decision, note = approval(body)
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            row = dispute_row(cur, dispute_id)
            lock_cycle(cur, row["cycle_id"])
            row = dispute_row(cur, dispute_id)
            if row["status"] == "closed":
                if row["human_decision"] != decision or row["decision_note"] != note:
                    raise BusinessError("dispute_decision_conflict", 409)
                return {"dispute": row, "duplicate": True, "simulated": True}
            if row["status"] != "review":
                raise BusinessError("dispute_not_in_review", 409)
            cur.execute("""UPDATE dispute SET status='closed',human_decision=%s,decision_note=%s,decided_at=now()
                WHERE id=%s""", (decision, note, dispute_id))
            approved_audit(cur, "dispute.decided", dispute_id, {"decision": decision, "note": note, "simulated": True})
            return {"dispute": dispute_row(cur, dispute_id), "duplicate": False, "simulated": True}
