"""CCM Lab: API de leitura local, com dados fictícios."""
import hmac
import os
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_from_directory
import psycopg
from psycopg.rows import dict_row

app = Flask(__name__)
API_TOKEN = os.environ["LAB_API_TOKEN"]
OPERATOR_TOKEN = os.environ.get("LAB_OPERATOR_TOKEN", "ccm-lab-operator-demo")
APPROVER_TOKEN = os.environ.get("LAB_APPROVER_TOKEN", "ccm-lab-approver-demo")
if not all((API_TOKEN, OPERATOR_TOKEN, APPROVER_TOKEN)) or len({API_TOKEN, OPERATOR_TOKEN, APPROVER_TOKEN}) != 3:
    raise RuntimeError("The three lab access tokens must differ")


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
    # Token de demonstração de acesso ao laboratório inteiro.
    # Não representa identidade real, perfil ou RBAC.
    if request.path.startswith("/api/v1/"):
        supplied = request.headers.get("Authorization", "")
        path = request.path
        operator_route = (path == "/api/v1/invoices" or path.startswith("/api/v1/invoices/")
                          or path == "/api/v1/cycles" or path.startswith("/api/v1/cycles/") or path == "/api/v1/agent/ask"
                          or path.startswith("/api/v1/disputes/"))
        approver_route = (request.method == "POST" and
                          ((path.startswith("/api/v1/invoices/") and path.endswith("/guide/approve"))
                           or (path.startswith("/api/v1/disputes/") and path.endswith("/decision"))))
        token = APPROVER_TOKEN if approver_route else OPERATOR_TOKEN if operator_route else API_TOKEN
        expected = f"Bearer {token}"
        if not hmac.compare_digest(supplied.encode("utf-8"), expected.encode("utf-8")):
            return jsonify(error="unauthorized"), 401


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
    return jsonify(status="ok" if ready else "not_ready", **result), 200 if ready else 503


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
    permitted = {"question", "scope", "source", "as_of", "top_k", "include_common"}
    if set(body) - permitted:
        return jsonify(error="invalid_fields"), 400
    try:
        result = run(body.get("question"), body.get("scope"),
                     source=body.get("source","synthetic"), role="public_demo",
                     as_of=body.get("as_of"), top_k=body.get("top_k",5),
                     include_common=body.get("include_common",False))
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
    return send_from_directory(app.static_folder, "index.html")


# Only authored project documentation; never serve original corpus or arbitrary paths.
DOCS_DIR = Path(__file__).resolve().parent / "docs" / "project"
DOCS_ASSETS = {"index.html", "architecture.svg", "erd-business.svg", "erd-docs.svg", "flow.svg"}


@app.get("/docs")
@app.get("/docs/")
def project_docs():
    return send_from_directory(DOCS_DIR, "index.html")


@app.get("/docs/<filename>")
def project_doc_asset(filename):
    if filename not in DOCS_ASSETS:
        abort(404)
    return send_from_directory(DOCS_DIR, filename)


@app.after_request
def ui_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.path in {"/", "/docs"} or request.path.startswith(("/static/", "/docs/")):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        )
        response.headers["Cache-Control"] = "no-store"
    elif request.path.startswith("/api/v1/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/v1/invoices")
def invoice_index():
    return jsonify(query("""SELECT id,cycle_id,provider_id,area_code,status
                             FROM invoice ORDER BY cycle_id DESC,id LIMIT 100"""))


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
