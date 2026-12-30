"""Small, explicitly scoped master-data API; no physical deletes or policy-rule edits."""
from datetime import date
import re
from conference import AREAS, BusinessError, identifier, service_date, audit, connect

ENTITY = {
    "areas": ("area", ("code",), ("code","name")),
    "providers": ("provider", ("id",), ("id","name","enabled")),
    "services": ("service_catalog", ("area_code","service_code"), ("area_code","service_code","unit","enabled")),
    "authorisations": ("authorisation", ("id",), ("id","provider_id","area_code","service_code","valid_from","valid_to","enabled")),
    "cycles": ("cycle", ("id",), ("id","service_month","status")),
}
def definition(entity):
    if entity not in ENTITY:
        raise BusinessError("unknown_master_entity",404)
    return ENTITY[entity]

def fail(code="invalid_master_fields",status=400):
    raise BusinessError(code,status)

def text(value,max_length=120):
    if not isinstance(value,str) or not 1<=len(value.strip())<=max_length or any(ord(c)<32 for c in value):
        fail("invalid_text")
    return value.strip()

def area(value):
    if not isinstance(value,str) or value not in AREAS: fail("invalid_area")
    return value

def boolean(value):
    if type(value) is not bool: fail("invalid_enabled")
    return value

def cycle(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])",value): fail("invalid_cycle")
    try: date.fromisoformat(value+"-01")
    except ValueError: fail("invalid_cycle")
    return value

def validate(entity,body,create=False):
    definition(entity)
    fields={
        "areas":{"code","name"},
        "providers":{"id","name","enabled","areas"},
        "services":{"area_code","service_code","unit","enabled"},
        "authorisations":{"id","provider_id","area_code","service_code","valid_from","valid_to","enabled"},
        "cycles":{"id","status"},
    }[entity]
    if not isinstance(body,dict) or set(body)!=fields: fail()
    if entity=="areas":
        if create: fail("fixed_demo_areas",409)
        return {"code":area(body["code"]),"name":text(body["name"])}
    if entity=="providers":
        a=body["areas"]
        if not isinstance(a,list) or not 1<=len(a)<=6: fail("invalid_provider_areas")
        a=[area(x) for x in a]
        if len(set(a))!=len(a): fail("invalid_provider_areas")
        return {"id":identifier(body["id"],"DEMO-"),"name":text(body["name"]),"enabled":boolean(body["enabled"]),"areas":sorted(a)}
    if entity=="services":
        return {"area_code":area(body["area_code"]),"service_code":identifier(body["service_code"],"DEMO-"),
                "unit":text(body["unit"],40),"enabled":boolean(body["enabled"])}
    if entity=="authorisations":
        start,end=service_date(body["valid_from"]),service_date(body["valid_to"])
        if start>end: fail("invalid_validity")
        return {"id":identifier(body["id"],"AUTH-DEMO-"),"provider_id":identifier(body["provider_id"],"DEMO-"),
                "area_code":area(body["area_code"]),"service_code":identifier(body["service_code"],"DEMO-"),
                "valid_from":start.isoformat(),"valid_to":end.isoformat(),"enabled":boolean(body["enabled"])}
    key=cycle(body["id"]); status=body["status"]
    if not isinstance(status,str) or status not in {"open","review","closed"} or create and status!="open": fail("invalid_cycle_status")
    return {"id":key,"status":status,"service_month":key+"-01"}

def row_key(entity,row):
    return "~".join(row[k] for k in definition(entity)[1])

def row_sql(entity):
    table,keys,cols=definition(entity)
    base=", ".join("t."+c+("::text AS "+c if c in ("valid_from","valid_to","service_month") else "") for c in cols)
    if entity=="providers":
        base+=", ARRAY(SELECT pa.area_code FROM provider_area pa WHERE pa.provider_id=t.id ORDER BY pa.area_code) AS areas"
    return "SELECT "+base+" FROM "+table+" t"

def list_rows(entity,args,query):
    table,keys,cols=definition(entity)
    allowed={"q","area","provider","page","enabled"}
    if set(args)-allowed or any(len(args.getlist(k))!=1 for k in args): fail("invalid_filter")
    q=args.get("q","").strip(); a=args.get("area",""); p=args.get("provider",""); e=args.get("enabled",""); page=args.get("page","1")
    if len(q)>120 or any(ord(c)<32 for c in q) or not re.fullmatch(r"[1-9][0-9]{0,3}",page): fail("invalid_filter")
    filters=[];params=[]
    if q:
        searchable={"areas":["code","name"],"providers":["id","name"],"services":["service_code","unit"],"authorisations":["id","provider_id","service_code"],"cycles":["id"]}[entity]
        filters.append("("+" OR ".join("strpos(lower(t."+c+"),lower(%s))>0" for c in searchable)+")")
        params.extend([q]*len(searchable))
    if a:
        area(a)
        if entity=="providers": filters.append("EXISTS(SELECT 1 FROM provider_area pa WHERE pa.provider_id=t.id AND pa.area_code=%s)")
        elif entity in {"services","authorisations"}: filters.append("t.area_code=%s")
        else: fail("invalid_filter")
        params.append(a)
    if p:
        if entity!="authorisations": fail("invalid_filter")
        filters.append("t.provider_id=%s");params.append(identifier(p,"DEMO-"))
    if e:
        if entity not in {"providers","services","authorisations"} or e not in {"true","false"}: fail("invalid_filter")
        filters.append("t.enabled=%s");params.append(e=="true")
    page=int(page)
    rows=query(row_sql(entity)+(" WHERE "+" AND ".join(filters) if filters else "")+" ORDER BY "+",".join("t."+k for k in keys)+" LIMIT %s OFFSET %s",(*params,26,(page-1)*25))
    return {"items":rows[:25],"page":page,"page_size":25,"has_next":len(rows)>25 and page<9999}

def split_key(entity,key):
    keys=definition(entity)[1]; values=key.split("~")
    if len(values)!=len(keys): fail("invalid_identifier")
    if entity=="areas": area(values[0])
    elif entity=="services": area(values[0]);identifier(values[1],"DEMO-")
    elif entity=="cycles": cycle(values[0])
    else: identifier(values[0],"DEMO-" if entity=="providers" else "AUTH-DEMO-")
    return values

def get_row(entity,key,query):
    vals=split_key(entity,key)
    rows=query(row_sql(entity)+" WHERE "+" AND ".join("t."+k+"=%s" for k in definition(entity)[1]),tuple(vals))
    if not rows: fail("master_not_found",404)
    return rows[0]

def save(entity,body,create,key=None):
    """Fixed identifiers, bound values; atomic row + relationship + audit."""
    from psycopg.rows import dict_row
    d=validate(entity,body,create)
    table,keys,cols=definition(entity)
    k=row_key(entity,d)
    if not create and key!=k: fail("immutable_identifier")
    where=" AND ".join(c+"=%s" for c in keys)
    values=tuple(d[c] for c in keys)
    with connect() as conn, conn.cursor(row_factory=dict_row) as cur:
        # Transaction-scoped lock serializes master changes; cycles also lock the existing row.
        cur.execute("SELECT pg_advisory_xact_lock(%s)",(202709,))
        cur.execute("SELECT * FROM "+table+" WHERE "+where+" FOR UPDATE",values)
        existing=cur.fetchone()
        if create and existing: fail("master_exists",409)
        if not create and not existing: fail("master_not_found",404)
        if entity=="providers" and existing:
            cur.execute("SELECT area_code FROM provider_area WHERE provider_id=%s",(d["id"],))
            if not {r["area_code"] for r in cur.fetchall()}<=set(d["areas"]): fail("provider_area_removal_not_allowed",409)
        if entity=="services" and existing and existing["unit"]!=d["unit"]:
            cur.execute("SELECT 1 FROM invoice_line WHERE area_code=%s AND service_code=%s UNION ALL SELECT 1 FROM policy_rule WHERE area_code=%s AND service_code=%s UNION ALL SELECT 1 FROM authorisation WHERE area_code=%s AND service_code=%s LIMIT 1",values*3)
            if cur.fetchone(): fail("service_unit_in_use",409)
        if entity=="authorisations":
            cur.execute("""SELECT 1 FROM provider_area pa JOIN provider p ON p.id=pa.provider_id
                JOIN service_catalog s ON s.area_code=pa.area_code AND s.service_code=%s
                WHERE pa.provider_id=%s AND pa.area_code=%s AND (NOT %s OR (p.enabled AND s.enabled))""",
                (d["service_code"],d["provider_id"],d["area_code"],d["enabled"]))
            if not cur.fetchone(): fail("invalid_authorisation_relationship")
            if existing and any(str(existing[c])!=str(d[c]) for c in ("provider_id","area_code","service_code","valid_from","valid_to")):
                cur.execute("SELECT 1 FROM invoice_line WHERE authorisation_ref=%s LIMIT 1",(d["id"],))
                if cur.fetchone(): fail("authorisation_in_use",409)
        if entity=="cycles" and existing and existing["status"]!=d["status"]:
            if existing["status"]=="closed": fail("cycle_closed",409)
            cur.execute("SELECT 1 FROM invoice WHERE cycle_id=%s LIMIT 1",(d["id"],))
            if cur.fetchone(): fail("cycle_has_invoices",409)
        if create:
            cur.execute("INSERT INTO "+table+" ("+",".join(cols)+") VALUES ("+",".join(["%s"]*len(cols))+")",tuple(d[c] for c in cols))
        else:
            change=[c for c in cols if c not in keys]
            cur.execute("UPDATE "+table+" SET "+",".join(c+"=%s" for c in change)+" WHERE "+where,tuple(d[c] for c in change)+values)
        if entity=="providers":
            for a in d["areas"]:
                cur.execute("INSERT INTO provider_area(provider_id,area_code) VALUES (%s,%s) ON CONFLICT DO NOTHING",(d["id"],a))
        audit(cur,"master."+entity+(".created" if create else ".updated"),k,{"values":d,"simulated":True})
    return d
