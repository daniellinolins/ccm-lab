"""Deterministic, fictional invoice conference. No LLM, real payment or external data."""
from datetime import date
import hashlib
import json
import re

AREAS={"FAR","MCDT","CRD","TER","DIA","CCI"}


class BusinessError(ValueError):
    def __init__(self,code,status=400):
        self.code=code
        self.status=status
        super().__init__(code)


def identifier(value,prefix=None):
    if not isinstance(value,str) or not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,79}",value):
        raise BusinessError("invalid_identifier")
    if prefix and not value.startswith(prefix):
        raise BusinessError("only_fictional_demo_identifiers")
    return value


def service_date(value):
    if not isinstance(value,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value):
        raise BusinessError("invalid_service_date")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise BusinessError("invalid_service_date") from exc


def integer(value,minimum,maximum):
    if type(value) is not int or not minimum<=value<=maximum:
        raise BusinessError("invalid_integer")
    return value


def validate_invoice(body):
    fields={"id","provider_id","area_code","cycle_id","channel","lines"}
    if not isinstance(body,dict) or set(body)!=fields:
        raise BusinessError("invalid_invoice_fields")
    inv_id=identifier(body["id"],"INV-DEMO-")
    provider=identifier(body["provider_id"],"DEMO-")
    area,cycle,channel=body["area_code"],body["cycle_id"],body["channel"]
    if not isinstance(area,str) or area not in AREAS:
        raise BusinessError("invalid_area")
    if not isinstance(cycle,str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])",cycle):
        raise BusinessError("invalid_cycle")
    if not isinstance(channel,str) or channel not in {"api","portal","scan"}:
        raise BusinessError("invalid_channel")
    if not isinstance(body["lines"],list) or not 1<=len(body["lines"])<=30:
        raise BusinessError("invalid_lines")
    required={"id","service_code","service_date","quantity","claimed_unit_cents"}
    optional={"authorisation_ref","support_ref"}
    lines=[]
    seen=set()
    for line in body["lines"]:
        if not isinstance(line,dict) or not required<=set(line) or set(line)-(required|optional):
            raise BusinessError("invalid_line_fields")
        lid=identifier(line["id"])
        if lid in seen:
            raise BusinessError("duplicate_line_id")
        seen.add(lid)
        dt=service_date(line["service_date"])
        if dt.strftime("%Y-%m")!=cycle:
            raise BusinessError("service_date_outside_cycle")
        auth=line.get("authorisation_ref")
        support=line.get("support_ref")
        lines.append({"id":lid,"service_code":identifier(line["service_code"],"DEMO-"),
                      "service_date":dt.isoformat(),"quantity":integer(line["quantity"],1,100000),
                      "claimed_unit_cents":integer(line["claimed_unit_cents"],0,100000000),
                      "authorisation_ref":identifier(auth,"AUTH-DEMO-") if auth is not None else None,
                      "support_ref":identifier(support,"DOC-DEMO-") if support is not None else None})
    return {"id":inv_id,"provider_id":provider,"area_code":area,"cycle_id":cycle,
            "channel":channel,"lines":sorted(lines,key=lambda l:l["id"])}


def fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()


def calculate(quantity,claimed_unit_cents,cap_cents,authorised,supported,provider_enabled=True):
    """Integer cents, conservative review; rule is only applied if all checks pass."""
    claimed=quantity*claimed_unit_cents
    reason=None
    if not provider_enabled:
        reason="DEMO-PREST"
    elif not authorised:
        reason="DEMO-AUT"
    elif not supported:
        reason="DEMO-DOC"
    elif cap_cents is None:
        reason="DEMO-RULE"
    if reason:
        return {"claimed_cents":claimed,"approved_cents":None,"difference_cents":None,
                "status":"manual_review","reason_code":reason}
    approved=quantity*min(claimed_unit_cents,cap_cents)
    return {"claimed_cents":claimed,"approved_cents":approved,"difference_cents":claimed-approved,
            "status":"validated","reason_code":"DEMO-TETO" if approved<claimed else None}


def connect():
    from ingestion import connect as db_connect
    return db_connect()


def lock_cycle(cur,cycle_id):
    cur.execute("SELECT id,status FROM cycle WHERE id=%s FOR UPDATE",(cycle_id,))
    row=cur.fetchone()
    if not row:
        raise BusinessError("cycle_not_found",404)
    return row["status"]


def audit(cur,action,entity,detail):
    cur.execute("INSERT INTO audit_event(actor,action,entity_id,detail) VALUES (%s,%s,%s,%s::jsonb)",
                ("lab_operator",action,entity,json.dumps(detail,ensure_ascii=False)))


def receive_invoice(body):
    from psycopg.rows import dict_row
    data=validate_invoice(body)
    digest=fingerprint(data)
    inv=data["id"]
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT pg_advisory_xact_lock(%s)",(202709,))
            cycle_status=lock_cycle(cur,data["cycle_id"])
            # Claim the identifier under a DB unique constraint, without overwriting existing data.
            cur.execute("SELECT payload_sha256,status FROM invoice WHERE id=%s",(inv,))
            existing=cur.fetchone()
            if existing:
                if existing["payload_sha256"]!=digest:
                    raise BusinessError("invoice_id_conflict",409)
                return {"invoice_id":inv,"status":existing["status"],"duplicate":True,"simulated":True},200
            if cycle_status!="open":
                raise BusinessError("cycle_not_open",409)
            cur.execute("""SELECT 1 FROM provider p JOIN provider_area pa ON pa.provider_id=p.id
                WHERE p.id=%s AND pa.area_code=%s AND p.enabled""",(data["provider_id"],data["area_code"]))
            if not cur.fetchone():
                raise BusinessError("provider_not_enabled_for_area",400)
            for line in data["lines"]:
                cur.execute("SELECT enabled FROM service_catalog WHERE area_code=%s AND service_code=%s",
                            (data["area_code"],line["service_code"]))
                service=cur.fetchone()
                if not service:
                    raise BusinessError("service_not_in_area")
                if not service["enabled"]:
                    raise BusinessError("service_disabled",409)
            cur.execute("""INSERT INTO invoice(id,provider_id,area_code,cycle_id,channel,status,payload_sha256)
                VALUES (%s,%s,%s,%s,%s,'received',%s) ON CONFLICT (id) DO NOTHING RETURNING id""",
                (inv,data["provider_id"],data["area_code"],data["cycle_id"],data["channel"],digest))
            if not cur.fetchone():
                # Concurrent insert (possibly into a different cycle).
                cur.execute("SELECT payload_sha256,status FROM invoice WHERE id=%s",(inv,))
                existing=cur.fetchone()
                if not existing or existing["payload_sha256"]!=digest:
                    raise BusinessError("invoice_id_conflict",409)
                return {"invoice_id":inv,"status":existing["status"],"duplicate":True,"simulated":True},200
            for line in data["lines"]:
                cur.execute("""INSERT INTO invoice_line(id,external_line_id,invoice_id,area_code,
                    service_code,service_date,authorisation_ref,quantity,claimed_unit_cents,support_ref)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                    (inv+":"+line["id"],line["id"],inv,data["area_code"],line["service_code"],
                     line["service_date"],line["authorisation_ref"],line["quantity"],
                     line["claimed_unit_cents"],line["support_ref"]))
            audit(cur,"invoice.received",inv,{"line_count":len(data["lines"]),"simulated":True})
    return {"invoice_id":inv,"status":"received","duplicate":False,"simulated":True},201


def confer_cycle(cycle_id):
    from psycopg.rows import dict_row
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SELECT pg_advisory_xact_lock(%s)",(202709,))
            if lock_cycle(cur,cycle_id)!="open":
                raise BusinessError("cycle_not_open",409)
            cur.execute("""SELECT l.*,i.provider_id,p.enabled FROM invoice_line l
                JOIN invoice i ON i.id=l.invoice_id JOIN provider p ON p.id=i.provider_id
                LEFT JOIN conference_result r ON r.line_id=l.id
                WHERE i.cycle_id=%s AND r.id IS NULL ORDER BY i.id,l.id""",(cycle_id,))
            lines=cur.fetchall()
            processed_invoices=set()
            for line in lines:
                cur.execute("""SELECT r.id,r.cap_cents FROM policy_rule r
                    JOIN document_version v ON v.id=r.document_version_id
                    JOIN document d ON d.id=v.document_id
                    WHERE r.area_code=%s AND r.service_code=%s AND d.source_type='synthetic'
                      AND d.scope_code=r.area_code AND v.access_role='public_demo' AND v.publication_state='published'
                      AND v.valid_from<=%s AND (v.valid_to IS NULL OR v.valid_to>=%s)
                    ORDER BY r.id""",
                    (line["area_code"],line["service_code"],line["service_date"],line["service_date"]))
                rules=cur.fetchall()
                rule=rules[0] if len(rules)==1 else None
                cur.execute("""SELECT 1 FROM authorisation WHERE id=%s AND provider_id=%s
                    AND area_code=%s AND service_code=%s AND enabled AND valid_from<=%s AND valid_to>=%s""",
                    (line["authorisation_ref"],line["provider_id"],line["area_code"],
                     line["service_code"],line["service_date"],line["service_date"]))
                authorised=bool(cur.fetchone())
                result=calculate(line["quantity"],line["claimed_unit_cents"],
                                 rule["cap_cents"] if rule else None,authorised,
                                 bool(line["support_ref"]),line["enabled"])
                cur.execute("""INSERT INTO conference_result(line_id,rule_id,claimed_cents,approved_cents,status,reason_code)
                    VALUES (%s,%s,%s,%s,%s,%s)""",
                    (line["id"],rule["id"] if rule else None,result["claimed_cents"],
                     result["approved_cents"],result["status"],result["reason_code"]))
                processed_invoices.add(line["invoice_id"])
            for inv in sorted(processed_invoices):
                cur.execute("""SELECT count(*) FILTER (WHERE r.status='manual_review') AS review
                    FROM invoice_line l JOIN conference_result r ON r.line_id=l.id WHERE l.invoice_id=%s""",(inv,))
                state="manual_review" if cur.fetchone()["review"] else "validated"
                cur.execute("UPDATE invoice SET status=%s WHERE id=%s",(state,inv))
                audit(cur,"invoice.conferred",inv,{"status":state,"simulated":True})
    return {"cycle_id":cycle_id,"processed_lines":len(lines),
            "processed_invoices":len(processed_invoices),"simulated":True}


def invoice_results(invoice_id):
    from psycopg.rows import dict_row
    identifier(invoice_id,"INV-DEMO-")
    with connect() as conn:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            cur.execute("SELECT id,provider_id,area_code,cycle_id,channel,status FROM invoice WHERE id=%s",(invoice_id,))
            inv=cur.fetchone()
            if not inv:
                raise BusinessError("invoice_not_found",404)
            cur.execute("""SELECT l.external_line_id AS line_id,l.service_code,l.service_date::text AS service_date,
                    l.authorisation_ref,l.support_ref,l.quantity,l.claimed_unit_cents,r.id AS result_id,
                    COALESCE(r.claimed_cents,l.quantity::bigint*l.claimed_unit_cents) AS claimed_cents,
                    r.approved_cents,COALESCE(r.status,'pending') AS status,r.reason_code,
                    pr.cap_cents,pr.section_ref,v.document_id,v.version
                FROM invoice_line l LEFT JOIN conference_result r ON r.line_id=l.id
                LEFT JOIN policy_rule pr ON pr.id=r.rule_id
                LEFT JOIN document_version v ON v.id=pr.document_version_id
                WHERE l.invoice_id=%s ORDER BY l.external_line_id""",(invoice_id,))
            lines=cur.fetchall()
    for line in lines:
        rule={k:line.pop(k) for k in ("cap_cents","section_ref","document_id","version")}
        line["rule"]=rule if rule["document_id"] else None
        approved=line["approved_cents"]
        line["difference_cents"]=line["claimed_cents"]-approved if approved is not None else None
    claimed=sum(l["claimed_cents"] for l in lines)
    subtotal=sum(l["approved_cents"] or 0 for l in lines)
    complete=bool(lines) and all(l["status"]=="validated" for l in lines)
    return {"invoice":inv,"lines":lines,"totals":{"claimed_cents":claimed,
                "validated_subtotal_cents":subtotal,"approved_cents":subtotal if complete else None,
                "difference_cents":claimed-subtotal if complete else None},
            "requires_human_review":True,"simulated":True}
