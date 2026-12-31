"""CCM Lab: API de leitura local, com dados fictícios."""
import hmac
import os
import re
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory
import psycopg
from psycopg.rows import dict_row

app = Flask(__name__)
MODE = os.environ.get("LAB_MODE","local")
if MODE not in {"local","remote"}:
    raise RuntimeError("Invalid LAB_MODE")
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
API_TOKEN = os.environ.get("LAB_API_TOKEN","")
OPERATOR_TOKEN = os.environ.get("LAB_OPERATOR_TOKEN","ccm-lab-operator-demo")
APPROVER_TOKEN = os.environ.get("LAB_APPROVER_TOKEN","ccm-lab-approver-demo")
REMOTE_TOKEN = os.environ.get("LAB_REMOTE_TOKEN","")
if MODE == "local":
    if not all((API_TOKEN, OPERATOR_TOKEN, APPROVER_TOKEN)) or len({API_TOKEN, OPERATOR_TOKEN, APPROVER_TOKEN}) != 3:
        raise RuntimeError("The three lab access tokens must differ")
elif len(REMOTE_TOKEN) < 32 or REMOTE_TOKEN.strip() != REMOTE_TOKEN or not REMOTE_TOKEN.isascii():
    raise RuntimeError("Configure a dedicated random LAB_REMOTE_TOKEN (minimum 32 ASCII characters)")
from jobs import JobError, enqueue, read as read_job

def matches(supplied,token):
    return bool(token) and hmac.compare_digest(supplied.encode("utf-8"),f"Bearer {token}".encode("utf-8"))

# Explicit endpoints, not Host or client headers, determine the remote permissions.
REMOTE_READ = {"areas","services","provider","authorisation","invoice_index","master_list","master_detail","library_list","library_detail","library_preview",
               "invoice_catalog","get_invoice_results","invoice_disputes","invoice_audit","read_dispute","preview_invoice_guide","job_status"}
REMOTE_POST = {"submit_knowledge","submit_agent"}


def query(sql, params=()):
    """Cada pedido usa uma ligação; pool de ligações fica para uma evolução."""
    with psycopg.connect(
        host=os.environ["DB_HOST"], dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
        connect_timeout=3, row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


@app.before_request
def authenticate():
    # The static directory also contains the other mode's UI. Do not serve it
    # directly: API authorization remains the actual security boundary.
    if request.endpoint == "static":
        filename = request.view_args.get("filename") if request.view_args else None
        if filename and Path(filename).name == ("index.html" if MODE == "remote" else "remote.html"):
            abort(404)
    if not request.path.startswith("/api/v1/"):
        return
    supplied = request.headers.get("Authorization", "")
    if MODE == "remote":
        if not matches(supplied,REMOTE_TOKEN):
            return jsonify(error="unauthorized"),401
        if not ((request.method in {"GET","HEAD"} and request.endpoint in REMOTE_READ)
                or (request.method == "POST" and request.endpoint in REMOTE_POST)):
            return jsonify(error="remote_read_only"),403
        return
    path = request.path
    # Polling requires the same role as submission; scope is checked again against the row.
    if request.endpoint == "job_status":
        if not any(matches(supplied,t) for t in (API_TOKEN,OPERATOR_TOKEN)):
            return jsonify(error="unauthorized"),401
        return
    operator_route = (path == "/api/v1/invoices" or path.startswith("/api/v1/invoices/")
                      or path == "/api/v1/cycles" or path.startswith("/api/v1/cycles/")
                      or request.endpoint in {"agent_ask","submit_agent"}
                      or path.startswith("/api/v1/disputes/") or path.startswith("/api/v1/master/") or path.startswith("/api/v1/library/") or path=="/api/v1/library")
    approver_route = (request.method == "POST" and
                      ((path.startswith("/api/v1/invoices/") and path.endswith("/guide/approve"))
                       or (path.startswith("/api/v1/disputes/") and path.endswith("/decision"))))
    token = APPROVER_TOKEN if approver_route else OPERATOR_TOKEN if operator_route else API_TOKEN
    if not matches(supplied,token):
        return jsonify(error="unauthorized"),401

@app.errorhandler(JobError)
def handle_job_error(error):
    response = jsonify(error=error.code)
    if error.status == 429:
        response.headers["Retry-After"]="30"
    return response,error.status

def owner_scope():
    if MODE == "remote":
        return "remote"
    return "local_agent" if matches(request.headers.get("Authorization",""),OPERATOR_TOKEN) else "local_knowledge"

@app.post("/api/v1/jobs/knowledge")
def submit_knowledge():
    return jsonify(enqueue("knowledge",owner_scope(),request.get_json(silent=True))),202

@app.post("/api/v1/jobs/agent")
def submit_agent():
    return jsonify(enqueue("agent",owner_scope(),request.get_json(silent=True))),202

@app.get("/api/v1/jobs/<job_id>")
def job_status(job_id):
    return jsonify(read_job(job_id,owner_scope()))


@app.errorhandler(psycopg.Error)
def database_error(_error):
    app.logger.exception("Falha na consulta PostgreSQL")
    return jsonify(error="database_unavailable"), 503


@app.get("/health")
def health():
    result = query("""
        SELECT current_database() AS database,
               (SELECT extversion FROM pg_extension WHERE extname = 'vector') AS pgvector,
               (SELECT count(*) FROM area) AS areas
    """)[0]
    ready = bool(result["pgvector"]) and result["areas"] == 6
    return jsonify(status="ok" if ready else "not_ready", mode=MODE, **result), 200 if ready else 503


@app.get("/api/v1/areas")
def areas():
    return jsonify(query("SELECT code, name FROM area ORDER BY code"))


@app.get("/api/v1/areas/<code>/services")
def services(code):
    if not query("SELECT 1 FROM area WHERE code = %s", (code,)):
        return jsonify(error="area_not_found"), 404
    return jsonify(query(
        "SELECT area_code, service_code, unit FROM service_catalog "
        "WHERE area_code = %s ORDER BY service_code", (code,),
    ))


@app.get("/api/v1/providers/<provider_id>")
def provider(provider_id):
    rows = query("SELECT id, name, enabled FROM provider WHERE id = %s", (provider_id,))
    if not rows:
        return jsonify(error="provider_not_found"), 404
    data = rows[0]
    data["areas"] = [r["area_code"] for r in query(
        "SELECT area_code FROM provider_area WHERE provider_id = %s ORDER BY area_code",
        (provider_id,),
    )]
    return jsonify(data)


@app.get("/api/v1/authorisations/<ref>")
def authorisation(ref):
    rows = query("""
        SELECT id, provider_id, area_code, service_code,
               valid_from::text AS valid_from, valid_to::text AS valid_to
        FROM authorisation WHERE id = %s
    """, (ref,))
    if not rows:
        return jsonify(error="authorisation_not_found"), 404
    return jsonify(rows[0])


@app.post("/api/v1/knowledge/ask")
def knowledge_ask():
    """HTTP access is always public_demo; analyst access remains operator CLI only."""
    from rag import run, ProviderUnavailable
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(error="invalid_json"), 400
    if "role" in body:
        return jsonify(status="denied", error="client_cannot_set_role"), 403
    permitted = {"question", "scope", "source", "as_of", "top_k", "include_common", "document_id"}
    if set(body) - permitted:
        return jsonify(error="invalid_fields"), 400
    try:
        result = run(body.get("question"), body.get("scope"),
                     source=body.get("source","synthetic"), role="public_demo",
                     as_of=body.get("as_of"), top_k=body.get("top_k",5),
                     include_common=body.get("include_common",False), document_id=body.get("document_id"))
    except ValueError:
        return jsonify(error="invalid_request"), 400
    except ProviderUnavailable as exc:
        app.logger.warning("Ollama request failed: %s", exc)
        return jsonify(error="llm_unavailable"), 503
    return jsonify(result), 403 if result["status"] == "denied" else 200


from conference import BusinessError, receive_invoice, confer_cycle, invoice_results


@app.errorhandler(BusinessError)
def handle_business_error(error):
    return jsonify(error=error.code), error.status


@app.post("/api/v1/invoices")
def invoice_receive():
    result,status=receive_invoice(request.get_json(silent=True))
    return jsonify(result),status


@app.post("/api/v1/cycles/<cycle_id>/conference")
def cycle_conference(cycle_id):
    return jsonify(confer_cycle(cycle_id))


@app.get("/api/v1/invoices/<invoice_id>/results")
def get_invoice_results(invoice_id):
    return jsonify(invoice_results(invoice_id))

@app.post("/api/v1/agent/ask")
def agent_ask():
    from agent import run, ProviderUnavailable
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or set(body) != {"invoice_id", "question"}:
        return jsonify(error="invalid_fields"), 400
    try:
        return jsonify(run(body["invoice_id"], body["question"]))
    except ProviderUnavailable:
        return jsonify(error="llm_unavailable"), 503

# Workflow is explicitly outside the agent's tool allowlist.
from workflow import guide_preview, issue_guide, create_dispute, get_dispute, review_dispute, decide_dispute


@app.get("/api/v1/invoices/<invoice_id>/guide")
def preview_invoice_guide(invoice_id):
    return jsonify(guide_preview(invoice_id))


@app.post("/api/v1/invoices/<invoice_id>/guide/approve")
def approve_invoice_guide(invoice_id):
    result, status = issue_guide(invoice_id, request.get_json(silent=True))
    return jsonify(result), status


@app.post("/api/v1/invoices/<invoice_id>/disputes")
def open_invoice_dispute(invoice_id):
    result, status = create_dispute(invoice_id, request.get_json(silent=True))
    return jsonify(result), status


@app.get("/api/v1/disputes/<dispute_id>")
def read_dispute(dispute_id):
    return jsonify(get_dispute(dispute_id))


@app.post("/api/v1/disputes/<dispute_id>/review")
def start_dispute_review(dispute_id):
    return jsonify(review_dispute(dispute_id))


@app.post("/api/v1/disputes/<dispute_id>/decision")
def human_dispute_decision(dispute_id):
    return jsonify(decide_dispute(dispute_id, request.get_json(silent=True)))

# Local presentation layer: no tokens are embedded by the API in HTML or cookies.
@app.get("/")
def lab_ui():
    return send_from_directory(app.static_folder, "remote.html" if MODE=="remote" else "index.html")


# Only authored project documentation; never serve original corpus or arbitrary paths.
DOCS_DIR = Path(__file__).resolve().parent / "docs" / "project"
DOCS_ASSETS = {"index.html", "architecture.svg", "erd-business.svg", "erd-docs.svg", "flow.svg", "remote-queue.svg"}


@app.get("/docs")
@app.get("/docs/")
def project_docs():
    return send_from_directory(DOCS_DIR, "index.html")


@app.get("/docs/<filename>")
def project_doc_asset(filename):
    if filename not in DOCS_ASSETS:
        abort(404)
    return send_from_directory(DOCS_DIR, filename)


# Only sanitized reports from the locally invoked benchmark. No execution endpoint.
EVAL_REPORTS = Path(__file__).resolve().parent / "evaluation" / "reports"

@app.get("/evaluation")
def evaluation_page():
    return send_from_directory(app.static_folder, "evaluation.html")

@app.get("/evaluation/report/<stage>")
def evaluation_report(stage):
    if stage not in {"retrieval", "live"}:
        abort(404)
    return send_from_directory(EVAL_REPORTS, stage + ".json", mimetype="application/json")

@app.get("/api-reference")
def api_reference():
    return send_from_directory(app.static_folder,"api-reference.html")

@app.get("/openapi.json")
def openapi_spec():
    return send_from_directory(app.static_folder,"openapi.json",mimetype="application/json")

@app.after_request
def ui_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if request.path in {"/", "/docs", "/evaluation", "/api-reference", "/openapi.json"} or request.path.startswith(("/static/", "/docs/", "/evaluation/")):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
    elif request.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/v1/library")
def library_list():
    from library_docs import inventory
    return jsonify(inventory(request.args,query,MODE=="remote"))

@app.get("/api/v1/library/<version_id>")
def library_detail(version_id):
    from library_docs import detail
    return jsonify(detail(version_id,query,MODE=="remote"))

@app.get("/api/v1/library/<version_id>/chunks")
def library_preview(version_id):
    from library_docs import preview
    return jsonify(preview(version_id,request.args,query,MODE=="remote"))

@app.post("/api/v1/library")
def library_upload():
    from library_docs import create
    # Only this authenticated local route may accept the bounded Base64 payload.
    request.max_content_length=750000
    return jsonify(create(request.get_json(silent=True))),201

@app.post("/api/v1/library/<version_id>/<action>")
def library_action(version_id,action):
    from library_docs import transition
    return jsonify(transition(version_id,action,request.get_json(silent=True)))

@app.get("/api/v1/master/<entity>")
def master_list(entity):
    from master import list_rows
    return jsonify(list_rows(entity,request.args,query))

@app.get("/api/v1/master/<entity>/<key>")
def master_detail(entity,key):
    from master import get_row
    return jsonify(get_row(entity,key,query))

@app.post("/api/v1/master/<entity>")
def master_create(entity):
    from master import save
    return jsonify(save(entity,request.get_json(silent=True),True)),201

@app.put("/api/v1/master/<entity>/<key>")
def master_update(entity,key):
    from master import save
    return jsonify(save(entity,request.get_json(silent=True),False,key))

@app.get("/api/v1/invoices")
def invoice_index():
    return jsonify(query("""SELECT id,cycle_id,provider_id,area_code,status
                             FROM invoice ORDER BY cycle_id DESC,id LIMIT 100"""))


@app.get("/api/v1/invoices/catalog")
def invoice_catalog():
    """Filtered, paginated read-only list. No per-invoice API requests."""
    args = request.args
    allowed = {"q", "area", "cycle", "status", "dispute", "guide", "page"}
    if set(args) - allowed or any(len(args.getlist(k)) != 1 for k in args):
        return jsonify(error="invalid_filter"), 400
    q, area, cycle, status, dispute, guide = (args.get(k, "").strip() for k in
                                             ("q","area","cycle","status","dispute","guide"))
    page = args.get("page", "1")
    if (len(q)>80 or any(ord(c)<32 for c in q) or (area and not re.fullmatch(r"[A-Z0-9_-]{1,20}",area))
        or (cycle and not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])",cycle))
        or status not in {"","received","validated","manual_review"}
        or dispute not in {"","any","active","closed","none"}
        or guide not in {"","issued","none"}
        or not re.fullmatch(r"[1-9][0-9]{0,3}",page)):
        return jsonify(error="invalid_filter"), 400
    page = int(page)
    conditions, params = [], []
    for value, column in ((area,"area_code"),(cycle,"cycle_id"),(status,"status")):
        if value:
            conditions.append(column+"=%s")
            params.append(value)
    if q:
        conditions.append("(strpos(lower(id),lower(%s))>0 OR strpos(lower(provider_id),lower(%s))>0)")
        params.extend([q,q])
    if dispute:
        conditions.append({"any":"dispute_count>0","active":"active_dispute_count>0",
                           "closed":"dispute_count>0 AND active_dispute_count=0","none":"dispute_count=0"}[dispute])
    if guide:
        conditions.append("guide_issued" if guide=="issued" else "NOT guide_issued")
    where = " AND ".join("("+c+")" for c in conditions) or "TRUE"
    rows = query(f"""WITH dispute_summary AS (
        SELECT l.invoice_id, count(*) AS dispute_count,
               count(*) FILTER (WHERE d.status IN ('open','review')) AS active_dispute_count
        FROM dispute d JOIN conference_result r ON r.id=d.result_id
        JOIN invoice_line l ON l.id=r.line_id GROUP BY l.invoice_id
    ), summary AS (
        SELECT i.id,i.cycle_id,i.provider_id,i.area_code,i.status,
               COALESCE(d.dispute_count,0) AS dispute_count,
               COALESCE(d.active_dispute_count,0) AS active_dispute_count,
               EXISTS(SELECT 1 FROM payment_guide g WHERE g.invoice_id=i.id) AS guide_issued
        FROM invoice i LEFT JOIN dispute_summary d ON d.invoice_id=i.id
    ) SELECT * FROM summary WHERE {where}
      ORDER BY cycle_id DESC,id LIMIT %s OFFSET %s""", (*params,26,(page-1)*25))
    return jsonify(items=rows[:25], page=page, page_size=25, has_next=len(rows)>25 and page<9999)


@app.get("/api/v1/invoices/<invoice_id>/disputes")
def invoice_disputes(invoice_id):
    from conference import identifier
    identifier(invoice_id, "INV-DEMO-")
    if not query("SELECT 1 FROM invoice WHERE id=%s", (invoice_id,)):
        raise BusinessError("invoice_not_found", 404)
    return jsonify(query("""SELECT d.id,d.status,d.human_decision,l.external_line_id AS line_id
        FROM dispute d JOIN conference_result r ON r.id=d.result_id
        JOIN invoice_line l ON l.id=r.line_id WHERE l.invoice_id=%s ORDER BY d.id""", (invoice_id,)))


@app.get("/api/v1/invoices/<invoice_id>/audit")
def invoice_audit(invoice_id):
    from conference import identifier
    identifier(invoice_id, "INV-DEMO-")
    if not query("SELECT 1 FROM invoice WHERE id=%s", (invoice_id,)):
        raise BusinessError("invoice_not_found", 404)
    return jsonify(query("""SELECT actor,action,entity_id,created_at::text AS created_at,detail
        FROM audit_event WHERE entity_id=%s OR entity_id IN
        (SELECT id FROM payment_guide WHERE invoice_id=%s
         UNION SELECT d.id FROM dispute d JOIN conference_result r ON r.id=d.result_id
           JOIN invoice_line l ON l.id=r.line_id WHERE l.invoice_id=%s)
        ORDER BY id LIMIT 200""", (invoice_id,invoice_id,invoice_id)))
