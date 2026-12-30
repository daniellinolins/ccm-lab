"""Exact vector search and Portuguese full-text search for the local operator."""
import argparse
from datetime import date
import json
import sys
from embeddings import Embedder, MODEL_ID, connect, vector_literal

SCOPES = {"FAR", "MCDT", "CRD", "TER", "DIA", "CCI", "ALL", "TEST"}


def filters(scope, source, role, as_of, include_common=False, document_id=None):
    """CLI profiles are simulations, not authenticated user identities."""
    if scope not in SCOPES or source not in {"synthetic", "historical"} or role not in {"public_demo", "analyst"}:
        raise ValueError("Invalid scope, source or role")
    if source == "historical" and (role != "analyst" or as_of):
        raise ValueError("Historical sources require analyst and no date (unknown validity)")
    if source == "synthetic" and as_of is None:
        raise ValueError("Synthetic search requires --as-of YYYY-MM-DD")
    if as_of is not None:
        date.fromisoformat(as_of)
    scopes = [scope]
    if include_common and scope not in {"ALL","TEST"}:
        scopes.append("ALL")
    roles = ["public_demo","analyst"] if role == "analyst" else ["public_demo"]
    sql = "d.source_type=%s AND d.scope_code=ANY(%s) AND v.access_role=ANY(%s) AND v.publication_state='published'"
    params = [source,scopes,roles]
    if source == "synthetic":
        sql += " AND v.valid_from<=%s::date AND (v.valid_to IS NULL OR v.valid_to>=%s::date)"
        params.extend([as_of,as_of])
    if document_id is not None:
        import re
        if not isinstance(document_id,str) or not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,79}",document_id):
            raise ValueError("Invalid document ID")
        sql += " AND d.id=%s"
        params.append(document_id)
    return sql,params


COLUMNS = """c.id AS chunk_id,v.document_id,v.version,d.source_type,d.scope_code AS area,
             v.access_role,v.source_uri,c.page,c.section,c.content"""
JOIN = """ FROM document_chunk c JOIN document_version v ON v.id=c.document_version_id
           JOIN document d ON d.id=v.document_id """


def vector_search(conn, vector, scope, source, role, as_of, top_k=5, include_common=False, document_id=None):
    where, params = filters(scope,source,role,as_of,include_common,document_id)
    if not 1 <= top_k <= 20:
        raise ValueError("top-k must be 1..20")
    from psycopg.rows import dict_row
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"""SELECT {COLUMNS}, 1-(e.embedding <=> %s::vector) AS score
            {JOIN} JOIN chunk_embedding e ON e.chunk_id=c.id AND e.model_id=%s
            WHERE {where} ORDER BY score DESC, c.id LIMIT %s""",
                    [vector_literal(vector),MODEL_ID,*params,top_k])
        return cur.fetchall()


def keyword_search(conn, question, scope, source, role, as_of, top_k=5, include_common=False, document_id=None):
    where,params = filters(scope,source,role,as_of,include_common,document_id)
    if not 1 <= top_k <= 20:
        raise ValueError("top-k must be 1..20")
    from psycopg.rows import dict_row
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(f"""WITH q AS (SELECT plainto_tsquery('portuguese',%s) AS query)
            SELECT {COLUMNS}, ts_rank(to_tsvector('portuguese',c.content),q.query) AS score
            {JOIN} CROSS JOIN q WHERE {where}
            AND to_tsvector('portuguese',c.content) @@ q.query
            ORDER BY score DESC,c.id LIMIT %s""",[question,*params,top_k])
        return cur.fetchall()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--query",required=True)
    parser.add_argument("--scope",required=True,choices=sorted(SCOPES))
    parser.add_argument("--source",choices=["synthetic","historical"],default="synthetic")
    parser.add_argument("--role",choices=["public_demo","analyst"],default="public_demo")
    parser.add_argument("--as-of")
    parser.add_argument("--top-k",type=int,default=5)
    parser.add_argument("--include-common",action="store_true")
    parser.add_argument("--document-id")
    parser.add_argument("--mode",choices=["semantic","keyword","compare"],default="compare")
    args = parser.parse_args()
    filters(args.scope,args.source,args.role,args.as_of,args.include_common,args.document_id)
    if not args.query.strip() or not 1<=args.top_k<=20:
        raise ValueError("Empty query or invalid top-k")
    common = [args.scope,args.source,args.role,args.as_of,args.top_k,args.include_common,args.document_id]
    result = {"query":args.query,"model":MODEL_ID,"scope":args.scope,"source":args.source,
              "role":args.role,"as_of":args.as_of}
    with connect() as conn:
        if args.mode in {"keyword","compare"}:
            result["keyword"] = keyword_search(conn,args.query,*common)
        if args.mode in {"semantic","compare"}:
            vector,_,_ = Embedder().encode([args.query],kind="query")[0]
            result["semantic"] = vector_search(conn,vector,*common)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"RETRIEVAL FAILED: {exc}",file=sys.stderr)
        sys.exit(1)
