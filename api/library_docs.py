"""Authenticated local document ingestion; publish only fully indexed fictional versions."""
import base64,binascii,hashlib,re
from datetime import date,timedelta
from io import BytesIO
from pathlib import PurePath
from conference import BusinessError, identifier, audit, connect, service_date
from ingestion import SCOPES, CHUNKER_VERSION, Fragment, normalize, markdown_units, split_text

MAX_FILE=524288
MAX_PAGES=25
MAX_CHUNKS=60

def fail(code,status=400):
    raise BusinessError(code,status)

def upload_fields(body):
    fields={"document_id","title","area","version","valid_from","valid_to","filename","content_base64","confirm"}
    if not isinstance(body,dict) or set(body)!=fields or body["confirm"] is not True:fail("invalid_upload")
    doc=identifier(body["document_id"],"LAB-UP-")
    title=body["title"];area=body["area"];version=body["version"];name=body["filename"]
    if not isinstance(title,str) or not 1<=len(title.strip())<=120 or any(ord(c)<32 for c in title):fail("invalid_title")
    if not isinstance(area,str) or area not in SCOPES-{"TEST"}:fail("invalid_area")
    if not isinstance(version,str) or not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}(?:\.[0-9]{1,3})?",version):fail("invalid_version")
    start=service_date(body["valid_from"]);end=service_date(body["valid_to"]) if body["valid_to"] is not None else None
    if end and end<start:fail("invalid_validity")
    if not isinstance(name,str) or len(name)>100 or not re.fullmatch(r"[\w .-]+\.(?:md|txt|pdf)",name,re.I) or ".." in name:
        fail("invalid_filename")
    data=body["content_base64"]
    if not isinstance(data,str) or len(data)>4*((MAX_FILE+2)//3):fail("file_too_large",413)
    try: raw=base64.b64decode(data,validate=True)
    except (ValueError,binascii.Error):fail("invalid_file_encoding")
    if not raw or len(raw)>MAX_FILE:fail("invalid_file_size",413)
    ext=PurePath(name).suffix.lower()
    if ext==".pdf" and not raw.startswith(b"%PDF-"):fail("invalid_pdf")
    if ext!=".pdf":
        try: raw.decode("utf-8-sig")
        except UnicodeDecodeError:fail("invalid_utf8")
        if b"\x00" in raw:fail("invalid_text")
    return dict(document_id=doc,title=title.strip(),area=area,version=version,valid_from=start,valid_to=end,filename=name,raw=raw)

def extract_chunks(raw,filename):
    pages=empty=None
    if filename.lower().endswith(".pdf"):
        from pypdf import PdfReader
        try:
            reader=PdfReader(BytesIO(raw))
            if reader.is_encrypted:fail("encrypted_pdf")
            pages=len(reader.pages)
            if not 1<=pages<=MAX_PAGES:fail("pdf_page_limit")
            units=[];total=0
            for i,page in enumerate(reader.pages,1):
                content=normalize(page.extract_text() or "")
                if not content:fail("pdf_requires_ocr")
                total+=len(content)
                if total>65000:fail("document_text_limit")
                units.append((i,None,i,content))
            empty=0
        except BusinessError:raise
        except Exception as exc:raise BusinessError("invalid_pdf") from exc
    else:
        text=normalize(raw.decode("utf-8-sig"))
        if len(text)>65000:fail("document_text_limit")
        units=[(None,s,i,c) for i,(s,c) in enumerate(markdown_units(text),1)]
    if not units or "documento fictício" not in " ".join(u[3] for u in units)[:4000].casefold():
        fail("fictional_marker_required")
    chunks=[]
    for page,section,num,content in units:
        if section and len(section)>240:fail("section_title_too_long")
        for a,b,fragment in split_text(content):
            chunks.append(Fragment(len(chunks)+1,page,section,num,a,b,fragment))
            if len(chunks)>MAX_CHUNKS:fail("chunk_limit")
    if not chunks or all(c.section=="Cabeçalho" for c in chunks):fail("no_extractable_content")
    return pages,empty,chunks

def bounded_id(value):
    if not re.fullmatch(r"[1-9][0-9]{0,17}",str(value)):fail("invalid_version_id")
    return int(value)

def inventory(args,query,remote):
    if set(args)-{"q","area","page"} or any(len(args.getlist(k))!=1 for k in args):fail("invalid_filter")
    q=args.get("q","").strip();area=args.get("area","");page=args.get("page","1")
    if len(q)>120 or any(ord(c)<32 for c in q) or area and area not in SCOPES or not re.fullmatch(r"[1-9][0-9]{0,3}",page):fail("invalid_filter")
    where=[];params=[]
    if q:where.append("(strpos(lower(document_id),lower(%s))>0 OR strpos(lower(title),lower(%s))>0)");params.extend([q,q])
    if area:where.append("area=%s");params.append(area)
    page=int(page)
    source="library_public_inventory" if remote else "library_inventory"
    rows=query("SELECT * FROM "+source+(" WHERE "+" AND ".join(where) if where else "")+
        " ORDER BY document_id,valid_from DESC NULLS LAST,version_id DESC LIMIT %s OFFSET %s",(*params,26,(page-1)*25))
    return {"items":rows[:25],"page":page,"page_size":25,"has_next":len(rows)>25 and page<9999}

def detail(version_id,query,remote):
    vid=bounded_id(version_id);view="library_public_inventory" if remote else "library_inventory"
    rows=query("SELECT * FROM "+view+" WHERE version_id=%s",(vid,))
    if not rows:fail("document_not_found",404)
    return rows[0]

def preview(version_id,args,query,remote):
    row=detail(version_id,query,remote)
    if row["source_type"]!="synthetic" or row["access_role"]!="public_demo" or row["area"]=="TEST":fail("document_content_restricted",403)
    if set(args)-{"page"} or any(len(args.getlist(k))!=1 for k in args):fail("invalid_filter")
    page=args.get("page","1")
    if not re.fullmatch(r"[1-9][0-9]{0,3}",page):fail("invalid_filter")
    page=int(page)
    sql=("SELECT chunk_id,ordinal,page,section,content FROM library_public_chunks WHERE version_id=%s" if remote
         else "SELECT id AS chunk_id,ordinal,page,section,content FROM document_chunk WHERE document_version_id=%s")
    rows=query(sql+" ORDER BY ordinal LIMIT %s OFFSET %s",(row["version_id"],21,(page-1)*20))
    return {"items":rows[:20],"page":page,"has_next":len(rows)>20}

def create(body):
    from psycopg.rows import dict_row
    d=upload_fields(body);doc=d["document_id"];area=d["area"]
    with connect() as conn,conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT pg_advisory_xact_lock(202702)")
        cur.execute("SELECT title,source_type,scope_code FROM document WHERE id=%s",(doc,))
        existing=cur.fetchone()
        if existing and (existing["title"]!=d["title"] or existing["source_type"]!="synthetic" or existing["scope_code"]!=area):fail("document_identity_conflict",409)
        cur.execute("SELECT 1 FROM document_version WHERE document_id=%s AND version=%s",(doc,d["version"]))
        if cur.fetchone():fail("version_exists",409)
        cur.execute("SELECT 1 FROM document_version WHERE document_id=%s AND publication_state IN ('uploaded','processed','indexed')",(doc,))
        if cur.fetchone():fail("unpublished_version_exists",409)
        if not existing:
            cur.execute("INSERT INTO document(id,title,area_code,source_type,scope_code) VALUES (%s,%s,%s,'synthetic',%s)",
                (doc,d["title"],None if area=="ALL" else area,area))
        digest=hashlib.sha256(d["raw"]).hexdigest()
        cur.execute("""INSERT INTO document_version(document_id,version,valid_from,valid_to,access_role,source_uri,sha256,publication_state)
            VALUES (%s,%s,%s,%s,'public_demo',%s,%s,'uploaded') RETURNING id""",
            (doc,d["version"],d["valid_from"],d["valid_to"],"library/"+doc+"/"+d["version"],digest))
        vid=cur.fetchone()["id"]
        cur.execute("INSERT INTO library_upload(version_id,filename,raw_bytes) VALUES (%s,%s,%s)",(vid,d["filename"],d["raw"]))
        audit(cur,"library.uploaded",doc,{"version_id":vid,"version":d["version"],"sha256":digest})
    return {"version_id":vid,"state":"uploaded","sha256":digest}

def publication_end(previous_start,previous_end,new_start):
    if new_start<=previous_start:fail("version_not_forward",409)
    if previous_end is not None and new_start<=previous_end:fail("overlapping_validity",409)
    return new_start-timedelta(days=1) if previous_end is None else None

def transition(version_id,action,body):
    from psycopg.rows import dict_row
    vid=bounded_id(version_id)
    if action not in {"process","index","publish","reject"}:fail("invalid_action",404)
    if not isinstance(body,dict) or set(body)!={"confirm"} or body["confirm"] is not True:fail("confirmation_required")
    with connect() as conn,conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT pg_advisory_xact_lock(202702)")
        cur.execute("""SELECT v.*,u.filename,u.raw_bytes FROM document_version v
            JOIN library_upload u ON u.version_id=v.id WHERE v.id=%s FOR UPDATE OF v""",(vid,))
        v=cur.fetchone()
        if not v:fail("managed_version_not_found",404)
        state=v["publication_state"];doc=v["document_id"]
        if action=="reject":
            if state not in {"uploaded","processed","indexed"}:fail("invalid_document_state",409)
            new="rejected"
        elif action=="process":
            if state!="uploaded":fail("invalid_document_state",409)
            raw=bytes(v["raw_bytes"])
            if hashlib.sha256(raw).hexdigest()!=v["sha256"]:fail("upload_hash_mismatch",409)
            pages,empty,chunks=extract_chunks(raw,v["filename"])
            cur.executemany("""INSERT INTO document_chunk(document_version_id,ordinal,page,section,unit_number,char_start,char_end,content)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",[(vid,c.ordinal,c.page,c.section,c.unit_number,c.char_start,c.char_end,c.content) for c in chunks])
            cur.execute("UPDATE document_version SET page_count=%s,empty_pages=%s,chunker_version=%s,ingested_at=now() WHERE id=%s",(pages,empty,CHUNKER_VERSION,vid))
            new="processed"
        elif action=="index":
            if state!="processed":fail("invalid_document_state",409)
            from embeddings import MODEL_ID,Embedder,sha,vector_literal
            cur.execute("SELECT id,content FROM document_chunk WHERE document_version_id=%s ORDER BY ordinal",(vid,))
            chunks=cur.fetchall()
            if not chunks:fail("no_chunks",409)
            try:
                model=Embedder()
                for r in range(0,len(chunks),8):
                    batch=chunks[r:r+8];vectors=model.encode([c["content"] for c in batch])
                    if len(vectors)!=len(batch):raise ValueError("missing vectors")
                    cur.executemany("""INSERT INTO chunk_embedding(chunk_id,model_id,content_sha256,token_count,window_count,embedding)
                      VALUES (%s,%s,%s,%s,%s,%s::vector) ON CONFLICT(chunk_id,model_id) DO UPDATE SET
                      content_sha256=excluded.content_sha256, token_count=excluded.token_count,window_count=excluded.window_count,embedding=excluded.embedding,created_at=now()""",
                      [(c["id"],MODEL_ID,sha(c["content"]),n,w,vector_literal(vec)) for c,(vec,n,w) in zip(batch,vectors)])
            except BusinessError:raise
            except Exception as exc:raise BusinessError("indexing_failed",503) from exc
            new="indexed"
        else:
            if state!="indexed":fail("invalid_document_state",409)
            from embeddings import MODEL_ID,sha
            cur.execute("""SELECT c.content,e.content_sha256 FROM document_chunk c LEFT JOIN chunk_embedding e
                ON e.chunk_id=c.id AND e.model_id=%s WHERE c.document_version_id=%s""",(MODEL_ID,vid))
            rows=cur.fetchall()
            if not rows or any(sha(r["content"])!=r["content_sha256"] for r in rows):fail("incomplete_embeddings",409)
            cur.execute("""SELECT id,valid_from,valid_to FROM document_version
                WHERE document_id=%s AND publication_state='published' ORDER BY valid_from DESC LIMIT 1 FOR UPDATE""",(doc,))
            previous=cur.fetchone()
            if previous:
                end=publication_end(previous["valid_from"],previous["valid_to"],v["valid_from"])
                if end is not None:
                    cur.execute("UPDATE document_version SET valid_to=%s WHERE id=%s",(end,previous["id"]))
                    audit(cur,"library.validity_closed",doc,{"version_id":previous["id"],"valid_to":end.isoformat()})
            cur.execute("UPDATE library_upload SET published_at=now() WHERE version_id=%s",(vid,))
            new="published"
        cur.execute("UPDATE document_version SET publication_state=%s WHERE id=%s",(new,vid))
        audit(cur,"library."+new,doc,{"version_id":vid,"version":v["version"]})
    return {"version_id":vid,"state":new}
